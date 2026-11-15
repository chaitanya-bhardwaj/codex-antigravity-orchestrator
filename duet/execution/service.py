"""Shared execution metadata service. Only injected deterministic fixtures can dispatch."""
import copy
import asyncio
import hashlib
import json
import uuid
from ..platform import FileLock
from ..state import atomic_json
from ..planning.service import PlanningService, inspect_source, now
from ..planning.models import content, digest, fail, fields, identifier, PlanningError
from ..session import usage_summary, reserve
from .models import manifest, action_input, sha, ACTIVE, TERMINAL, usage
from .policy import action_digest, evaluate


class ExecutionService(PlanningService):
    def envelope(self, state, result):
        return {'schema_version': 1, 'session_id': state['session_id'], 'state_version': state['state_version'],
                'result': result, 'limitations': ['Real executor unavailable', 'Trusted local state; no OS isolation']}

    def _approved(self, state, run=None):
        from .models import approved
        # Preserve the established error ordering before performing source reads.
        if not state['plan_approval']:
            fail('plan_approval_required', 'Approve the current project plan first')
        if state['settings']['permissions']['read'] != 'allow':
            fail('capability_unavailable', 'Scoped context read unavailable')
        inspector = inspect_source if self._source_inspector is None else self._source_inspector
        approved(state, run, inspector(state['project_root'], state['selected_files']))

    def _preview(self, state, value):
        self._approved(state)
        normalized = manifest(value, state['plan'])
        summary = {'approval': state['plan_approval']['approval_id'], 'digest': state['plan_approval']['digest'],
                   'context': digest(state['source_context']), 'scope': state['project_root'],
                   'settings': state['settings'], 'manifest': normalized,
                   'schema_upgrade': state['schema_version'] == 1,
                   'automatic_local_commits': 'Later build work will commit accepted changes; unavailable here'}
        return {'preparation_digest': digest(summary), 'summary': summary,
                'usage': {r: usage_summary(state, r) for r in ('codex', 'agy')}, 'dispatchable': False}

    def preview(self, request):
        self._request('execution.preview', request, ('manifest',))
        with self.store.transaction() as state:
            if request['expected_state_version'] != state['state_version']:
                fail('stale_state', 'Inspect the latest session version')
            return self.envelope(state, self._preview(state, request['manifest']))

    def prepare(self, request):
        def change(state):
            preview = self._preview(state, request['manifest'])
            if request['confirmed_digest'] != preview['preparation_digest']:
                fail('stale_approval', 'Execution summary changed')
            self.store.upgrade(state)
            if len(state['execution']['runs']) >= 16:
                fail('quota_exceeded', 'Run quota reached')
            rid = uuid.uuid4().hex
            normalized = preview['summary']['manifest']
            tasks = {t['id']: {k: copy.deepcopy(t[k]) for k in ('id', 'dependency_ids', 'requirement_ids', 'acceptance_criteria')}
                     | {'phase': 'pending', 'action_ids': [], 'attempt_ids': [], 'rejection_count': 0,
                        'escalation_history': [], 'escalation_decision': None, 'next_escalation': normalized['retry_threshold']}
                     for t in state['plan']['tasks']}
            state['execution']['runs'][rid] = {'id': rid, 'created_at': now(), 'plan_revision': state['plan_revision'],
                'approval_id': state['plan_approval']['approval_id'], 'approved_digest': state['plan_approval']['digest'],
                'context_digest': digest(state['source_context']), 'settings_digest': digest(state['settings']),
                'approved_plan': copy.deepcopy(state['plan']), 'confirmed_manifest': copy.deepcopy(normalized),
                'manifest_digest': digest(normalized), 'tasks': tasks, 'created_operation_id': request['operation_id']}
            return {'run_id': rid, 'build_started': False}
        return self._mutate('execution.prepare', request, change, ('manifest', 'confirmed_digest'))

    def _run(self, state, rid):
        identifier(rid)
        if rid not in state.get('execution', {}).get('runs', {}):
            fail('invalid_input', 'Unknown execution run')
        return state['execution']['runs'][rid]

    def _task(self, run, tid):
        identifier(tid)
        if tid not in run['tasks']:
            fail('invalid_input', 'Unknown execution task')
        return run['tasks'][tid]

    def _task_blockers(self, run, task):
        reasons = []
        if any(run['tasks'][x]['phase'] != 'accepted' for x in task['dependency_ids']):
            reasons.append('dependency_waiting')
        if task['rejection_count'] >= task['next_escalation']:
            reasons.append('escalation_required')
        if task['phase'] in ('accepted', 'cancelled'):
            reasons.append('task_terminal')
        return reasons

    def request_action(self, request):
        def change(state):
            run = self._run(state, request['run_id'])
            self._approved(state, run)
            task = self._task(run, request['task_id'])
            if len(state['execution']['actions']) >= 512:
                fail('quota_exceeded', 'Action quota reached')
            categories = action_input(request['action'], state, run, task['id'])
            aid = uuid.uuid4().hex
            action = {'id': aid, 'run_id': run['id'], 'task_id': task['id'], 'input': copy.deepcopy(request['action']),
                      'required_categories': categories, 'payload_digest': digest(request['action']),
                      'authority_digest': digest({'approval': run['approval_id'], 'plan': run['approved_digest'],
                                                 'manifest': run['manifest_digest']}),
                      'created_at': now(), 'decision_status': 'allowed', 'decision': None}
            policy, reason = evaluate(state, run, action)
            action['decision_status'] = policy
            state['execution']['actions'][aid] = action
            task['action_ids'].append(aid)
            return {'action_id': aid, 'action_digest': action_digest(action), 'policy_status': policy,
                    'reason': reason, 'dispatchable': False, 'capability_reason': 'real_executor_unavailable'}
        return self._mutate('execution.request-action', request, change, ('run_id', 'task_id', 'action'))

    def _action(self, state, aid):
        identifier(aid)
        if aid not in state.get('execution', {}).get('actions', {}):
            fail('invalid_input', 'Unknown action')
        return state['execution']['actions'][aid]

    def decide(self, request):
        def change(state):
            action = self._action(state, request['action_id'])
            run = self._run(state, request['run_id'])
            if action['run_id'] != run['id']:
                fail('invalid_input', 'Action belongs to another run')
            self._approved(state, run)
            if request['decision'] not in ('allow', 'deny'):
                fail('invalid_input', 'Decision must be allow or deny')
            if sha(request['action_digest']) != action_digest(action):
                fail('stale_approval', 'Action changed since display')
            policy, _ = evaluate(state, run, action)
            if policy == 'denied':
                fail('permission_denied', 'Explicitly denied or consumed action')
            if policy != 'pending':
                fail('invalid_input', 'Action does not need a decision')
            action['decision'] = {'operation_id': request['operation_id'], 'time': now(),
                                  'action_digest': request['action_digest'], 'verdict': request['decision']}
            action['decision_status'] = 'granted' if request['decision'] == 'allow' else 'denied'
            return {'action_id': action['id'], 'decision_status': action['decision_status'], 'dispatchable': False}
        return self._mutate('execution.decide', request, change, ('run_id', 'action_id', 'action_digest', 'decision'))

    def _owner(self, attempt_id):
        identifier(attempt_id)
        directory = self.store.root / 'execution-owners'
        directory.mkdir(exist_ok=True)
        try:
            return FileLock(directory / (attempt_id + '.lock'))
        except OSError as exc:
            raise PlanningError('task_busy', 'Attempt has an active owner') from exc

    def _attempt(self, state, attempt_id):
        identifier(attempt_id)
        if attempt_id not in state.get('execution', {}).get('attempts', {}):
            fail('invalid_input', 'Unknown execution attempt')
        return state['execution']['attempts'][attempt_id]

    @staticmethod
    def uncertain_digest(attempt):
        return digest({k: attempt.get(k) for k in ('id', 'authority_digest', 'reservation', 'reason')})

    async def dispatch(self, request, *, executor=None):
        from .fixtures import FixtureExecutor
        identity = self._request('execution.dispatch', request, ('action_id',), ('retry_of', 'confirmed_uncertain_effects_digest'))
        current = self._current()
        replayed = self._replay(current, request['operation_id'], identity)
        if replayed is not None:
            return replayed
        if type(executor) is not FixtureExecutor:
            fail('capability_unavailable', 'Only trusted deterministic fixture dispatch exists')
        aid = uuid.uuid4().hex
        owner = self._owner(aid)
        reserved = False
        try:
            with self.store.transaction() as state:
                replayed = self._replay(state, request['operation_id'], identity)
                if replayed is not None:
                    return replayed
                if state['state_version'] != request['expected_state_version']:
                    fail('stale_state', 'Session changed before dispatch')
                action = self._action(state, request['action_id'])
                run = self._run(state, action['run_id'])
                task = self._task(run, action['task_id'])
                from ..workspaces.models import task_exclusion
                task_exclusion(state, run['id'], task['id'])
                from ..workspaces.service import RepositoryCoordinator
                RepositoryCoordinator.execution_gate(state['project_root'])
                if any(record['run_id'] == run['id'] and record['task_id'] == task['id']
                       for record in state.get('workspace_state', {}).get('records', {}).values()):
                    fail('capability_unavailable', 'Simulated execution cannot process real task workspaces')
                self._approved(state, run)
                blockers = self._task_blockers(run, task)
                if blockers:
                    fail(blockers[0], 'Task is not eligible: ' + ', '.join(blockers))
                if any(self._attempt(state, x)['status'] in ACTIVE for x in task['attempt_ids']):
                    fail('task_busy', 'Another attempt owns this task')
                previous = self._attempt(state, task['attempt_ids'][-1]) if task['attempt_ids'] else None
                if previous and previous['status'] == 'uncertain':
                    if request.get('retry_of') != previous['id'] or request.get('confirmed_uncertain_effects_digest') != self.uncertain_digest(previous):
                        fail('attempt_uncertain', 'Explicitly confirm unresolved effects before retrying')
                    old_owner = self._owner(previous['id'])
                    old_owner.close()
                if 'retry_of' in request:
                    prior = self._attempt(state, request['retry_of'])
                    if prior['id'] == aid or prior['run_id'] != run['id'] or prior['task_id'] != task['id']:
                        fail('invalid_input', 'Retry belongs to another task')
                    if prior['status'] not in ('failed', 'uncertain') and prior.get('review', {}).get('verdict') != 'reject':
                        fail('invalid_input', 'Attempt does not require retry')
                categories = action_input(action['input'], state, run, task['id'])
                if categories != action['required_categories'] or 'lead_switch' in categories:
                    fail('capability_unavailable', 'Requested capability unavailable')
                policy, reason = evaluate(state, run, action)
                if policy != 'allowed':
                    fail('permission_required' if policy == 'pending' else 'permission_denied', reason)
                role = action['input']['role']
                if task['phase'] == 'review_pending' and role != 'codex':
                    fail('readiness_blocked', 'A returned builder result needs review')
                ordinal = reserve(state, role)
                attempt = {'id': aid, 'run_id': run['id'], 'task_id': task['id'], 'action_id': action['id'],
                           'operation_id': request['operation_id'], 'request_digest': identity,
                           'authority_digest': action['authority_digest'], 'role': role,
                           'model': state['settings']['models'][role], 'effort': state['settings']['efforts'][role],
                           'reservation': ordinal, 'executor_identity': executor.identity, 'status': 'reserved', 'created_at': now()}
                if request.get('retry_of'):
                    attempt['retry_of'] = request['retry_of']
                state['execution']['attempts'][aid] = attempt
                task['attempt_ids'].append(aid)
                task['phase'] = 'active'
                action['decision_status'] = 'consumed'
                state['operations'][request['operation_id']] = {'request_digest': identity, 'response': None}
                state['state_version'] += 1
                self.store.save(state)
                reserved = True
                supplied = copy.deepcopy(attempt) | {'action': copy.deepcopy(action['input']), 'simulated': True}
            # The selected inputs are observed again after the durable reservation.
            fresh = self._current()
            self._approved(fresh, self._run(fresh, supplied['run_id']))
            with self.store.transaction() as state:
                self._approved(state, self._run(state, supplied['run_id']))
                RepositoryCoordinator.execution_gate(state['project_root'])
                self._attempt(state, aid).update(status='running', launch_ack=now())
                state['state_version'] += 1
                self.store.save(state)
            result = await executor(supplied)
            fields(result, ('summary', 'usage'), ('review',))
            from ..planning.models import string
            string(result['summary'], 4000)
            usage(result['usage'])
            evidence = {'evidence_version': 1, 'simulated': True, 'attempt': supplied,
                        'result': result, 'result_digest': digest(result)}
            if len(json.dumps(evidence, allow_nan=False).encode('utf-8')) > 256 * 1024:
                fail('invalid_input', 'Evidence exceeds its bound')
            path = self._evidence_path(aid)
            path.parent.mkdir(parents=True, exist_ok=False)
            atomic_json(path, evidence)
            return self._attach(aid)
        except BaseException as exc:
            if reserved:
                self._record_failure(aid, exc)
            if isinstance(exc, (asyncio.CancelledError, KeyboardInterrupt, SystemExit)):
                raise
            if isinstance(exc, PlanningError):
                raise
            raise PlanningError('executor_failed', 'Execution stopped; inspect saved attempt/evidence') from exc
        finally:
            owner.close()

    def _evidence_path(self, aid):
        return self.store.root / 'execution-attempts' / identifier(aid) / 'result.json'

    def _record_failure(self, aid, exc):
        with self.store.transaction() as state:
            attempt = self._attempt(state, aid)
            if attempt['status'] in TERMINAL:
                return
            known = isinstance(exc, PlanningError) and not self._evidence_path(aid).exists()
            attempt.update(status='failed' if known else 'uncertain', reason=exc.code if known else 'attempt_uncertain', completed_at=now())
            task = state['execution']['runs'][attempt['run_id']]['tasks'][attempt['task_id']]
            if task['attempt_ids'][-1] == aid and task['phase'] not in ('accepted', 'cancelled'):
                task['phase'] = attempt['status']
            state['state_version'] += 1
            response = self.envelope(state, None) | {'error': {'code': attempt['reason'], 'message': 'Attempt did not finish; inspect evidence'}}
            state['operations'][attempt['operation_id']]['response'] = response
            self.store.save(state)

    def _read_evidence(self, aid, attempt):
        path = self._evidence_path(aid)
        try:
            with path.open('rb') as stream:
                raw = stream.read(256 * 1024 + 1)
        except OSError as exc:
            raise PlanningError('evidence_unavailable', 'Matching evidence unavailable') from exc
        if len(raw) > 256 * 1024:
            fail('evidence_conflict', 'Evidence exceeds its bound')
        try:
            evidence = json.loads(raw.decode('utf-8'), parse_constant=lambda _: fail('evidence_conflict', 'Nonfinite evidence'))
        except (ValueError, UnicodeError) as exc:
            raise PlanningError('evidence_conflict', 'Malformed execution evidence') from exc
        fields(evidence, ('evidence_version', 'simulated', 'attempt', 'result', 'result_digest'))
        if type(evidence['evidence_version']) is not int or evidence['evidence_version'] != 1 or evidence['simulated'] is not True:
            fail('evidence_conflict', 'Unsupported evidence identity')
        supplied = evidence['attempt']
        fields(supplied, ('id', 'run_id', 'task_id', 'action_id', 'operation_id', 'request_digest', 'authority_digest',
                         'role', 'model', 'effort', 'reservation', 'executor_identity', 'status', 'created_at', 'action', 'simulated'), ('retry_of',))
        if supplied['simulated'] is not True or supplied['status'] != 'reserved':
            fail('evidence_conflict', 'Unexpected fixture launch evidence')
        for key in ('id', 'run_id', 'task_id', 'action_id', 'operation_id', 'request_digest', 'authority_digest', 'executor_identity', 'role', 'model', 'effort', 'reservation'):
            if supplied.get(key) != attempt[key]:
                fail('evidence_conflict', 'Evidence belongs to different authority')
        fields(evidence['result'], ('summary', 'usage'), ('review',))
        from ..planning.models import string
        string(evidence['result']['summary'], 4000)
        usage(evidence['result']['usage'])
        if digest(evidence['result']) != evidence['result_digest']:
            fail('evidence_conflict', 'Result content changed')
        return evidence, hashlib.sha256(raw).hexdigest()

    def _attach_data(self, state, aid):
        attempt = self._attempt(state, aid)
        evidence, evidence_digest = self._read_evidence(aid, attempt)
        if evidence['attempt']['action'] != self._action(state, attempt['action_id'])['input']:
            fail('evidence_conflict', 'Evidence action content differs')
        if attempt['status'] in TERMINAL:
            if attempt.get('evidence_digest') != evidence_digest:
                fail('evidence_conflict', 'Terminal evidence differs')
            return {'attempt_id': aid, 'retained': True}
        run = self._run(state, attempt['run_id'])
        task = self._task(run, attempt['task_id'])
        fresh = True
        try:
            self._approved(state, run)
        except PlanningError:
            fresh = False
        applicable = fresh and task['attempt_ids'][-1] == aid and task['phase'] not in ('accepted', 'cancelled')
        attempt.update(status='validated', completed_at=now(), evidence_digest=evidence_digest, usage=evidence['result']['usage'])
        if not applicable:
            attempt['reason'] = 'stale_result'
        else:
            task['phase'] = 'review_pending'
            if 'review' in evidence['result']:
                self._apply_fixture_review(state, attempt, evidence['result']['review'])
        result = {'attempt_id': aid, 'attached': applicable, 'simulated': True}
        response = self.envelope(state, result)
        response['state_version'] += 1
        state['operations'][attempt['operation_id']]['response'] = response
        return result

    def _attach(self, aid):
        with self.store.transaction() as state:
            result = self._attach_data(state, aid)
            state['state_version'] += 1
            self.store.save(state)
            return self.envelope(state, result)

    def reconcile(self, request):
        self._request('execution.reconcile', request, ('attempt_id',))
        owner = self._owner(request['attempt_id'])
        try:
            def change(state):
                attempt = self._attempt(state, request['attempt_id'])
                if attempt['status'] in ACTIVE:
                    attempt.update(status='uncertain', reason='owner_lost')
                    task = state['execution']['runs'][attempt['run_id']]['tasks'][attempt['task_id']]
                    if task['attempt_ids'][-1] == attempt['id']:
                        task['phase'] = 'uncertain'
                if self._evidence_path(attempt['id']).exists():
                    return self._attach_data(state, attempt['id'])
                return {'attempt_id': attempt['id'], 'status': attempt['status'], 'reason': 'evidence_unavailable'}
            return self._mutate('execution.reconcile', request, change, ('attempt_id',))
        finally:
            owner.close()

    def _apply_fixture_review(self, state, reviewer, review):
        from ..planning.models import string, texts
        fields(review, ('builder_attempt_id', 'builder_result_digest', 'verdict', 'checks', 'fixes'), ('escalation_decision',))
        if reviewer['role'] != 'codex' or review['verdict'] not in ('approve', 'reject'):
            fail('evidence_conflict', 'Only a matching lead review can accept work')
        texts(review['checks'], 1)
        texts(review['fixes'], 1 if review['verdict'] == 'reject' else 0)
        if 'escalation_decision' in review and review['escalation_decision'] not in ('continue', 'block'):
            fail('evidence_conflict', 'Invalid lead escalation decision')
        builder = self._attempt(state, review['builder_attempt_id'])
        if (builder['role'] != 'agy' or builder['status'] != 'validated'
                or any(builder[k] != reviewer[k] for k in ('run_id', 'task_id')) or 'review' in builder):
            fail('evidence_conflict', 'Review does not match an unreviewed builder result')
        evidence, _ = self._read_evidence(builder['id'], builder)
        if review['builder_result_digest'] != evidence['result_digest']:
            fail('evidence_conflict', 'Review describes different result content')
        task = state['execution']['runs'][builder['run_id']]['tasks'][builder['task_id']]
        latest_builder = [x for x in task['attempt_ids'] if self._attempt(state, x)['role'] == 'agy'][-1]
        if latest_builder != builder['id']:
            fail('evidence_conflict', 'Review describes an older builder result')
        builder['review'] = {'verdict': review['verdict'], 'review_attempt_id': reviewer['id'], 'result_digest': review['builder_result_digest']}
        if review['verdict'] == 'approve':
            task['phase'] = 'accepted'
        else:
            task['phase'] = 'failed'
            task['rejection_count'] += 1

    def _latest_rejection(self, state, task):
        for aid in reversed(task['attempt_ids']):
            attempt = self._attempt(state, aid)
            if attempt.get('review', {}).get('verdict') == 'reject':
                return attempt
        fail('invalid_input', 'No reviewed rejection exists')

    def resolve_escalation(self, request):
        return self._resolve_escalation(request)

    def _resolve_escalation(self, request, *, fixture=None):
        from ..planning.models import string
        from .fixtures import FixtureExecutor
        def change(state):
            run = self._run(state, request['run_id'])
            self._approved(state, run)
            task = self._task(run, request['task_id'])
            if task['rejection_count'] < task['next_escalation']:
                fail('invalid_input', 'No escalation decision is due')
            decision = request['decision']
            if decision not in ('continue', 'block'):
                fail('invalid_input', 'Decision must be continue or block')
            string(request['rationale'], 4000)
            rejected = self._latest_rejection(state, task)
            if sha(request['rejected_result_digest']) != rejected['review']['result_digest']:
                fail('stale_state', 'Rejected result changed')
            actor, lead_evidence = 'user', None
            if state['settings']['preset'] == 'all-approved' and decision == 'continue':
                if type(fixture) is not FixtureExecutor:
                    fail('capability_unavailable', 'A verified lead decision is required')
                reviewer = self._attempt(state, rejected['review']['review_attempt_id'])
                evidence, lead_evidence = self._read_evidence(reviewer['id'], reviewer)
                if (reviewer['executor_identity'] != fixture.identity
                        or evidence['result']['review'].get('escalation_decision') != decision):
                    fail('evidence_conflict', 'No matching saved lead escalation decision')
                actor = 'lead'
            record = {'verdict': decision, 'rationale': request['rationale'], 'actor': actor,
                      'rejected_result_digest': request['rejected_result_digest'],
                      'operation_id': request['operation_id'], 'recorded_at': now()}
            if lead_evidence:
                record['lead_evidence_id'] = lead_evidence
            task['escalation_history'].append(record)
            task['escalation_decision'] = record
            if decision == 'continue':
                task['next_escalation'] = task['rejection_count'] + run['confirmed_manifest']['retry_threshold']
            return {'task_id': task['id'], 'decision': decision, 'next_escalation': task['next_escalation'], 'dispatchable': False}
        return self._mutate('execution.resolve-escalation', request, change,
                            ('run_id', 'task_id', 'rejected_result_digest', 'decision', 'rationale'))

    def show(self):
        state = self._current()
        attempts = copy.deepcopy(state.get('execution', {}).get('attempts', {}))
        for aid, attempt in attempts.items():
            attempt['owner_active'] = False
            if attempt['status'] in ACTIVE:
                try:
                    lock = self._owner(aid)
                    lock.close()
                except PlanningError:
                    attempt['owner_active'] = True
            if attempt['status'] == 'uncertain' or (attempt['status'] in ACTIVE and not attempt['owner_active']):
                attempt['unresolved_effects_digest'] = self.uncertain_digest(attempt)
        runs = copy.deepcopy(state.get('execution', {}).get('runs', {}))
        for run in runs.values():
            blockers = []
            try:
                self._approved(state, run)
            except PlanningError as exc:
                blockers.append(exc.code)
            run['blockers'] = blockers
            for task in run['tasks'].values():
                reasons = blockers + self._task_blockers(run, task)
                phase = task['phase']
                if phase in ('uncertain', 'failed', 'review_pending', 'active', 'accepted', 'cancelled'):
                    projected = phase
                else:
                    projected = 'waiting' if reasons == ['dependency_waiting'] else 'blocked' if reasons else 'ready'
                if phase == 'active' and task['attempt_ids'] and not attempts[task['attempt_ids'][-1]]['owner_active']:
                    projected = 'uncertain'
                    reasons.append('owner_lost')
                task.update(status=projected, reasons=reasons, simulated=phase == 'accepted')
        actions = copy.deepcopy(state.get('execution', {}).get('actions', {}))
        for action in actions.values():
            action['action_digest'] = action_digest(action)
            if runs[action['run_id']]['blockers'] and action['decision_status'] not in ('consumed', 'denied'):
                action['decision_status'] = 'invalidated'
        return self.envelope(state, {'runs': runs, 'actions': actions,
            'attempts': attempts,
            'usage': {r: usage_summary(state, r) for r in ('codex', 'agy')},
            'project_execution_complete': False, 'dispatchable': False, 'reason': 'real_executor_unavailable'})

"""Shared execution metadata service. Only injected deterministic fixtures can dispatch."""
import copy
import uuid
from ..planning.service import PlanningService, inspect_source, now
from ..planning.models import content, digest, fail, fields, identifier, PlanningError
from ..session import usage_summary
from .models import manifest, action_input, sha
from .policy import action_digest, evaluate


class ExecutionService(PlanningService):
    def envelope(self, state, result):
        return {'schema_version': 1, 'session_id': state['session_id'], 'state_version': state['state_version'],
                'result': result, 'limitations': ['Real executor unavailable', 'Trusted local state; no OS isolation']}

    def _approved(self, state, run=None):
        approval = state['plan_approval']
        if not approval:
            fail('plan_approval_required', 'Approve the current project plan first')
        if approval['digest'] != digest(content(state)):
            fail('stale_approval', 'Approved plan changed')
        if state['settings']['permissions']['read'] != 'allow':
            fail('capability_unavailable', 'Scoped context read unavailable')
        if inspect_source(state['project_root'], state['selected_files']) != state['source_context']:
            fail('stale_context', 'Selected source changed')
        if run and (run['approval_id'] != approval['approval_id'] or run['approved_digest'] != approval['digest']
                    or run['settings_digest'] != digest(state['settings'])):
            fail('stale_approval', 'Run belongs to an earlier approved plan/settings')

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

    def show(self):
        state = self._current()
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
                task.update(status=projected, reasons=reasons, simulated=phase == 'accepted')
        actions = copy.deepcopy(state.get('execution', {}).get('actions', {}))
        for action in actions.values():
            action['action_digest'] = action_digest(action)
            if runs[action['run_id']]['blockers'] and action['decision_status'] not in ('consumed', 'denied'):
                action['decision_status'] = 'invalidated'
        return self.envelope(state, {'runs': runs, 'actions': actions,
            'attempts': copy.deepcopy(state.get('execution', {}).get('attempts', {})),
            'usage': {r: usage_summary(state, r) for r in ('codex', 'agy')},
            'project_execution_complete': False, 'dispatchable': False, 'reason': 'real_executor_unavailable'})

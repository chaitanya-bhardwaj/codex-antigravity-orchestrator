import asyncio
import copy
import json
from pathlib import Path
import tempfile
import subprocess
import sys
import time
import unittest
from unittest.mock import patch

from duet.planning.models import PlanningError, content, digest, CAPABILITIES, settings
from duet.planning.service import PlanningService
from duet.planning.store import validate
from duet.execution.service import ExecutionService

PLAN = json.loads((Path(__file__).parent / 'fixtures/execution/plan.json').read_text())


class ExecutionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.project = self.root / 'project'
        self.project.mkdir()
        self.source = self.project / 'main.py'
        self.source.write_bytes(b"print('hello')\n")
        self.planning = PlanningService(self.root / 'session')
        self.planning.create({'operation_id': 'create', 'brief': 'Greeting option',
            'project_root': str(self.project), 'project_kind': 'python-cli', 'selected_files': ['main.py'],
            'settings': {'preset': 'basic-approvals', 'call_limits': {'codex': 6, 'agy': 8}}})
        self.counter = 0
        self.planning.confirm_planning(self.request(confirmed_digest=self.planning.show()['result']['planning_digest']))
        async def lead(_):
            return copy.deepcopy(PLAN)
        await self.planning.generate(self.request(intent='plan'), lead=lead)
        self.planning.approve(self.request(confirmed_digest=self.planning.show()['result']['plan_digest']))
        self.service = ExecutionService(self.root / 'session')

    async def asyncTearDown(self):
        self.tmp.cleanup()

    def request(self, **extra):
        self.counter += 1
        return {'operation_id': 'op' + str(self.counter),
                'expected_state_version': self.planning._current()['state_version'], **extra}

    def prepare(self, manifest=None):
        manifest = manifest or {}
        preview = self.service.preview(self.request(manifest=manifest))
        request = self.request(manifest=manifest, confirmed_digest=preview['result']['preparation_digest'])
        response = self.service.prepare(request)
        self.run_id = response['result']['run_id']
        return request, response

    def assert_code(self, code, function, *args, **kwargs):
        with self.assertRaises(PlanningError) as caught:
            function(*args, **kwargs)
        self.assertEqual(caught.exception.code, code)

    async def test_prepare_upgrade_preserves_approval_and_source(self):
        before = self.planning._current()
        original = self.planning.store.path.read_bytes()
        request, result = self.prepare()
        state = self.planning._current()
        self.assertEqual(state['schema_version'], 2)
        self.assertEqual((self.planning.store.root / 'state.schema1.backup.json').read_bytes(), original)
        self.assertEqual(state['plan_approval'], before['plan_approval'])
        self.assertEqual(digest(content(state)), digest(content(before)))
        self.assertEqual(state['usage'], {'codex': 1, 'agy': 0})
        self.assertEqual(self.service.prepare(request), result)
        shown = self.service.show()['result']
        self.assertEqual(shown['runs'][self.run_id]['tasks']['T3']['status'], 'waiting')
        self.assertFalse(shown['project_execution_complete'])
        self.assertEqual(self.source.read_bytes(), b"print('hello')\n")

    async def test_stale_context_unapproved_and_manifest_rejected(self):
        self.assert_code('invalid_input', self.service.preview, self.request(manifest={'retry_threshold': True}))
        preview = self.service.preview(self.request(manifest={}))
        self.source.write_text('changed')
        self.assert_code('stale_context', self.service.prepare,
                         self.request(manifest={}, confirmed_digest=preview['result']['preparation_digest']))
        self.assertEqual(self.planning._current()['schema_version'], 1)

    async def test_backup_failure_and_conflict_preserve_schema1(self):
        preview = self.service.preview(self.request(manifest={}))
        raw = self.planning.store.path.read_bytes()
        with patch('duet.planning.store.atomic_bytes', side_effect=OSError('fixture disk failure')):
            with self.assertRaises(OSError):
                self.service.prepare(self.request(manifest={}, confirmed_digest=preview['result']['preparation_digest']))
        self.assertEqual(self.planning.store.path.read_bytes(), raw)
        (self.planning.store.root / 'state.schema1.backup.json').write_bytes(b'conflict')
        self.assert_code('upgrade_conflict', self.service.prepare,
                         self.request(manifest={}, confirmed_digest=preview['result']['preparation_digest']))
        self.assertEqual(self.planning.store.path.read_bytes(), raw)

    async def test_second_run_and_planning_mutation_preserve_ledger(self):
        self.prepare()
        self.prepare()
        state = self.planning._current()
        self.assertEqual(len(state['execution']['runs']), 2)
        self.assertEqual(state['usage']['codex'], 1)
        self.planning.configure(self.request(settings=state['settings']))
        changed = self.planning._current()
        self.assertEqual(changed['execution'], state['execution'])
        self.assertIsNone(changed['plan_approval'])
        self.assertTrue(self.service.show()['result']['runs'][self.run_id]['blockers'])

    async def test_strict_schema_and_corrupt_state_preserved(self):
        self.prepare()
        state = self.planning._current()
        for alter in (lambda x: x.update(extra=True), lambda x: x.update(schema_version=9),
                      lambda x: x['execution']['actions'].update(bogus={})):
            changed = copy.deepcopy(state)
            alter(changed)
            with self.assertRaises(PlanningError):
                validate(changed)
        self.planning.store.path.write_bytes(b'{bad')
        self.assert_code('invalid_state', self.service.show)
        self.assertEqual(self.planning.store.path.read_bytes(), b'{bad')

    def action(self, kind='edit', **extra):
        return {'kind': kind, 'role': 'agy', 'scope': {'project_root': str(self.project.resolve()), 'paths': ['main.py']},
                'requirement_ids': ['R1'], 'required_categories': [], 'known_effects': ['Simulated scoped work'], **extra}

    def add_action(self, kind='edit', tid='T1', **extra):
        result = self.service.request_action(self.request(run_id=self.run_id, task_id=tid, action=self.action(kind, **extra)))
        return result['result']['action_id']

    async def test_permission_union_grant_and_strict_action_references(self):
        self.prepare()
        aid = self.add_action('combined', steps=['edit', 'install'])
        shown = self.service.show()['result']['actions'][aid]
        self.assertEqual(shown['decision_status'], 'pending')
        self.assertEqual(shown['required_categories'], ['edit', 'install'])
        req = self.request(run_id=self.run_id, action_id=aid, action_digest=shown['action_digest'], decision='allow')
        granted = self.service.decide(req)
        self.assertEqual(self.service.decide(req), granted)
        self.assertEqual(self.service.show()['result']['actions'][aid]['decision_status'], 'granted')
        self.assertEqual(self.planning._current()['usage'], {'codex': 1, 'agy': 0})
        state = self.planning._current()
        state['execution']['runs'][self.run_id]['tasks']['T1']['action_ids'] = []
        self.assert_code('invalid_state', validate, state)

    async def test_policy_denies_unknown_paths_and_changed_decisions(self):
        state = self.planning._current()
        changed = copy.deepcopy(state['settings'])
        changed['permissions']['delete'] = 'deny'
        self.planning.configure(self.request(settings=changed))
        self.planning.approve(self.request(confirmed_digest=self.planning.show()['result']['plan_digest']))
        self.prepare()
        aid = self.add_action('delete')
        record = self.service.show()['result']['actions'][aid]
        self.assertEqual(record['decision_status'], 'denied')
        self.assert_code('permission_denied', self.service.decide,
                         self.request(run_id=self.run_id, action_id=aid, action_digest=record['action_digest'], decision='allow'))
        for value in (self.action('shell'), self.action(scope={'project_root': str(self.project), 'paths': ['../secret']})):
            with self.assertRaises(PlanningError):
                self.service.request_action(self.request(run_id=self.run_id, task_id='T1', action=value))
        aid = self.add_action('install')
        action = self.service.show()['result']['actions'][aid]
        self.source.write_text('changed')
        self.assert_code('stale_context', self.service.decide,
                         self.request(run_id=self.run_id, action_id=aid, action_digest=action['action_digest'], decision='allow'))

    async def test_all_categories_both_presets_and_denies(self):
        from duet.execution.policy import evaluate
        from duet.execution.models import action_input
        self.prepare()
        state = self.planning._current()
        run = state['execution']['runs'][self.run_id]
        for preset in ('basic-approvals', 'all-approved'):
            for kind in CAPABILITIES:
                state['settings'] = settings({'preset': preset, 'call_limits': {'codex': 6, 'agy': 8}})
                value = self.action(kind)
                value['scope']['target'] = 'fixture-publication'
                run['confirmed_manifest']['publication_scopes'] = [
                    {'kind': p, 'target': 'fixture-publication', 'requirement_ids': ['R1']} for p in ('push', 'deploy')]
                record = {'id': 'action', 'run_id': self.run_id, 'task_id': 'T1', 'input': value,
                          'required_categories': action_input(value, state, run, 'T1'),
                          'authority_digest': 'a' * 64, 'decision_status': 'allowed', 'decision': None}
                expected = ('pending' if kind == 'merge' or state['settings']['permissions'][kind] == 'ask' else 'allowed')
                self.assertEqual(evaluate(state, run, record)[0], expected, (preset, kind))
                state['settings']['permissions'][kind] = 'deny'
                self.assertEqual(evaluate(state, run, record)[0], 'denied')
        self.assertEqual(self.planning._current()['usage'], {'codex': 1, 'agy': 0})

    async def test_upgrade_retry_after_main_save_failure(self):
        preview = self.service.preview(self.request(manifest={}))
        req = self.request(manifest={}, confirmed_digest=preview['result']['preparation_digest'])
        raw = self.planning.store.path.read_bytes()
        with patch('duet.planning.store.atomic_json', side_effect=OSError('fixture snapshot error')):
            with self.assertRaises(OSError):
                self.service.prepare(req)
        self.assertEqual(self.planning.store.path.read_bytes(), raw)
        self.assertEqual((self.planning.store.root / 'state.schema1.backup.json').read_bytes(), raw)
        result = self.service.prepare(req)
        self.assertEqual(self.service.prepare(req), result)

    async def test_saved_action_tampering_and_scope_quota(self):
        self.prepare()
        aid = self.add_action()
        state = self.planning._current()
        changed = copy.deepcopy(state)
        changed['execution']['actions'][aid]['required_categories'] = []
        self.assert_code('invalid_state', validate, changed)
        changed = copy.deepcopy(state)
        changed['execution']['actions'][aid]['task_id'] = 'T2'
        self.assert_code('invalid_state', validate, changed)
        for data in (self.action('combined', steps=['combined']), self.action(required_categories=['bogus']),
                     self.action(known_effects=['x' * 4001]), self.action(scope={'project_root': str(self.project), 'paths': ['x'] * 33})):
            with self.assertRaises(PlanningError):
                self.service.request_action(self.request(run_id=self.run_id, task_id='T1', action=data))

    async def test_dispatch_counts_once_and_result_is_not_acceptance(self):
        from duet.execution.fixtures import FixtureExecutor
        self.prepare()
        aid = self.add_action()
        request = self.request(action_id=aid)
        fixture = FixtureExecutor()
        result = await self.service.dispatch(request, executor=fixture)
        self.assertEqual(await self.service.dispatch(request, executor=fixture), result)
        shown = self.service.show()['result']
        self.assertEqual(shown['usage']['agy']['reserved_calls'], 1)
        self.assertEqual(shown['runs'][self.run_id]['tasks']['T1']['phase'], 'review_pending')
        self.assertEqual(shown['runs'][self.run_id]['tasks']['T3']['status'], 'waiting')
        self.assertFalse(shown['project_execution_complete'])
        self.assertEqual(fixture.calls, 1)

    async def test_dispatch_rejects_unsupported_pending_and_stale_without_reserving(self):
        from duet.execution.fixtures import FixtureExecutor
        self.prepare()
        aid = self.add_action('install')
        with self.assertRaises(PlanningError):
            await self.service.dispatch(self.request(action_id=aid), executor=FixtureExecutor())
        aid = self.add_action()
        with self.assertRaises(PlanningError):
            await self.service.dispatch(self.request(action_id=aid), executor=object())
        self.source.write_text('changed')
        with self.assertRaises(PlanningError):
            await self.service.dispatch(self.request(action_id=aid), executor=FixtureExecutor())
        self.assertEqual(self.planning._current()['usage']['agy'], 0)

    async def test_dispatch_failures_and_lost_attachment_preserve_reservation(self):
        from duet.execution.fixtures import FixtureExecutor
        self.prepare()
        aid = self.add_action()
        with self.assertRaises(PlanningError):
            await self.service.dispatch(self.request(action_id=aid), executor=FixtureExecutor(outcome='fail'))
        self.assertEqual(self.planning._current()['usage']['agy'], 1)
        aid = self.add_action(tid='T2')
        with patch.object(self.service, '_attach', side_effect=OSError('fixture lost attachment')):
            with self.assertRaises(PlanningError):
                await self.service.dispatch(self.request(action_id=aid), executor=FixtureExecutor())
        state = self.planning._current()
        attempt_id = list(state['execution']['attempts'])[-1]
        self.assertEqual(state['execution']['attempts'][attempt_id]['status'], 'uncertain')
        self.service.reconcile(self.request(attempt_id=attempt_id))
        self.assertEqual(self.planning._current()['execution']['attempts'][attempt_id]['status'], 'validated')
        self.assertEqual(self.planning._current()['usage']['agy'], 2)

    async def test_active_owner_blocks_reconciliation_and_cancellation_is_uncertain(self):
        from duet.execution.fixtures import FixtureExecutor
        self.prepare()
        started, release = asyncio.Event(), asyncio.Event()
        async def hook(_):
            started.set()
            await release.wait()
        aid = self.add_action()
        pending = asyncio.create_task(self.service.dispatch(self.request(action_id=aid), executor=FixtureExecutor(hook=hook)))
        await started.wait()
        attempt = list(self.planning._current()['execution']['attempts'])[-1]
        self.assert_code('task_busy', self.service.reconcile, self.request(attempt_id=attempt))
        pending.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await pending
        self.assertEqual(self.planning._current()['execution']['attempts'][attempt]['status'], 'uncertain')
        self.assertEqual(self.planning._current()['usage']['agy'], 1)

    async def reviewed(self, verdict='approve', retry_of=None, lead_decision=None):
        from duet.execution.fixtures import FixtureExecutor
        aid = self.add_action()
        extra = {'retry_of': retry_of} if retry_of else {}
        built = await self.service.dispatch(self.request(action_id=aid, **extra), executor=FixtureExecutor())
        bid = built['result']['attempt_id']
        evidence, _ = self.service._read_evidence(bid, self.planning._current()['execution']['attempts'][bid])
        review = {'builder_attempt_id': bid, 'builder_result_digest': evidence['result_digest'],
                  'verdict': verdict, 'checks': ['Simulated requirement check'], 'fixes': ['Correct simulated defect'] if verdict == 'reject' else []}
        if lead_decision:
            review['escalation_decision'] = lead_decision
        fixture = FixtureExecutor(review=review)
        rid = self.add_action('read', role='codex')
        await self.service.dispatch(self.request(action_id=rid), executor=fixture)
        return bid, review['builder_result_digest'], fixture

    async def test_matching_review_unblocks_dependency_and_stays_simulated(self):
        self.prepare()
        await self.reviewed()
        shown = self.service.show()['result']
        self.assertEqual(shown['runs'][self.run_id]['tasks']['T1']['phase'], 'accepted')
        self.assertEqual(shown['runs'][self.run_id]['tasks']['T3']['status'], 'ready')
        self.assertTrue(shown['runs'][self.run_id]['tasks']['T1']['simulated'])
        self.assertEqual(shown['usage']['codex']['reserved_calls'], 2)
        self.assertEqual(shown['usage']['agy']['reserved_calls'], 1)
        self.assertFalse(shown['project_execution_complete'])

    async def test_basic_rejection_threshold_and_decision_history(self):
        self.prepare()
        previous = None
        for number in range(3):
            previous, result_digest, _ = await self.reviewed('reject', retry_of=previous)
            task = self.service.show()['result']['runs'][self.run_id]['tasks']['T1']
            self.assertEqual(task['rejection_count'], number + 1)
            self.assertEqual('escalation_required' in task['reasons'], number == 2)
        req = self.request(run_id=self.run_id, task_id='T1', rejected_result_digest=result_digest, decision='block', rationale='Inspect first')
        self.service.resolve_escalation(req)
        req = self.request(run_id=self.run_id, task_id='T1', rejected_result_digest=result_digest, decision='continue', rationale='Try scoped fix')
        first = self.service.resolve_escalation(req)
        self.assertEqual(self.service.resolve_escalation(req), first)
        task = self.service.show()['result']['runs'][self.run_id]['tasks']['T1']
        self.assertEqual(task['next_escalation'], 6)
        self.assertEqual(len(task['escalation_history']), 2)
        self.assertEqual(task['rejection_count'], 3)
        self.assertEqual(self.service.show()['result']['runs'][self.run_id]['tasks']['T2']['status'], 'ready')
        await self.reviewed('reject', retry_of=previous)
        task = self.service.show()['result']['runs'][self.run_id]['tasks']['T1']
        self.assertEqual(task['rejection_count'], 4)
        self.assertNotIn('escalation_required', task['reasons'])

    async def test_all_approved_requires_saved_internal_lead_decision(self):
        state = self.planning._current()
        settings_value = copy.deepcopy(state['settings'])
        settings_value['preset'] = 'all-approved'
        self.planning.configure(self.request(settings=settings_value))
        self.planning.approve(self.request(confirmed_digest=self.planning.show()['result']['plan_digest']))
        self.prepare({'retry_threshold': 1})
        bid, result_digest, fixture = await self.reviewed('reject', lead_decision='continue')
        req = self.request(run_id=self.run_id, task_id='T1', rejected_result_digest=result_digest, decision='continue', rationale='Lead scoped correction')
        self.assert_code('capability_unavailable', self.service.resolve_escalation, req)
        self.service._resolve_escalation(req, fixture=fixture)
        task = self.planning._current()['execution']['runs'][self.run_id]['tasks']['T1']
        self.assertEqual(task['escalation_decision']['actor'], 'lead')
        self.assertEqual(task['next_escalation'], 2)

    async def test_uncertain_retry_requires_effects_confirmation_and_new_call(self):
        from duet.execution.fixtures import FixtureExecutor
        self.prepare()
        async def cancel(_):
            raise asyncio.CancelledError()
        aid = self.add_action()
        with self.assertRaises(asyncio.CancelledError):
            await self.service.dispatch(self.request(action_id=aid), executor=FixtureExecutor(hook=cancel))
        previous = list(self.planning._current()['execution']['attempts'])[-1]
        aid = self.add_action()
        req = self.request(action_id=aid, retry_of=previous)
        with self.assertRaises(PlanningError):
            await self.service.dispatch(req, executor=FixtureExecutor())
        req = self.request(action_id=aid, retry_of=previous, confirmed_uncertain_effects_digest=self.service.uncertain_digest(self.planning._current()['execution']['attempts'][previous]))
        await self.service.dispatch(req, executor=FixtureExecutor())
        self.assertEqual(self.planning._current()['usage']['agy'], 2)
        self.assertEqual(self.planning._current()['execution']['attempts'][previous]['status'], 'uncertain')

    async def test_conflicting_evidence_and_stale_return_do_not_overwrite(self):
        from duet.execution.fixtures import FixtureExecutor
        self.prepare()
        aid = self.add_action()
        async def change_source(_):
            self.source.write_text('external change')
        result = await self.service.dispatch(self.request(action_id=aid), executor=FixtureExecutor(hook=change_source))
        self.assertFalse(result['result']['attached'])
        attempt_id = result['result']['attempt_id']
        path = self.service._evidence_path(attempt_id)
        evidence = json.loads(path.read_text())
        evidence['attempt']['model'] = 'different-model'
        path.write_text(json.dumps(evidence))
        self.assert_code('evidence_conflict', self.service.reconcile, self.request(attempt_id=attempt_id))
        self.assertEqual(self.planning._current()['execution']['attempts'][attempt_id]['status'], 'validated')
        self.assertNotEqual(self.planning._current()['execution']['runs'][self.run_id]['tasks']['T1']['phase'], 'accepted')

    async def contenders(self, entries):
        gate = self.root / 'gate'
        workers = []
        try:
            for number, (kind, request) in enumerate(entries):
                request_file, ready = self.root / f'request-{number}.json', self.root / f'ready-{number}'
                request_file.write_text(json.dumps(request))
                proc = subprocess.Popen([sys.executable, '-B', str(Path(__file__).parent / 'fixtures/execution/contender.py'),
                    kind, str(self.service.store.root), str(request_file), str(gate), str(ready)],
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                workers.append((proc, ready))
            deadline = time.monotonic() + 15
            while not all(ready.exists() for _, ready in workers):
                self.assertLess(time.monotonic(), deadline)
                await asyncio.sleep(.02)
            gate.write_text('go')
            results = []
            for proc, _ in workers:
                out, err = await asyncio.to_thread(proc.communicate, timeout=20)
                self.assertEqual(proc.returncode, 0, err)
                results.append(json.loads(out)['outcome'])
            return results
        finally:
            for proc, _ in workers:
                if proc.poll() is None:
                    proc.kill()
                    proc.communicate()

    async def last_codex_call(self):
        state = self.planning._current()
        selected = copy.deepcopy(state['settings'])
        selected['call_limits']['codex'] = 2
        self.planning.configure(self.request(settings=selected))
        self.planning.confirm_planning(self.request(confirmed_digest=self.planning.show()['result']['planning_digest']))
        self.planning.approve(self.request(confirmed_digest=self.planning.show()['result']['plan_digest']))

    async def test_planning_and_execution_compete_for_last_call(self):
        await self.last_codex_call()
        self.prepare()
        aid = self.add_action('read', role='codex')
        results = await self.contenders([('planning', self.request(intent='Simulated replacement plan')),
                                         ('execution', self.request(action_id=aid))])
        self.assertEqual(results.count('completed'), 1, results)
        self.assertEqual(self.planning._current()['usage']['codex'], 2)

    async def test_separate_runs_compete_for_last_call(self):
        await self.last_codex_call()
        self.prepare()
        a = self.add_action('read', role='codex')
        self.prepare()
        b = self.add_action('read', role='codex')
        results = await self.contenders([('execution', self.request(action_id=a)), ('execution', self.request(action_id=b))])
        self.assertEqual(results.count('completed'), 1, results)
        self.assertEqual(self.planning._current()['usage']['codex'], 2)

    async def test_unknown_reservation_save_outcome_never_launches(self):
        from duet.execution.fixtures import FixtureExecutor
        from duet.planning.store import atomic_json
        self.prepare()
        aid = self.add_action()
        fixture = FixtureExecutor()
        def save_then_fail(path, value):
            atomic_json(path, value)
            raise OSError('Lost acknowledgement after replace')
        with patch('duet.planning.store.atomic_json', side_effect=save_then_fail):
            with self.assertRaises(PlanningError):
                await self.service.dispatch(self.request(action_id=aid), executor=fixture)
        self.assertEqual(fixture.calls, 0)
        state = self.planning._current()
        attempt = list(state['execution']['attempts'])[-1]
        self.assertEqual(state['usage']['agy'], 1)
        self.service.reconcile(self.request(attempt_id=attempt))
        self.assertEqual(self.planning._current()['execution']['attempts'][attempt]['status'], 'uncertain')

    async def test_late_old_evidence_cannot_accept_newer_attempt(self):
        from duet.execution.fixtures import FixtureExecutor
        self.prepare()
        aid = self.add_action()
        with patch.object(self.service, '_attach', side_effect=OSError('Interrupted')):
            with self.assertRaises(PlanningError):
                await self.service.dispatch(self.request(action_id=aid), executor=FixtureExecutor())
        old = list(self.planning._current()['execution']['attempts'])[-1]
        old_record = self.planning._current()['execution']['attempts'][old]
        await self.service.dispatch(self.request(action_id=self.add_action(), retry_of=old,
                                   confirmed_uncertain_effects_digest=self.service.uncertain_digest(old_record)), executor=FixtureExecutor())
        phase = self.planning._current()['execution']['runs'][self.run_id]['tasks']['T1']['phase']
        response = self.service.reconcile(self.request(attempt_id=old))
        self.assertFalse(response['result']['attached'])
        self.assertEqual(self.planning._current()['execution']['runs'][self.run_id]['tasks']['T1']['phase'], phase)

    async def test_changed_inputs_after_reservation_prevent_launch_but_keep_call(self):
        from duet.execution.fixtures import FixtureExecutor
        self.prepare()
        aid = self.add_action()
        fixture = FixtureExecutor()
        current = self.service._current
        count = 0
        def changed_current():
            nonlocal count
            state = current()
            count += 1
            if count == 2:
                self.source.write_text('changed after reservation')
            return state
        with patch.object(self.service, '_current', side_effect=changed_current):
            with self.assertRaises(PlanningError):
                await self.service.dispatch(self.request(action_id=aid), executor=fixture)
        self.assertEqual(fixture.calls, 0)
        self.assertEqual(self.planning._current()['usage']['agy'], 1)

    async def test_evidence_write_failure_and_invalid_result_retain_allowance(self):
        from duet.execution.fixtures import FixtureExecutor
        self.prepare()
        aid = self.add_action()
        with patch('duet.execution.service.atomic_json', side_effect=OSError('fixture evidence write failure')):
            with self.assertRaises(PlanningError):
                await self.service.dispatch(self.request(action_id=aid), executor=FixtureExecutor())
        state = self.planning._current()
        self.assertEqual(state['usage']['agy'], 1)
        self.assertEqual(list(state['execution']['attempts'].values())[-1]['status'], 'uncertain')
        aid = self.add_action(tid='T2')
        with self.assertRaises(PlanningError):
            await self.service.dispatch(self.request(action_id=aid), executor=FixtureExecutor(outcome='invalid'))
        self.assertEqual(self.planning._current()['usage']['agy'], 2)

    async def test_synthetic_acceptance_and_lost_usage_rejected(self):
        self.prepare()
        state = self.planning._current()
        state['execution']['runs'][self.run_id]['tasks']['T1']['phase'] = 'accepted'
        self.assert_code('invalid_state', validate, state)
        state = self.planning._current()
        state['usage']['codex'] = 0
        self.assert_code('invalid_state', validate, state)

    async def test_snapshot_limit_matches_written_unicode_encoding(self):
        self.prepare()
        before = self.planning.store.path.read_bytes()
        state = self.planning._current()
        state['events'].append({'fixture': '\u03bb' * 100})
        written_size = len((json.dumps(state, indent=2) + '\n').encode('utf-8'))
        with patch('duet.planning.store.MAX_STATE', written_size - 1):
            self.assert_code('invalid_input', self.planning.store.save, state)
        self.assertEqual(self.planning.store.path.read_bytes(), before)

    async def test_moved_session_cannot_upgrade_inside_target_inputs(self):
        moved = self.project / 'moved-session'
        moved.mkdir()
        original = self.planning.store.path.read_bytes()
        (moved / 'state.json').write_bytes(original)
        service = ExecutionService(moved)
        self.assert_code('scope_unavailable', service.preview, self.request(manifest={}))
        self.assertEqual((moved / 'state.json').read_bytes(), original)
        self.assertFalse((moved / 'state.schema1.backup.json').exists())
        self.assertEqual(self.source.read_bytes(), b"print('hello')\n")

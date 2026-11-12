import asyncio
import copy
import json
from pathlib import Path
import tempfile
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

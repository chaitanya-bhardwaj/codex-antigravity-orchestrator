"""Approved build-loop preparation without agents, checks or target edits."""
import copy
import unittest

from build_helpers import BuildFixture
from duet.planning.models import PlanningError, digest
from duet.planning.store import validate


class BuildPolicyTests(unittest.TestCase):
    def setUp(self):
        from duet.builds.service import BuildService
        self.fixture = BuildFixture(self, git=True)
        self.workspace_service, self.wid, self.work = self.fixture.workspace()
        self.service = BuildService(self.fixture.planning.store.root)

    def proposed(self, **policy):
        return {'expected_state_version': self.fixture.planning._current()['state_version'],
                'run_id': self.fixture.run_id, 'task_id': 'T1', 'workspace_id': self.wid,
                'policy': {'read_paths': ['main.py'], 'checks': [],
                           'execution_policy': 'static', 'context_limit': 1048576,
                           'agent_seconds': 90, 'check_seconds': 60, **policy}}

    def prepare(self, value=None):
        value = value or self.proposed()
        preview = self.service.preview(value)
        request = {**value, 'operation_id': 'prepare-build',
                   'confirmed_digest': preview['result']['confirmation_digest']}
        return request, self.service.prepare(request)

    def code(self, expected, function, *args):
        with self.assertRaises(PlanningError) as caught:
            function(*args)
        self.assertEqual(caught.exception.code, expected)

    def test_preview_prepare_replay_preserves_scope_usage_source_and_history(self):
        before = self.fixture.planning._current()
        raw = self.fixture.planning.store.path.read_bytes()
        shown = self.service.preview(self.proposed())
        self.assertEqual(self.fixture.planning.store.path.read_bytes(), raw)
        self.assertFalse(shown['result']['dispatch_available'])
        request, prepared = self.prepare()
        self.assertEqual(self.service.prepare(request), prepared)
        state = self.fixture.planning._current()
        self.assertEqual(state['schema_version'], 4)
        self.assertEqual(state['usage'], before['usage'])
        self.assertEqual(state['workspace_state'], before['workspace_state'])
        loop_id = prepared['result']['loop_id']
        self.assertIn(loop_id, state['build_state']['loops'])
        self.assertEqual(self.service.show()['result']['loops'][loop_id]['stage'], 'ready')
        self.assertFalse(self.service.show()['result']['project_execution_complete'])
        self.assertEqual(self.fixture.source.read_bytes(), b"print('hello')\n")
        self.assertEqual((self.work / 'main.py').read_bytes(), b"print('hello')\n")
        self.assertEqual((self.fixture.planning.store.root / 'state.schema3.backup.json').read_bytes(), raw)

    def test_changed_confirmation_and_stale_version_make_no_changes(self):
        proposed = self.proposed()
        preview = self.service.preview(proposed)
        proposed['policy']['agent_seconds'] = 91
        raw = self.fixture.planning.store.path.read_bytes()
        self.code('stale_approval', self.service.prepare, {**proposed,
            'operation_id': 'different', 'confirmed_digest': preview['result']['confirmation_digest']})
        self.assertEqual(self.fixture.planning.store.path.read_bytes(), raw)
        proposed['expected_state_version'] -= 1
        self.code('stale_state', self.service.preview, proposed)

    def test_unapproved_and_changed_original_source_are_not_reapproved_implicitly(self):
        self.fixture.source.write_bytes(b'changed\n')
        self.code('workspace_dirty', self.service.preview, self.proposed())
        self.fixture.source.write_bytes(b"print('hello')\n")
        state = self.fixture.planning._current()
        self.fixture.planning.configure(self.fixture.request(settings=state['settings']))
        self.code('plan_approval_required', self.service.preview, self.proposed())

    def test_private_or_unapproved_read_paths_and_dynamic_commands_are_refused(self):
        for changes in ({'read_paths': ['.env']}, {'read_paths': ['../outside']},
                        {'read_paths': ['missing.py']}, {'command': 'anything'},
                        {'context_limit': True}, {'agent_seconds': 901},
                        {'checks': ['arbitrary-shell-command']}):
            with self.subTest(changes=changes), self.assertRaises(PlanningError):
                self.service.preview(self.proposed(**changes))

    def test_duplicate_loop_and_cross_task_workspace_are_refused(self):
        self.prepare()
        self.code('operation_conflict', self.service.preview, self.proposed())
        value = self.proposed()
        value['task_id'] = 'T2'
        self.code('scope_unavailable', self.service.preview, value)

    def test_dependency_metadata_is_not_materialized_code(self):
        value = self.proposed()
        value['task_id'] = 'T3'
        self.code('dependency_base_unavailable', self.service.preview, value)

    def test_execution_policy_risks_and_missing_isolation_are_explicit(self):
        shown = self.service.preview(self.proposed(checks=['python-unittest-v1'],
            execution_policy='trusted-host'))['result']
        self.assertTrue(any('network' in risk for risk in shown['summary']['execution_risks']))
        self.code('execution_policy_required', self.service.preview,
                  self.proposed(checks=['python-unittest-v1']))
        self.code('required_isolation_unavailable', self.service.preview,
                  self.proposed(execution_policy='required-isolation'))

    def test_forged_loop_records_and_acceptance_are_rejected(self):
        _, prepared = self.prepare()
        current = self.fixture.planning._current()
        loop_id = prepared['result']['loop_id']
        for mutate in (lambda x: x['build_state']['loops'][loop_id].update(stage='accepted'),
                       lambda x: x['build_state']['loops'][loop_id].update(task_id='T2'),
                       lambda x: x['build_state']['loops'][loop_id]['confirmed_settings']['models'].update(codex='forged'),
                       lambda x: x['build_state']['acceptances'].update(forged={})):
            state = copy.deepcopy(current)
            mutate(state)
            self.code('invalid_state', validate, state)

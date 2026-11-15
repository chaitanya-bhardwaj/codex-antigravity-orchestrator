"""Build storage/accounting foundation; no live adapters or project execution."""
import asyncio
import copy
import unittest
from unittest.mock import patch

from build_helpers import BuildFixture
from duet.execution.fixtures import FixtureExecutor
from duet.planning.models import PlanningError, content, digest
from duet.planning.store import MAX_STATE, validate


class BuildStateTests(unittest.TestCase):
    def setUp(self):
        self.fixture = BuildFixture(self)
        self.planning = self.fixture.planning
        self.store = self.planning.store

    def code(self, expected, function, *args):
        with self.assertRaises(PlanningError) as caught:
            function(*args)
        self.assertEqual(caught.exception.code, expected)

    def schema3(self):
        with self.store.transaction() as state:
            self.store.upgrade_workspaces(state)
            self.store.save(state)

    def schema4(self):
        with self.store.transaction() as state:
            self.store.upgrade_builds(state)
            self.store.save(state)

    def test_upgrade_preserves_approval_ledger_and_old_namespaces(self):
        self.schema3()
        before = self.planning._current()
        raw = self.store.path.read_bytes()
        self.schema4()
        after = self.planning._current()
        self.assertEqual(after['schema_version'], 4)
        self.assertEqual(set(after['build_state']),
            {'loops', 'steps', 'proposals', 'effects', 'checks', 'reviews', 'acceptances'})
        self.assertTrue(all(value == {} for value in after['build_state'].values()))
        self.assertEqual((self.store.root / 'state.schema3.backup.json').read_bytes(), raw)
        self.assertEqual(after['plan_approval'], before['plan_approval'])
        self.assertEqual(after['usage'], before['usage'])
        self.assertEqual(after['execution'], before['execution'])
        self.assertEqual(after['workspace_state'], before['workspace_state'])
        self.assertEqual(digest(content(after)), digest(content(before)))
        saved = self.store.path.read_bytes()
        self.schema4()
        self.assertEqual(self.store.path.read_bytes(), saved)
        self.assertEqual((self.store.root / 'state.schema3.backup.json').read_bytes(), raw)

    def test_backup_failure_and_conflict_preserve_schema3(self):
        self.schema3()
        raw = self.store.path.read_bytes()
        with patch('duet.planning.store.atomic_bytes', side_effect=OSError('Fixture disk full')):
            with self.assertRaises(OSError):
                self.schema4()
        self.assertEqual(self.store.path.read_bytes(), raw)
        (self.store.root / 'state.schema3.backup.json').write_bytes(b'foreign backup')
        self.code('upgrade_conflict', self.schema4)
        self.assertEqual(self.store.path.read_bytes(), raw)

    def test_schema2_must_pass_through_workspace_upgrade_first(self):
        raw = self.store.path.read_bytes()
        self.code('invalid_state', self.schema4)
        self.assertEqual(self.store.path.read_bytes(), raw)
        self.assertFalse((self.store.root / 'state.schema3.backup.json').exists())
        self.schema3()
        self.schema4()
        self.assertEqual(self.planning._current()['schema_version'], 4)

    def test_unsaved_workspace_upgrade_cannot_mislabel_backup(self):
        raw = self.store.path.read_bytes()
        with self.store.transaction() as state:
            self.store.upgrade_workspaces(state)
            self.code('invalid_state', self.store.upgrade_builds, state)
        self.assertEqual(self.store.path.read_bytes(), raw)
        self.assertFalse((self.store.root / 'state.schema3.backup.json').exists())

    def test_schema4_preserved_by_existing_upgrade_and_configure(self):
        self.schema3()
        self.schema4()
        before = self.planning._current()
        with self.store.transaction() as state:
            self.store.upgrade(state)
            self.store.upgrade_workspaces(state)
            self.store.save(state)
        self.fixture.prepare_run()
        after = self.planning._current()
        self.assertEqual(after['schema_version'], 4)
        self.assertEqual(after['build_state'], before['build_state'])
        self.assertEqual(len(after['execution']['runs']), 2)
        self.planning.configure(self.fixture.request(settings=after['settings']))
        self.assertEqual(self.planning._current()['build_state'], before['build_state'])
        self.assertIsNone(self.planning._current()['plan_approval'])

    def test_fixture_execution_still_works_after_upgrade(self):
        self.schema3()
        self.schema4()
        execution = self.fixture.execution
        action = execution.request_action(self.fixture.request(run_id=self.fixture.run_id,
            task_id='T1', action={'kind': 'edit', 'role': 'agy',
            'scope': {'project_root': str(self.fixture.project), 'paths': ['main.py']},
            'requirement_ids': ['R1'], 'required_categories': [],
            'known_effects': ['Fixture only; no source edit']}))['result']['action_id']
        result = asyncio.run(execution.dispatch(self.fixture.request(action_id=action),
                                               executor=FixtureExecutor()))
        attempt_id = result['result']['attempt_id']
        self.assertEqual(self.planning._current()['execution']['attempts'][attempt_id]['status'], 'validated')
        self.assertEqual(self.planning._current()['schema_version'], 4)
        self.assertEqual(self.fixture.source.read_bytes(), b"print('hello')\n")

    def test_unknown_and_not_yet_supported_build_records_fail_closed(self):
        self.schema3()
        self.schema4()
        valid = self.planning._current()
        for change in (lambda s: s['build_state'].update(unknown={}),
                       lambda s: s['build_state'].pop('checks'),
                       lambda s: s['build_state'].update(steps=[]),
                       lambda s: s['build_state']['loops'].update(forged={'stage': 'accepted'}),
                       lambda s: s['workspace_state']['records'].update(forged={}),
                       lambda s: s['execution']['actions'].update(forged={})):
            state = copy.deepcopy(valid)
            change(state)
            self.code('invalid_state', validate, state)
        # The storage envelope alone confers no dispatch/acceptance capability.
        self.assertEqual(validate(valid), valid)

    def test_schema4_cannot_bypass_snapshot_size_limit(self):
        self.schema3()
        self.schema4()
        raw = self.store.path.read_bytes()
        state = self.planning._current()
        state['events'] = [{'fixture': 'x' * MAX_STATE}]
        self.code('invalid_input', self.store.save, state)
        self.assertEqual(self.store.path.read_bytes(), raw)

    def test_real_workspace_survives_upgrade_and_existing_capture(self):
        other = BuildFixture(self, git=True)
        service, wid, work = other.workspace()
        original = other.git('rev-parse', 'HEAD')
        with other.planning.store.transaction() as state:
            other.planning.store.upgrade_builds(state)
            other.planning.store.save(state)
        (work / 'main.py').write_bytes(b"print('workspace candidate')\n")
        preview = service.preview_capture({'workspace_id': wid,
            'expected_state_version': other.planning._current()['state_version']})
        captured = service.capture(other.request(workspace_id=wid,
            confirmed_digest=preview['result']['confirmation_digest']))
        self.assertIn('candidate_id', captured['result'])
        self.assertEqual(other.planning._current()['schema_version'], 4)
        self.assertEqual(other.git('rev-parse', 'HEAD'), original)
        self.assertEqual(other.source.read_bytes(), b"print('hello')\n")


class BuildAccountingTests(unittest.TestCase):
    """Pure ledger tests: lifecycle records are validated separately by Store."""

    def setUp(self):
        self.state = {'attempts': {'plan': {'reservation': 1,
            'usage': {'input_tokens': 10, 'output_tokens': 2, 'elapsed_seconds': 0.5}}},
            'execution': {'attempts': {'fixture': {'role': 'agy', 'reservation': 1,
                'usage': {'input_tokens': 3, 'output_tokens': 1, 'elapsed_seconds': 0.2}}}},
            'build_state': {'steps': {}}, 'usage': {'codex': 1, 'agy': 1},
            'settings': {'call_limits': {'codex': 5, 'agy': 5}}}

    def code(self, expected, function, *args):
        with self.assertRaises(PlanningError) as caught:
            function(*args)
        self.assertEqual(caught.exception.code, expected)

    def add(self, role, *, status='validated', usage=None):
        from duet.session import reserve
        ordinal = reserve(self.state, role)
        self.state['build_state']['steps'][role + str(ordinal)] = {
            'role': role, 'reservation': ordinal, 'status': status, 'usage': usage}
        return ordinal

    def test_shared_ordinals_totals_and_no_double_collection(self):
        from duet.session import usage_summary, validate_accounting
        self.assertEqual(self.add('codex', usage={'input_tokens': 7, 'output_tokens': 4,
            'elapsed_seconds': 1.25, 'source': 'adapter'}), 2)
        self.assertEqual(self.add('agy', usage={'input_tokens': 8, 'output_tokens': 2,
            'elapsed_seconds': 0.3, 'source': 'fixture'}), 2)
        validate_accounting(self.state)
        lead, builder = (usage_summary(self.state, role) for role in ('codex', 'agy'))
        self.assertEqual(lead['tokens'], {'input_tokens': 17, 'output_tokens': 6, 'total_tokens': 23})
        self.assertEqual(lead['elapsed_seconds'], 1.75)
        self.assertEqual(builder['tokens']['total_tokens'], 14)
        self.assertEqual(builder['elapsed_seconds'], 0.5)
        self.assertEqual(lead['reserved_calls'], 2)
        self.assertEqual(builder['remaining_calls'], 3)
        self.assertIn('provider-internal', lead['call_unit'])

    def test_unknown_and_abandoned_calls_are_not_refunded(self):
        from duet.session import usage_summary, validate_accounting
        for status in ('reserved', 'running', 'returned', 'uncertain', 'failed', 'abandoned'):
            with self.subTest(status=status):
                state = copy.deepcopy(self.state)
                self.add('agy', status=status)
                validate_accounting(self.state)
                summary = usage_summary(self.state, 'agy')
                self.assertEqual(summary['reserved_calls'], 2)
                self.assertEqual(summary['remaining_calls'], 3)
                self.assertIsNone(summary['tokens'])
                self.assertIsNone(summary['elapsed_seconds'])
                self.state = state

    def test_budget_denial_does_not_change_state(self):
        from duet.session import reserve
        self.state['settings']['call_limits']['agy'] = 2
        self.add('agy', status='uncertain')
        before = copy.deepcopy(self.state)
        self.code('budget_exhausted', reserve, self.state, 'agy')
        self.assertEqual(self.state, before)
        self.code('invalid_input', reserve, self.state, 'unknown')
        self.assertEqual(self.state, before)

    def test_combined_quota_counts_all_three_record_collections(self):
        from duet.session import reserve, validate_accounting
        self.state['settings']['call_limits']['agy'] = 1000
        self.state['build_state']['steps'] = {str(i): {'role': 'agy', 'reservation': i + 2}
                                               for i in range(254)}
        self.state['usage']['agy'] = 255
        validate_accounting(self.state)
        before = copy.deepcopy(self.state)
        self.code('quota_exceeded', reserve, self.state, 'agy')
        self.assertEqual(self.state, before)
        self.state['build_state']['steps']['overflow'] = {'role': 'agy', 'reservation': 256}
        self.state['usage']['agy'] = 256
        self.code('invalid_state', validate_accounting, self.state)

    def test_duplicate_ordinals_across_collections_are_rejected(self):
        from duet.session import validate_accounting
        self.state['build_state']['steps']['duplicate'] = {'role': 'agy', 'reservation': 1}
        self.code('invalid_state', validate_accounting, self.state)
        self.state['build_state']['steps'] = {'duplicate': {'role': 'codex', 'reservation': 1}}
        self.code('invalid_state', validate_accounting, self.state)
        self.state['build_state']['steps'] = {'badrole': {'role': 'unknown', 'reservation': 1}}
        self.code('invalid_state', validate_accounting, self.state)

    def test_missing_measurements_remain_unknown_without_losing_known_time(self):
        from duet.session import usage_summary
        self.add('codex', usage={'input_tokens': None, 'output_tokens': None,
                                'elapsed_seconds': 0.25, 'source': 'unavailable'})
        summary = usage_summary(self.state, 'codex')
        self.assertIsNone(summary['tokens'])
        self.assertEqual(summary['elapsed_seconds'], 0.75)

    def test_old_schema_without_builds_retains_same_summary(self):
        from duet.session import usage_summary, validate_accounting
        before = usage_summary(self.state, 'codex')
        del self.state['build_state']
        validate_accounting(self.state)
        self.assertEqual(usage_summary(self.state, 'codex'), before)

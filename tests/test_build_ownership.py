"""Cross-interface durable build ownership; no account-backed execution."""
import asyncio
import copy
from pathlib import Path
import sys
import unittest
import json
import uuid
from unittest.mock import patch

from build_helpers import BuildFixture
from duet.planning.models import PlanningError, digest
from duet.process import run_process
from duet.workspaces.service import RepositoryCoordinator


class BuildOwnershipTests(unittest.TestCase):
    def setUp(self):
        from duet.builds.ownership import BuildJournal
        from duet.builds.service import BuildService
        self.journal_type = BuildJournal
        self.fixture = BuildFixture(self, git=True)
        self.ws, self.wid, self.work = self.fixture.workspace()
        self.service = BuildService(self.fixture.planning.store.root)
        value = {'expected_state_version': self.fixture.planning._current()['state_version'],
            'run_id': self.fixture.run_id, 'task_id': 'T1', 'workspace_id': self.wid,
            'policy': {'read_paths': ['main.py'], 'checks': ['python-syntax-v1'], 'execution_policy': 'static'}}
        preview = self.service.preview(value)
        self.loop_id = self.service.prepare({**value, 'operation_id': 'loop',
            'confirmed_digest': preview['result']['confirmation_digest']})['result']['loop_id']
        self.common = self.fixture.project / '.git'

    def code(self, expected, function, *args, **kwargs):
        with self.assertRaises(PlanningError) as caught:
            function(*args, **kwargs)
        self.assertEqual(caught.exception.code, expected)

    def journal(self, operation='effect'):
        return self.journal_type(self.service, self.loop_id, operation)

    def start(self, journal, kind='check'):
        payload = {'check_id': 'python-syntax-v1', 'definition_digest': 'a' * 64,
                   'revision_digest': digest(self.service.show()['result']['loops'][self.loop_id]['revision'])}
        if kind == 'inference':
            payload = {'step_id': '1' * 32, 'role': 'agy', 'purpose': 'build',
                       'context_digest': 'b' * 64, 'capability_digest': 'c' * 64}
        if kind == 'apply':
            payload = {'proposal_digest': 'd' * 64, 'paths': ['main.py'],
                       'before_inventory': 'e' * 64, 'after_inventory': 'f' * 64}
        return journal.start(kind, payload, self.fixture.planning._current()['state_version'])

    def peek(self):
        return RepositoryCoordinator.peek(self.common, 'sha1')

    def test_pending_all_kinds_block_other_interfaces_and_release_native_locks(self):
        for kind in ('inference', 'apply', 'check'):
            with self.subTest(kind=kind):
                journal = self.journal(kind)
                self.start(journal, kind)
                # Lock acquisition succeeds; durable receipt, not held OS locks, blocks.
                with RepositoryCoordinator(self.common, 'sha1', 'different-session', 'inspect') as repo:
                    self.code('repository_uncertain', repo.require_clear)
                self.code('repository_uncertain', self.peek)
                self.assertEqual(self.service.show()['result']['loops'][self.loop_id]['status'], 'blocked')
                self.code('repository_uncertain', self.ws.preview_capture,
                    {'workspace_id': self.wid, 'expected_state_version': self.fixture.planning._current()['state_version']})
                self.code('build_uncertain', self.ws.preview_remove,
                    {'workspace_id': self.wid, 'expected_state_version': self.fixture.planning._current()['state_version']})
                self.code('build_uncertain', self.ws.preview_create, {
                    'workspace_id': uuid.uuid4().hex, 'run_id': self.fixture.run_id, 'task_id': 'T2',
                    'expected_state_version': self.fixture.planning._current()['state_version'],
                    'policy': copy.deepcopy(self.fixture.planning._current()['workspace_state']['records'][self.wid]['policy'])})
                if kind != 'check':
                    self.code('capability_unavailable', journal.before, 'a' * 64, 'b' * 64)
                # Dispose only this test fixture's pending metadata through a known
                # not-launched outcome; no force, retry or external effect.
                journal.fail_before_launch('fixture-not-launched')
                self.assertIsNotNone(self.peek())

    def test_missing_receipt_is_detected_repository_wide(self):
        journal = self.journal()
        self.start(journal)
        path = self.common / 'duet-workspaces/mutations' / (journal.token + '.json')
        path.unlink()
        self.code('repository_uncertain', self.peek)
        self.code('repository_uncertain', self.start, self.journal('new-effect'))

    def test_check_process_records_cleanup_before_terminal_session_and_receipt(self):
        journal = self.journal()
        self.start(journal)
        argv = [sys.executable, '-I', '-S', '-c', "print('fixed offline check')"]
        command = digest(argv)
        journal.before(command, 'b' * 64)
        result = asyncio.run(run_process(argv, self.work, self.fixture.root / 'check',
            10, require_process_proof=True))
        journal.after(result)
        finished = journal.finish({'exit': result['exit'], 'command_digest': command})
        self.assertEqual(journal.finish({'exit': result['exit'], 'command_digest': command}), finished)
        self.assertIsNotNone(self.peek())
        self.assertEqual(self.fixture.source.read_bytes(), b"print('hello')\n")
        self.assertEqual(self.fixture.planning._current()['usage'], {'codex': 1, 'agy': 0})

    def test_terminal_session_before_receipt_failure_keeps_all_mutations_blocked(self):
        journal = self.journal()
        self.start(journal)
        original = RepositoryCoordinator.save_receipt
        def fail_terminal(repo, receipt):
            if receipt['status'] == 'failed':
                raise OSError('Fixture terminal receipt failure')
            return original(repo, receipt)
        with patch.object(RepositoryCoordinator, 'save_receipt', fail_terminal):
            with self.assertRaises(OSError):
                journal.fail_before_launch('known-not-started')
        self.assertEqual(self.fixture.planning._current()['build_state']['effects']['effect']['status'], 'failed')
        self.code('repository_uncertain', self.peek)
        self.assertTrue(self.service.show()['result']['repository_blockers'])

    def test_changed_workspace_cannot_run_a_check_against_old_revision(self):
        journal = self.journal()
        self.start(journal)
        (self.work / 'main.py').write_bytes(b"print('unreviewed external change')\n")
        self.code('check_content_changed', journal.before, 'a'*64, 'b'*64)
        self.assertEqual(self.fixture.planning._current()['build_state']['effects']['effect']['process_state'], 'not_started')

    def test_fixture_dispatch_cannot_bypass_pending_build_intent_or_spend(self):
        from duet.execution.fixtures import FixtureExecutor
        journal = self.journal()
        self.start(journal)
        action = self.fixture.execution.request_action(self.fixture.request(
            run_id=self.fixture.run_id, task_id='T2', action={
                'kind': 'read', 'role': 'agy', 'scope': {'project_root': str(self.fixture.project), 'paths': ['main.py']},
                'requirement_ids': ['R1'], 'required_categories': [], 'known_effects': ['Fixture only']}))
        executor = FixtureExecutor()
        before = copy.deepcopy(self.fixture.planning._current()['usage'])
        with self.assertRaises(PlanningError) as caught:
            asyncio.run(self.fixture.execution.dispatch(self.fixture.request(action_id=action['result']['action_id']), executor=executor))
        self.assertEqual(caught.exception.code, 'build_uncertain')
        self.assertEqual(executor.calls, 0)
        self.assertEqual(self.fixture.planning._current()['usage'], before)

    def test_other_session_fixture_dispatch_observes_shared_repository_blocker(self):
        from build_helpers import PLAN
        from duet.planning.service import PlanningService
        from duet.execution.service import ExecutionService
        from duet.execution.fixtures import FixtureExecutor
        other = PlanningService(self.fixture.root / 'other-session')
        def request(**extra):
            return {'operation_id': uuid.uuid4().hex,
                    'expected_state_version': other._current()['state_version'], **extra}
        other.create({'operation_id': 'create', 'brief': 'Separate offline fixture session',
            'project_root': str(self.fixture.project), 'project_kind': 'python-cli',
            'selected_files': ['main.py'], 'settings': {'preset': 'basic-approvals',
                'call_limits': {'codex': 12, 'agy': 12}}})
        other.confirm_planning(request(confirmed_digest=other.show()['result']['planning_digest']))
        async def lead(_):
            return copy.deepcopy(PLAN)
        asyncio.run(other.generate(request(intent='Offline fixture'), lead=lead))
        other.approve(request(confirmed_digest=other.show()['result']['plan_digest']))
        execution = ExecutionService(other.store.root)
        preview = execution.preview(request(manifest={}))
        run = execution.prepare(request(manifest={},
            confirmed_digest=preview['result']['preparation_digest']))['result']['run_id']
        action = execution.request_action(request(run_id=run, task_id='T1', action={
            'kind': 'read', 'role': 'agy', 'scope': {'project_root': str(self.fixture.project), 'paths': ['main.py']},
            'requirement_ids': ['R1'], 'required_categories': [], 'known_effects': ['Fixture only']}))
        self.start(self.journal())
        before = copy.deepcopy(other._current()['usage'])
        executor = FixtureExecutor()
        with self.assertRaises(PlanningError) as caught:
            asyncio.run(execution.dispatch(request(action_id=action['result']['action_id']), executor=executor))
        self.assertEqual(caught.exception.code, 'repository_uncertain')
        self.assertEqual(executor.calls, 0)
        self.assertEqual(other._current()['usage'], before)

    def test_legacy_header_upgrade_preserves_existing_receipt_history(self):
        header_path = self.common / 'duet-workspaces/repository.json'
        previous = json.loads(header_path.read_text())
        old_tokens = previous.pop('receipt_tokens')
        previous['version'] = 1
        header_path.write_text(json.dumps(previous), encoding='utf-8')
        self.start(self.journal())
        updated = json.loads(header_path.read_text())
        self.assertEqual(updated['version'], 2)
        self.assertTrue(set(old_tokens) < set(updated['receipt_tokens']))
        self.code('repository_uncertain', self.peek)
        self.assertEqual(self.fixture.source.read_bytes(), b"print('hello')\n")
        self.assertEqual(self.fixture.planning._current()['usage'], {'codex': 1, 'agy': 0})

    def test_missing_cleanup_cannot_finish_or_clear_receipt(self):
        journal = self.journal()
        self.start(journal)
        journal.before('a' * 64, 'b' * 64)
        self.code('evidence_conflict', journal.after,
                  {'exit': 0, 'seconds': 0, 'stdout_sha256': 'c'*64, 'stderr_sha256': 'd'*64})
        self.code('build_uncertain', journal.finish, {'exit': 0})
        self.code('repository_uncertain', self.peek)

    def test_index_registration_precedes_receipt_write_and_failure_blocks_repository(self):
        import duet.workspaces.service as shared
        original = shared.save_control
        def fail_receipt(path, *args, **kwargs):
            if Path(path).parent.name == 'mutations':
                raise OSError('Fixture receipt write failure')
            return original(path, *args, **kwargs)
        with patch('duet.workspaces.service.save_control', side_effect=fail_receipt):
            with self.assertRaises(OSError):
                self.start(self.journal())
        self.code('repository_uncertain', self.peek)

    def test_raw_build_receipt_cannot_precede_matching_session_intent(self):
        sid = self.fixture.planning._current()['session_id']
        with RepositoryCoordinator(self.common, 'sha1', sid, 'forged') as repo:
            self.code('evidence_conflict', repo.begin, session_id=sid,
                session_root=str(self.fixture.planning.store.root), operation_id='forged',
                workspace_id=self.wid, request_digest='a'*64, intent_digest='b'*64,
                kind='inference', expected_resources={})
        self.assertIsNotNone(self.peek())

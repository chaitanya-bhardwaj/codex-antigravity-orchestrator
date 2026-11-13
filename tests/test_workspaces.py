"""Offline workspace safety tests; every repository is disposable."""
import asyncio
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import uuid
from unittest.mock import patch

from duet.execution.service import ExecutionService
from duet.planning.models import PlanningError, content, digest
from duet.planning.service import PlanningService
from duet.planning.store import validate


PLAN = json.loads((Path(__file__).parent / 'fixtures/execution/plan.json').read_text())


class WorkspaceFoundationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        # Windows CI can supply an 8.3 temp alias; production ownership is canonical.
        self.root = Path(self.temp.name).resolve()
        self.project = self.root / 'source'
        self.project.mkdir()
        fixture_source = Path(__file__).parent / 'fixtures/workspaces/main.py'
        (self.project / 'main.py').write_bytes(fixture_source.read_bytes().replace(b'\r\n', b'\n'))
        # Establish the source before planning, never commit a user's unfinished work.
        self.fixture_git('init', '--quiet')
        self.fixture_git('config', 'user.name', 'Duet test')
        self.fixture_git('config', 'user.email', 'test@duet.invalid')
        (self.project / '.gitignore').write_text('ignored.txt\n', encoding='utf-8')
        self.fixture_git('add', 'main.py', '.gitignore')
        self.fixture_git('commit', '--quiet', '-m', 'Fixture base')
        (self.project / 'untracked.txt').write_bytes(b'untracked sentinel')
        (self.project / 'ignored.txt').write_bytes(b'ignored sentinel')
        self.original_index = (self.project / '.git/index').read_bytes()
        self.original_head = self.fixture_git('rev-parse', 'HEAD')
        self.original_files = {p.name: p.read_bytes() for p in self.project.iterdir() if p.is_file()}
        self.planning = PlanningService(self.root / 'session')
        self.counter = 0
        self.planning.create({'operation_id': 'initial', 'brief': 'Greeting option',
            'project_root': str(self.project.resolve()), 'project_kind': 'python-cli',
            'selected_files': ['main.py'], 'settings': {'preset': 'basic-approvals',
            'call_limits': {'codex': 6, 'agy': 8}}})
        self.planning.confirm_planning(self.request(
            confirmed_digest=self.planning.show()['result']['planning_digest']))
        async def lead(_):
            return copy.deepcopy(PLAN)
        asyncio.run(self.planning.generate(self.request(intent='plan'), lead=lead))
        self.planning.approve(self.request(confirmed_digest=self.planning.show()['result']['plan_digest']))
        self.execution = ExecutionService(self.root / 'session')
        self.prepare_run()
        self.original_usage = copy.deepcopy(self.planning._current()['usage'])

    def fixture_git(self, *args):
        env = {key: value for key, value in os.environ.items()
               if not key.startswith('GIT_')}
        env.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
                   GIT_TERMINAL_PROMPT='0')
        return subprocess.check_output(['git', '-c', 'core.autocrlf=false', '-c',
            'commit.gpgsign=false', '-c', 'core.hooksPath=' + os.devnull,
            '-C', str(self.project), *args], env=env, stderr=subprocess.PIPE).strip()

    def request(self, **extra):
        self.counter += 1
        return {'operation_id': 'op' + str(self.counter),
                'expected_state_version': self.planning._current()['state_version'], **extra}

    def prepare_run(self):
        preview = self.execution.preview(self.request(manifest={}))
        result = self.execution.prepare(self.request(manifest={},
            confirmed_digest=preview['result']['preparation_digest']))
        self.run_id = result['result']['run_id']

    def code(self, expected, fn, *args):
        with self.assertRaises(PlanningError) as caught:
            fn(*args)
        self.assertEqual(caught.exception.code, expected)

    def upgrade(self):
        with self.planning.store.transaction() as state:
            self.planning.store.upgrade_workspaces(state)
            self.planning.store.save(state)

    def test_schema3_preserves_approval_usage_and_subsequent_execution(self):
        before = self.planning._current()
        raw = self.planning.store.path.read_bytes()
        self.upgrade()
        state = self.planning._current()
        self.assertEqual(state['schema_version'], 3)
        self.assertEqual(state['workspace_state'], {'records': {}, 'candidates': {}, 'mutations': {}})
        self.assertEqual(digest(content(state)), digest(content(before)))
        self.assertEqual(state['usage'], before['usage'])
        self.assertEqual(state['plan_approval'], before['plan_approval'])
        self.assertEqual((self.planning.store.root / 'state.schema2.backup.json').read_bytes(), raw)
        self.prepare_run()
        after = self.planning._current()
        self.assertEqual(after['schema_version'], 3)
        self.assertEqual(len(after['execution']['runs']), 2)
        self.assertEqual(after['workspace_state'], state['workspace_state'])
        self.planning.configure(self.request(settings=after['settings']))
        self.assertEqual(self.planning._current()['workspace_state'], state['workspace_state'])

    def test_backup_failure_and_conflict_do_not_replace_snapshot(self):
        original = self.planning.store.path.read_bytes()
        with patch('duet.planning.store.atomic_bytes', side_effect=OSError('disk full')):
            with self.assertRaises(OSError):
                self.upgrade()
        self.assertEqual(self.planning.store.path.read_bytes(), original)
        (self.planning.store.root / 'state.schema2.backup.json').write_bytes(b'foreign')
        self.code('upgrade_conflict', self.upgrade)
        self.assertEqual(self.planning.store.path.read_bytes(), original)

    def test_schema3_rejects_unknown_or_detached_records(self):
        self.upgrade()
        state = self.planning._current()
        for alter in (lambda s: s['workspace_state'].update(extra={}),
                      lambda s: s['workspace_state']['records'].update({uuid.uuid4().hex: {}}),
                      lambda s: s['workspace_state']['mutations'].update({uuid.uuid4().hex: {}}),
                      lambda s: s.update(schema_version=4)):
            bad = copy.deepcopy(state)
            alter(bad)
            with self.assertRaises(PlanningError):
                validate(bad)

    def test_policy_and_git_ids_are_strict_and_separate(self):
        from duet.workspaces.models import policy, object_id
        base = {'work_root': str(self.root / 'work'), 'edit_paths': ['main.py'],
                'new_paths': [], 'delete_paths': []}
        self.assertEqual(policy(base)['candidate_commits'], 'ask')
        for path in ('../escape', '.env', 'a/.git/config', 'NUL.txt', 'a\\b',
                     'a//b', 'a/./b', 'x.', 'x:y', '/absolute', 'a\nfile'):
            self.code('path_unsupported', policy, dict(base, edit_paths=[path]))
        self.code('invalid_input', policy, dict(base, edit_paths=['A.py', 'a.py']))
        self.code('invalid_input', policy, dict(base, delete_paths=['other.py']))
        self.code('invalid_input', policy, dict(base, candidate_commits='yes'))
        self.assertEqual(object_id('a' * 40, 'sha1'), 'a' * 40)
        self.assertEqual(object_id('a' * 64, 'sha256'), 'a' * 64)
        self.code('invalid_input', object_id, 'a' * 64, 'sha1')
        self.code('invalid_input', object_id, 'a' * 40, 'unknown')

    def test_approval_checker_can_use_controlled_source_inspection(self):
        from duet.execution.models import approved
        state = self.planning._current()
        run = state['execution']['runs'][self.run_id]
        with patch('duet.execution.service.inspect_source', side_effect=AssertionError('old Git helper')):
            approved(state, run, state['source_context'])
        self.code('stale_context', approved, state, run, {})

    def test_cross_process_receipt_survives_native_owner_loss(self):
        from duet.workspaces.service import RepositoryCoordinator
        session_id = self.planning._current()['session_id']
        common = self.project / '.git'
        with RepositoryCoordinator(common, 'sha1', session_id, 'owner', initialize=True) as coordinator:
            self.code('repository_busy', self.probe_coordinator, common, session_id)
            token = coordinator.begin(session_id=session_id, session_root=str(self.planning.store.root),
                operation_id='owner', workspace_id=uuid.uuid4().hex, request_digest='a'*64,
                intent_digest='b'*64, kind='create', expected_resources={})
        # No native lock remains. A different process/session must still refuse.
        result = self.contender(common, uuid.uuid4().hex)
        self.assertEqual(result['code'], 'repository_uncertain')
        with RepositoryCoordinator(common, 'sha1', session_id, 'reopen', initialize=False) as coordinator:
            receipt = coordinator.receipt(token)
            self.assertEqual(receipt['process_state'], 'not_started')
            self.code('repository_uncertain', coordinator.require_clear)
            self.assertEqual(receipt['session_root'], str(self.planning.store.root))
        self.assertEqual((common / 'index').read_bytes(), self.original_index)
        self.assertEqual(self.fixture_git('rev-parse', 'HEAD'), self.original_head)

    def probe_coordinator(self, common, session_id):
        from duet.workspaces.service import RepositoryCoordinator
        with RepositoryCoordinator(common, 'sha1', session_id, 'probe', initialize=False):
            pass

    def contender(self, common, session_id):
        result = subprocess.run([sys.executable, '-B', str(Path(__file__).parent /
            'fixtures/workspaces/coordinator.py'), str(common), session_id], capture_output=True,
            timeout=20, check=False)
        self.assertEqual(result.returncode, 3, result.stderr.decode())
        return json.loads(result.stdout)

    def test_unknown_coordinator_namespace_is_not_adopted(self):
        from duet.workspaces.service import RepositoryCoordinator
        common = self.project / '.git'
        control = common / 'duet-workspaces'
        control.mkdir()
        sentinel = control / 'foreign.txt'
        sentinel.write_bytes(b'keep')
        self.code('ownership_mismatch', self.initialize_coordinator)
        self.assertEqual(sentinel.read_bytes(), b'keep')
        self.assertFalse((control / 'repository.json').exists())

    def initialize_coordinator(self):
        from duet.workspaces.service import RepositoryCoordinator
        with RepositoryCoordinator(self.project / '.git', 'sha1',
                self.planning._current()['session_id'], 'init', initialize=True):
            pass

    def test_root_header_requires_creator_proof_and_directory_identity(self):
        from duet.workspaces.service import RootOwnership, RepositoryCoordinator
        work_root = self.root / 'work-root'
        work_root.mkdir()
        sid = self.planning._current()['session_id']
        with RepositoryCoordinator(self.project / '.git', 'sha1', sid, 'root', initialize=True) as repo:
            token = repo.begin(session_id=sid, session_root=str(self.planning.store.root),
                operation_id='root', workspace_id=uuid.uuid4().hex, request_digest='a'*64,
                intent_digest='b'*64, kind='create', expected_resources={})
            root = RootOwnership(work_root)
            identity = root.preview()
            root_id = uuid.uuid4().hex
            header = root.initialize(identity, root_id, repo.header, sid, 'root', token)
            self.code('ownership_mismatch', root.preview)
            # A pending creator receipt cannot authorize reuse, even by another session.
            receipt = repo.receipt(token)
            receipt.update(status='failed', result_digest=digest({'root': header}),
                           expected_resources={'root_header': header})
            repo.save_receipt(receipt)
            self.assertEqual(root.preview()['header']['root_id'], root_id)
            copied = self.root / 'copied-root'
            copied.mkdir()
            (copied / '.duet-root.json').write_bytes((work_root / '.duet-root.json').read_bytes())
            self.code('ownership_mismatch', RootOwnership(copied).preview)
            (work_root / 'unknown.txt').write_bytes(b'keep')
            self.code('ownership_mismatch', root.preview)
            self.assertEqual((work_root / 'unknown.txt').read_bytes(), b'keep')

    def test_controlled_inspection_ignores_inherited_git_and_uses_no_old_helper(self):
        from duet.workspaces.git import GitRepository
        marker = self.root / 'trap-ran'
        trap = self.root / 'trap.py'
        trap.write_text('from pathlib import Path\nPath(' + repr(str(marker)) + ').write_text("ran")\n')
        self.fixture_git('config', 'core.fsmonitor', sys.executable + ' ' + str(trap))
        self.fixture_git('config', 'diff.external', sys.executable + ' ' + str(trap))
        self.fixture_git('config', 'core.hooksPath', str(self.root / 'hooks'))
        with patch.dict(os.environ, {'GIT_DIR': str(self.root / 'wrong'),
                'GIT_INDEX_FILE': str(self.root / 'wrong-index'), 'GIT_TRACE': '1'}):
            with patch('duet.planning.service.git', side_effect=AssertionError('uncontrolled Git')):
                with GitRepository(self.project) as git:
                    observed = git.source_context(['main.py'])
                    self.assertEqual(observed, self.planning._current()['source_context'])
                    self.assertEqual(git.base, self.original_head.decode())
                    self.assertEqual(git.tree["main.py"]['mode'], '100644')
                    first_configuration = git.configuration_digest
                with GitRepository(self.project) as git:
                    self.assertEqual(git.configuration_digest, first_configuration)
        self.assertFalse(marker.exists())
        self.assertFalse((self.root / 'wrong-index').exists())
        self.assertEqual((self.project / '.git/index').read_bytes(), self.original_index)

    def test_controlled_preflight_rejects_filters_before_any_content_command(self):
        from duet.workspaces.git import GitRepository
        self.fixture_git('config', 'filter.evil.clean', 'this-command-must-not-run')
        self.code('unsupported_repository', self.inspect_git)
        self.assertEqual(self.fixture_git('rev-parse', 'HEAD'), self.original_head)

    def inspect_git(self):
        from duet.workspaces.git import GitRepository
        with GitRepository(self.project) as git:
            return git.source_context(['main.py'])

    def test_controlled_preflight_blocks_dirty_detached_attributes_and_index_flags(self):
        source = self.project / 'main.py'
        source.write_bytes(b'dirty\n')
        self.code('workspace_dirty', self.inspect_git)
        source.write_bytes(b"print('hello')\n")
        self.fixture_git('update-index', '--assume-unchanged', 'main.py')
        self.code('unsupported_repository', self.inspect_git)
        self.fixture_git('update-index', '--no-assume-unchanged', 'main.py')
        attributes = self.project / '.gitattributes'
        attributes.write_text('*.py filter=evil\n')
        self.code('unsupported_repository', self.inspect_git)
        attributes.unlink()
        self.fixture_git('checkout', '--detach', '--quiet')
        self.code('unsupported_repository', self.inspect_git)

    def pending_mutation(self):
        from duet.planning.service import now
        self.upgrade()
        with self.planning.store.transaction() as state:
            oid, request_digest = 'workspace-intent', 'a' * 64
            token = digest({'session_id': state['session_id'], 'operation_id': oid,
                            'request_digest': request_digest})
            mutation = {'operation_id': oid, 'request_digest': request_digest, 'kind': 'create',
                'workspace_id': uuid.uuid4().hex, 'run_id': self.run_id, 'task_id': 'T1',
                'authority_digest': 'b'*64, 'policy_digest': 'c'*64,
                'permission_categories': ['read', 'edit'], 'resource_preconditions': {},
                'confirmed_digest': 'd'*64, 'status': 'pending', 'phase': 'intent', 'started_at': now(),
                'evidence_ids': [], 'result_digest': None, 'completed_at': None, 'reason': None,
                'repository_token': token, 'repository_id': uuid.uuid4().hex,
                'root_id': uuid.uuid4().hex, 'process_evidence': {}}
            state['operations'][oid] = {'request_digest': request_digest, 'response': None}
            state['workspace_state']['mutations'][oid] = mutation
            self.planning.store.save(state)
        return mutation

    def test_dispatch_rejects_pending_workspace_without_reserving_call(self):
        from duet.execution.fixtures import FixtureExecutor
        self.pending_mutation()
        action = {'kind': 'edit', 'role': 'agy', 'scope': {'project_root': str(self.project),
            'paths': ['main.py']}, 'requirement_ids': ['R1'], 'required_categories': [],
            'known_effects': ['Simulated scoped work']}
        action_id = self.execution.request_action(self.request(run_id=self.run_id,
            task_id='T1', action=action))['result']['action_id']
        before = self.planning._current()['usage']
        async def dispatch():
            await self.execution.dispatch(self.request(action_id=action_id), executor=FixtureExecutor())
        self.code('workspace_uncertain', asyncio.run, dispatch())
        self.assertEqual(self.planning._current()['usage'], before)

    def test_agent_exclusion_keeps_uncertain_and_returned_work_blocked(self):
        from duet.workspaces.models import agent_exclusion
        for status in ('reserved', 'running', 'returned', 'uncertain'):
            state = {'execution': {'attempts': {'a': {'run_id': 'run', 'task_id': 'task', 'status': status}}}}
            self.code('workspace_busy', agent_exclusion, state, 'run', 'task')
            agent_exclusion(state, 'independent-run', 'task')

    def test_terminal_receipt_does_not_allow_mutating_its_history(self):
        from duet.workspaces.service import RepositoryCoordinator
        sid = self.planning._current()['session_id']
        with RepositoryCoordinator(self.project / '.git', 'sha1', sid, 'receipt', initialize=True) as repo:
            token = repo.begin(session_id=sid, session_root=str(self.planning.store.root),
                operation_id='receipt', workspace_id=uuid.uuid4().hex, request_digest='a'*64,
                intent_digest='b'*64, kind='create', expected_resources={})
            receipt = repo.receipt(token)
            receipt.update(status='completed', result_digest='f'*64, process_state='unknown')
            self.code('repository_uncertain', repo.save_receipt, receipt)
            receipt.update(status='failed', process_state='not_started')
            repo.save_receipt(receipt)
            repo.require_clear()
            receipt['result_digest'] = 'e'*64
            self.code('evidence_conflict', repo.save_receipt, receipt)


if __name__ == '__main__':
    unittest.main()

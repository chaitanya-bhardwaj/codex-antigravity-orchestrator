"""Offline workspace safety tests; every repository is disposable."""
import asyncio
import copy
import json
import os
from pathlib import Path
import subprocess
import shutil
import sys
import tempfile
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
import threading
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

    def authority(self):
        run = self.planning._current()['execution']['runs'][self.run_id]
        return digest({'approval': run['approval_id'], 'plan': run['approved_digest'], 'manifest': run['manifest_digest']})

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
        global_config = self.root / 'global.gitconfig'
        global_config.write_text('[filter "trap"]\n clean = must-not-run\n[core]\n autocrlf = true\n', encoding='utf-8')
        with patch.dict(os.environ, {'GIT_DIR': str(self.root / 'wrong'),
                'GIT_INDEX_FILE': str(self.root / 'wrong-index'), 'GIT_TRACE': '1',
                'GIT_CONFIG_GLOBAL': str(global_config), 'GIT_CONFIG_SYSTEM': str(global_config),
                'GIT_ATTR_NOSYSTEM': '0'}):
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
        authority = self.authority()
        with self.planning.store.transaction() as state:
            oid, request_digest = 'workspace-intent', 'a' * 64
            token = digest({'session_id': state['session_id'], 'operation_id': oid,
                            'request_digest': request_digest})
            mutation = {'operation_id': oid, 'request_digest': request_digest, 'kind': 'create',
                'workspace_id': uuid.uuid4().hex, 'run_id': self.run_id, 'task_id': 'T1',
                'authority_digest': authority, 'policy_digest': 'c'*64,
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

    def test_journal_orders_two_stores_and_requires_native_proof(self):
        from duet.workspaces.service import RepositoryCoordinator, WorkspaceJournal
        sid = self.planning._current()['session_id']
        request = self.request(confirmed_digest='c'*64)
        with RepositoryCoordinator(self.project / '.git', 'sha1', sid, request['operation_id'], initialize=True) as repo:
            journal = WorkspaceJournal(self.execution.store, repo)
            mutation = journal.start(request, kind='create', workspace_id=uuid.uuid4().hex,
                run_id=self.run_id, task_id='T1', root_id=uuid.uuid4().hex,
                authority_digest=self.authority(), policy_digest='e'*64, preconditions={})
            state = self.planning._current()
            self.assertIsNone(state['operations'][request['operation_id']]['response'])
            receipt = repo.receipt(mutation['repository_token'])
            self.assertEqual(receipt['intent_digest'], digest(mutation))
            journal.before('create', 'f'*64, 'a'*64)
            self.assertEqual(repo.receipt(mutation['repository_token'])['process_state'], 'may_run')
            self.code('workspace_uncertain', journal.finish, {'created': True})
            self.code('evidence_conflict', journal.after, {'exit': 0, 'process_proof': {'stopped': False}})
            journal.uncertain('proof_missing')
            self.code('repository_uncertain', repo.require_clear)
        self.assertEqual(self.planning._current()['usage'], self.original_usage)

    def test_missing_repository_receipt_never_releases_orphan_session_intent(self):
        from duet.workspaces.service import RepositoryCoordinator, WorkspaceJournal
        sid = self.planning._current()['session_id']
        request = self.request(confirmed_digest='c'*64)
        with RepositoryCoordinator(self.project / '.git', 'sha1', sid, request['operation_id'], initialize=True) as repo:
            with patch.object(repo, 'begin', side_effect=OSError('receipt write failure')):
                with self.assertRaises(OSError):
                    WorkspaceJournal(self.execution.store, repo).start(request, kind='create',
                        workspace_id=uuid.uuid4().hex, run_id=self.run_id, task_id='T1',
                        root_id=uuid.uuid4().hex, authority_digest=self.authority(), policy_digest='e'*64,
                        preconditions={})
            self.assertFalse(repo.receipts())
        state = self.planning._current()
        self.assertEqual(state['workspace_state']['mutations'][request['operation_id']]['status'], 'pending')
        from duet.workspaces.models import task_exclusion
        self.code('workspace_uncertain', task_exclusion, state, self.run_id, 'T1')

    def test_journal_terminal_session_before_receipt_split_keeps_repository_blocked(self):
        from duet.workspaces.service import RepositoryCoordinator, WorkspaceJournal
        sid = self.planning._current()['session_id']
        request = self.request(confirmed_digest='c'*64)
        with RepositoryCoordinator(self.project / '.git', 'sha1', sid, request['operation_id'], initialize=True) as repo:
            journal = WorkspaceJournal(self.execution.store, repo)
            mutation = journal.start(request, kind='create', workspace_id=uuid.uuid4().hex,
                run_id=self.run_id, task_id='T1', root_id=uuid.uuid4().hex,
                authority_digest=self.authority(), policy_digest='e'*64, preconditions={})
            # No subprocess was launched, so a verified metadata-only failure is possible.
            with patch.object(repo, 'save_receipt', side_effect=OSError('terminal marker lost')):
                with self.assertRaises(OSError):
                    journal.finish({'created': False}, status='failed')
            self.assertEqual(self.planning._current()['workspace_state']['mutations'][request['operation_id']]['status'], 'failed')
            self.code('repository_uncertain', repo.require_clear)
        self.assertEqual(self.contender(self.project / '.git', uuid.uuid4().hex)['code'], 'repository_uncertain')

    def test_journaled_git_worktree_materialization_preserves_originals(self):
        from duet.workspaces.git import GitRepository, GitWorkspaceWriter
        from duet.workspaces.service import RepositoryCoordinator, RootOwnership, WorkspaceJournal
        sid = self.planning._current()['session_id']
        wid, root_id = uuid.uuid4().hex, uuid.uuid4().hex
        work_root = self.root / 'work-root'
        work_root.mkdir()
        request = self.request(confirmed_digest='c'*64)
        marker = self.root / 'unexpected-hook'
        hooks = self.project / '.git/hooks'
        hooks.mkdir(exist_ok=True)
        for name in ('post-checkout', 'reference-transaction'):
            hook = hooks / name
            hook.write_text('#!/bin/sh\nprintf ran > "' + marker.as_posix() + '"\n', encoding='utf-8', newline='\n')
            hook.chmod(0o755)
        with GitRepository(self.project) as git:
            with RepositoryCoordinator(git.common, git.object_format, sid, request['operation_id'], initialize=True) as repo:
                journal = WorkspaceJournal(self.execution.store, repo)
                journal.start(request, kind='create', workspace_id=wid, run_id=self.run_id,
                    task_id='T1', root_id=root_id, authority_digest=self.authority(), policy_digest='e'*64,
                    preconditions={})
                root = RootOwnership(work_root)
                header = root.initialize(root.preview(), root_id, repo.header, sid, request['operation_id'], journal.token)
                journal.claim_root(header)
                with GitWorkspaceWriter(git, journal, work_root, sid, wid) as writer:
                    writer.create()
                    writer.materialize()
                    proof = writer.ownership()
                    self.assertEqual(proof['branch'], 'refs/heads/duet/' + sid + '/' + wid)
                    self.assertEqual(proof['HEAD'], self.original_head.decode())
                    self.assertEqual((writer.path / 'main.py').read_bytes(), self.original_files['main.py'])
                    self.assertFalse((writer.path / 'untracked.txt').exists())
                    self.assertFalse((writer.path / 'ignored.txt').exists())
                    # No Git operation may hold session.lock across its process.
                    with self.execution.store.transaction() as saved:
                        self.assertEqual(saved['usage'], self.original_usage)
                saved = self.planning._current()['workspace_state']['mutations'][request['operation_id']]
                evidence_id = saved['process_evidence']['cleanup_receipt_digest']
                evidence_path = journal.artifacts / (evidence_id + '.json')
                original_evidence = evidence_path.read_bytes()
                altered = json.loads(original_evidence)
                altered['process_proof']['stopped'] = False
                evidence_path.write_text(json.dumps(altered), encoding='utf-8')
                self.code('evidence_conflict', journal.finish, {'workspace_path': str(work_root / ('w-' + wid))})
                self.code('repository_uncertain', repo.require_clear)
                evidence_path.write_bytes(original_evidence)
                response = journal.finish({'workspace_path': str(work_root / ('w-' + wid))})
                self.assertFalse(response['real_builder_available'])
                repo.require_clear()
                self.assertEqual(repo.receipt(journal.token)['process_state'], 'stopped')
        self.assertEqual((self.project / '.git/index').read_bytes(), self.original_index)
        self.assertEqual(self.fixture_git('rev-parse', 'HEAD'), self.original_head)
        self.assertFalse(marker.exists(), 'A repository hook executed during controlled creation')
        for name, raw in self.original_files.items():
            self.assertEqual((self.project / name).read_bytes(), raw)

    def test_workspace_authority_uses_profile_from_first_query(self):
        from duet.workspaces.git import GitRepository
        from duet.workspaces.service import WorkspaceService
        with patch('duet.planning.service.git', side_effect=AssertionError('old Git helper')):
            with GitRepository(self.project) as git:
                state = self.planning._current()
                run, task = WorkspaceService(self.execution.store.root).authorized(state, self.run_id, 'T1', git)
                self.assertEqual(task['id'], 'T1')
                self.code('dependency_waiting', WorkspaceService(self.execution.store.root).authorized,
                    state, self.run_id, 'T3', git)

    def test_orphaned_child_and_missing_session_block_other_sessions(self):
        sid = self.planning._current()['session_id']
        result = subprocess.run([sys.executable, '-B', str(Path(__file__).parent /
            'fixtures/workspaces/coordinator.py'), str(self.project / '.git'), sid, '--orphan'],
            capture_output=True, timeout=20, check=False)
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        orphan = json.loads(result.stdout)
        self.assertGreater(orphan['child_pid'], 0)
        # A third process sees the durable receipt even though the owner's OS lock is gone.
        self.assertEqual(self.contender(self.project / '.git', uuid.uuid4().hex)['code'], 'repository_uncertain')
        from duet.workspaces.service import RepositoryCoordinator
        with RepositoryCoordinator(self.project / '.git', 'sha1', sid, 'inspect', initialize=False) as repo:
            receipt = repo.receipt(orphan['token'])
            self.assertFalse(Path(receipt['session_root']).exists())
            self.assertEqual(receipt['process_state'], 'may_run')
            self.code('repository_uncertain', repo.require_clear)

    def test_policy_base_conflicts_and_snapshot_quotas_preserve_state(self):
        from duet.workspaces.models import policy_base
        from duet.planning.store import MAX_STATE
        value = {'work_root': str(self.root / 'work'), 'edit_paths': ['main.py'],
                 'new_paths': ['new.py'], 'delete_paths': []}
        tree = {'main.py': {}, 'package/module.py': {}}
        self.assertEqual(policy_base(value, tree)['candidate_commits'], 'ask')
        for expected, change in (
                ('scope_unavailable', {'edit_paths': ['absent.py']}),
                ('invalid_input', {'new_paths': ['main.py']}),
                ('scope_unavailable', {'new_paths': ['main.py/child.py']}),
                ('scope_unavailable', {'new_paths': ['package']}),
                ('scope_unavailable', {'new_paths': ['PACKAGE/module.py']})):
            with self.subTest(change=change):
                self.code(expected, policy_base, dict(value, **change), tree)
        self.upgrade()
        original = self.planning.store.path.read_bytes()
        with self.planning.store.transaction() as state:
            state['plan_approval'] = None
            state['source_context']['large'] = 'x' * MAX_STATE
            self.code('invalid_input', self.planning.store.save, state)
        self.assertEqual(self.planning.store.path.read_bytes(), original)
        for name, maximum in (('records', 32), ('candidates', 256), ('mutations', 256)):
            with self.planning.store.transaction() as state:
                state['workspace_state'][name] = {uuid.uuid4().hex: {} for _ in range(maximum + 1)}
                self.code('invalid_state', self.planning.store.save, state)
            self.assertEqual(self.planning.store.path.read_bytes(), original)

    def test_profile_handles_binary_and_rejects_special_repository_states(self):
        from duet.workspaces.git import GitRepository
        binary = bytes(range(256))
        (self.project / 'binary.dat').write_bytes(binary)
        self.fixture_git('add', 'binary.dat')
        self.fixture_git('commit', '--quiet', '-m', 'Binary fixture')
        with GitRepository(self.project) as git:
            self.assertEqual(git.blob(git.tree['binary.dat']['oid']), binary)
        for key, value in (('remote.origin.promisor', 'true'), ('extensions.worktreeConfig', 'true'),
                           ('core.sparseCheckout', 'true')):
            with self.subTest(key=key):
                self.fixture_git('config', key, value)
                self.code('unsupported_repository', self.inspect_git)
                self.fixture_git('config', '--unset', key)
        for relative in ('objects/info/alternates', 'info/grafts', 'MERGE_HEAD', 'CHERRY_PICK_HEAD',
                         'REVERT_HEAD', 'shallow'):
            with self.subTest(marker=relative):
                marker = self.project / '.git' / relative
                marker.parent.mkdir(exist_ok=True, parents=True)
                marker.write_bytes(b'')
                self.code('unsupported_repository', self.inspect_git)
                marker.unlink()
        attributes = self.project / '.git/info/attributes'
        attributes.write_bytes(b'*.py filter=trap\n')
        self.code('unsupported_repository', self.inspect_git)
        unborn = self.root / 'unborn-source'
        unborn.mkdir()
        self.fixture_git('-C', str(unborn), 'init', '--quiet')
        self.code('unsupported_repository', lambda: GitRepository(unborn).__enter__())
        nested = self.project / 'nested'
        nested.mkdir()
        self.code('unsupported_repository', lambda: GitRepository(nested).__enter__())

    def test_profile_rejects_malformed_nul_and_output_overflow(self):
        from duet.workspaces.git import nul_records, GitRepository
        from duet.process import ProcessFailure
        self.code('capability_unavailable', nul_records, b'unterminated')
        with patch('duet.workspaces.git.run_process', side_effect=ProcessFailure('fixture output cap')):
            self.code('capability_unavailable', lambda: GitRepository(self.project).__enter__())

    def test_saved_workspace_rejects_profile_and_ownership_graph_tampering(self):
        from duet.workspaces.models import policy
        mutation = self.pending_mutation()
        state = self.planning._current()
        wid = mutation['workspace_id']
        root = self.root / 'work'
        normalized = policy({'work_root': str(root), 'edit_paths': ['main.py'], 'new_paths': [], 'delete_paths': []})
        state['workspace_state']['mutations'][mutation['operation_id']]['policy_digest'] = digest(normalized)
        repository = {'project_root': str(self.project), 'common_git_dir': str(self.project / '.git'),
            'original_git_dir': str(self.project / '.git'), 'starting_ref': 'refs/heads/main',
            'base_commit': self.original_head.decode(), 'object_format': 'sha1',
            'git_executable_identity': 'a'*64, 'profile_version': 'workspace-git-v1',
            'configuration_digest': 'b'*64, 'repository_id': mutation['repository_id']}
        record = {'id': wid, 'session_id': state['session_id'], 'run_id': self.run_id, 'task_id': 'T1',
            'repository': repository, 'policy': normalized, 'policy_digest': digest(normalized),
            'authority_digest': self.authority(), 'base_commit': self.original_head.decode(),
            'current_parent': self.original_head.decode(), 'task_ref': 'refs/heads/duet/' + state['session_id'] + '/' + wid,
            'work_root': str(root), 'path': str(root / ('w-' + wid)),
            'worktree_git_dir': str(self.project / '.git/worktrees' / ('w-' + wid)),
            'registration_digest': 'c'*64, 'ownership_digest': 'd'*64,
            'created_operation_id': mutation['operation_id'], 'created_at': mutation['started_at'],
            'lifecycle': 'creating', 'candidate_ids': [], 'active_mutation_id': mutation['operation_id'],
            'last_known_index_digest': 'e'*64, 'blockers': [], 'root_id': mutation['root_id'],
            'root_header_digest': 'f'*64, 'root_directory_identity': {'device': 1, 'inode': 1}}
        state['workspace_state']['records'][wid] = record
        validate(state)  # Structural validity, deliberately no OS ownership claim.
        for alter in (lambda r: r['repository'].update(profile_version='unknown'),
                      lambda r: r['repository'].update(git_executable_identity='invalid'),
                      lambda r: r['repository'].update(configuration_digest=True),
                      lambda r: r.update(task_id='T2'), lambda r: r.update(root_id=uuid.uuid4().hex),
                      lambda r: r.update(lifecycle='ready')):
            bad = copy.deepcopy(state)
            alter(bad['workspace_state']['records'][wid])
            self.code('invalid_state', validate, bad)

    def create_input(self, task_id='T1', root=None):
        root = root or self.root / 'task-work'
        root.mkdir(exist_ok=True)
        return {'expected_state_version': self.planning._current()['state_version'],
            'run_id': self.run_id, 'task_id': task_id, 'workspace_id': uuid.uuid4().hex,
            'policy': {'work_root': str(root), 'edit_paths': ['main.py'], 'new_paths': [], 'delete_paths': []}}

    def test_public_create_preview_replay_and_two_task_separation(self):
        from duet.workspaces.service import WorkspaceService, RootOwnership
        service = WorkspaceService(self.planning.store.root)
        first = self.create_input()
        before = self.planning.store.path.read_bytes()
        with patch('duet.planning.service.git', side_effect=AssertionError('old Git helper')):
            preview = service.preview_create(first)
            self.assertEqual(list((self.root / 'task-work').iterdir()), [])
            self.assertEqual(self.planning.store.path.read_bytes(), before)
            self.assertFalse((self.project / '.git/duet-workspaces').exists())
            request = {**first, 'operation_id': 'workspace-one',
                'confirmed_digest': preview['result']['confirmation_digest']}
            one = service.create(request)
            self.assertEqual(service.create(request), one)
            self.code('operation_conflict', service.create, dict(request, task_id='T2'))
            second = self.create_input('T2')
            preview2 = service.preview_create(second)
            two = service.create({**second, 'operation_id': 'workspace-two',
                'confirmed_digest': preview2['result']['confirmation_digest']})
            shown = service.show()
        records = shown['result']['records']
        a, b = (records[x['result']['workspace_id']] for x in (one, two))
        self.assertEqual(len(records), 2)
        self.assertEqual(a['lifecycle'], 'ready')
        self.assertIsNone(a['active_mutation_id'])
        self.assertEqual(a['root_id'], b['root_id'])
        self.assertEqual(a['base_commit'], self.original_head.decode())
        self.assertEqual((Path(a['path']) / 'main.py').read_bytes(), self.original_files['main.py'])
        (Path(a['path']) / 'main.py').write_bytes(b'changed only here\n')
        self.assertEqual((Path(b['path']) / 'main.py').read_bytes(), self.original_files['main.py'])
        self.assertEqual(RootOwnership(self.root / 'task-work').preview()['header']['root_id'], a['root_id'])
        self.assertEqual((self.project / '.git/index').read_bytes(), self.original_index)
        self.assertEqual(self.fixture_git('rev-parse', 'HEAD'), self.original_head)
        for name, raw in self.original_files.items():
            self.assertEqual((self.project / name).read_bytes(), raw)
        self.assertEqual(self.planning._current()['usage'], self.original_usage)
        self.assertFalse(shown['project_execution_complete'])
        root = self.root / 'task-work'
        header_path = root / '.duet-root.json'
        original_header = header_path.read_bytes()
        altered = json.loads(original_header)
        altered['version'] = 99
        header_path.write_text(json.dumps(altered), encoding='utf-8')
        self.code('ownership_mismatch', service.preview_create, self.create_input('T2'))
        header_path.write_bytes(original_header)
        unknown = root / 'unrelated.txt'
        unknown.write_bytes(b'keep')
        self.code('ownership_mismatch', service.preview_create, self.create_input('T2'))
        self.assertEqual(unknown.read_bytes(), b'keep')
        unknown.unlink()
        orphan = json.loads((root / '.duet-ownership' / (a['id'] + '.json')).read_text())
        orphan_id = uuid.uuid4().hex
        orphan.update(workspace_id=orphan_id, path=str(root / ('w-' + orphan_id)),
                      task_ref='refs/heads/duet/' + orphan['session_id'] + '/' + orphan_id)
        orphan_path = root / '.duet-ownership' / (orphan_id + '.json')
        orphan_path.write_text(json.dumps(orphan), encoding='utf-8')
        self.code('ownership_mismatch', service.preview_create, self.create_input('T2'))
        orphan_path.unlink()
        retained = self.root / 'retained-task-work'
        self.assertTrue(root.resolve().is_relative_to(self.root))
        self.assertTrue(retained.resolve().is_relative_to(self.root))
        root.rename(retained)
        root.mkdir()
        (root / '.duet-root.json').write_bytes(original_header)
        self.code('ownership_mismatch', service.preview_create, self.create_input('T2'))
        self.assertEqual((retained / ('w-' + a['id']) / 'main.py').read_bytes(), b'changed only here\n')

    def test_public_creation_rejects_stale_confirmation_overlap_and_dependency(self):
        from duet.workspaces.service import WorkspaceService
        service = WorkspaceService(self.planning.store.root)
        request = self.create_input('T3')
        self.code('dependency_waiting', service.preview_create, request)
        request = self.create_input()
        original = self.planning.store.path.read_bytes()
        preview = service.preview_create(request)
        changed = dict(request, policy=dict(request['policy'], work_root=str(self.project)))
        self.code('scope_unavailable', service.preview_create, changed)
        self.code('stale_approval', service.create, {**request, 'operation_id': 'bad-confirm', 'confirmed_digest': 'a'*64})
        (self.root / 'task-work/unrelated.txt').write_bytes(b'keep')
        self.code('ownership_mismatch', service.create, {**request, 'operation_id': 'changed-root',
            'confirmed_digest': preview['result']['confirmation_digest']})
        self.assertEqual((self.root / 'task-work/unrelated.txt').read_bytes(), b'keep')
        self.assertEqual(self.planning.store.path.read_bytes(), original)
        self.assertFalse((self.project / '.git/duet-workspaces').exists())

    def test_public_creation_retains_partial_work_without_blind_retry(self):
        from duet.workspaces.service import WorkspaceService
        service = WorkspaceService(self.planning.store.root)
        request = self.create_input()
        preview = service.preview_create(request)
        confirmed = {**request, 'operation_id': 'interrupted-create',
            'confirmed_digest': preview['result']['confirmation_digest']}
        with patch('duet.workspaces.git.GitWorkspaceWriter.materialize',
                side_effect=PlanningError('git_failed', 'fixture interruption')):
            self.code('workspace_uncertain', service.create, confirmed)
        self.code('workspace_uncertain', service.create, confirmed)
        shown = service.show()['result']
        record = shown['records'][request['workspace_id']]
        self.assertEqual(record['lifecycle'], 'uncertain')
        self.assertTrue(Path(record['path']).exists())
        self.assertEqual(self.fixture_git('rev-parse', 'HEAD'), self.original_head)
        self.assertEqual((self.project / '.git/index').read_bytes(), self.original_index)
        self.assertEqual(self.planning._current()['usage'], self.original_usage)
        self.code('repository_uncertain', service.preview_create, self.create_input('T2'))

    def test_profile_refuses_replaced_repository_directory(self):
        from duet.workspaces.git import GitRepository
        with GitRepository(self.project) as git:
            original = self.project / '.git'
            backup = self.project / 'retained-git-metadata'
            self.assertTrue(original.resolve().is_relative_to(self.root))
            self.assertTrue(backup.resolve().is_relative_to(self.root))
            original.rename(backup)
            shutil.copytree(backup, original)
            self.code('ownership_mismatch', git._preflight)
        self.assertEqual((self.project / 'main.py').read_bytes(), self.original_files['main.py'])

    def test_creation_denied_settings_and_dirty_source_have_no_git_effect(self):
        from duet.workspaces.service import WorkspaceService
        service = WorkspaceService(self.planning.store.root)
        request = self.create_input()
        (self.project / 'main.py').write_bytes(b'unfinished user edit\n')
        self.code('workspace_dirty', service.preview_create, request)
        self.assertFalse((self.project / '.git/duet-workspaces').exists())
        (self.project / 'main.py').write_bytes(self.original_files['main.py'])
        settings = copy.deepcopy(self.planning._current()['settings'])
        settings['permissions']['edit'] = 'deny'
        self.planning.configure(self.request(settings=settings))
        self.code('plan_approval_required', service.preview_create, self.create_input())
        self.planning.approve(self.request(confirmed_digest=self.planning.show()['result']['plan_digest']))
        self.prepare_run()
        self.code('permission_denied', service.preview_create, self.create_input())
        self.assertFalse((self.project / '.git/duet-workspaces').exists())
        self.assertEqual((self.project / '.git/index').read_bytes(), self.original_index)

    def test_creation_rejects_occupied_ref_and_stale_session(self):
        from duet.workspaces.service import WorkspaceService
        service = WorkspaceService(self.planning.store.root)
        request = self.create_input()
        stale = dict(request, expected_state_version=request['expected_state_version'] - 1)
        self.code('stale_state', service.preview_create, stale)
        branch = 'duet/' + self.planning._current()['session_id'] + '/' + request['workspace_id']
        self.fixture_git('branch', branch)
        self.code('resource_conflict', service.preview_create, request)
        self.assertEqual(list((self.root / 'task-work').iterdir()), [])
        self.assertEqual(self.fixture_git('rev-parse', branch), self.original_head)
        self.assertFalse((self.project / '.git/duet-workspaces').exists())

    def test_creation_blocks_selected_untracked_input(self):
        from duet.workspaces.service import WorkspaceService
        self.planning = PlanningService(self.root / 'untracked-session')
        self.planning.create({'operation_id': 'initial', 'brief': 'Greeting option',
            'project_root': str(self.project), 'project_kind': 'python-cli',
            'selected_files': ['main.py', 'untracked.txt'],
            'settings': {'preset': 'basic-approvals', 'call_limits': {'codex': 6, 'agy': 8}}})
        self.planning.confirm_planning(self.request(confirmed_digest=self.planning.show()['result']['planning_digest']))
        async def lead(_):
            return copy.deepcopy(PLAN)
        asyncio.run(self.planning.generate(self.request(intent='plan'), lead=lead))
        self.planning.approve(self.request(confirmed_digest=self.planning.show()['result']['plan_digest']))
        self.execution = ExecutionService(self.planning.store.root)
        self.prepare_run()
        self.code('stale_context', WorkspaceService(self.planning.store.root).preview_create, self.create_input())
        self.assertFalse((self.project / '.git/duet-workspaces').exists())
        self.assertEqual((self.project / 'untracked.txt').read_bytes(), self.original_files['untracked.txt'])

    def test_creation_blocks_redirected_worktree_common_directory(self):
        from duet.workspaces.git import GitWorkspaceWriter
        from duet.workspaces.service import WorkspaceService
        service = WorkspaceService(self.planning.store.root)
        proposed = self.create_input()
        preview = service.preview_create(proposed)
        confirmed = {**proposed, 'operation_id': 'redirected',
            'confirmed_digest': preview['result']['confirmation_digest']}
        original = GitWorkspaceWriter.materialize
        def redirect(writer):
            proof = writer.ownership()
            (Path(proof['git_dir']) / 'commondir').write_text(str(self.root / 'foreign-repository'), encoding='utf-8')
            return original(writer)
        with patch.object(GitWorkspaceWriter, 'materialize', redirect):
            self.code('workspace_uncertain', service.create, confirmed)
        record = service.show()['result']['records'][proposed['workspace_id']]
        self.assertEqual(record['lifecycle'], 'uncertain')
        self.assertFalse((Path(record['path']) / 'main.py').exists())
        self.assertEqual((self.project / '.git/index').read_bytes(), self.original_index)
        self.assertEqual(self.fixture_git('rev-parse', 'HEAD'), self.original_head)

    def test_creation_preserves_unexpected_task_index(self):
        from duet.workspaces.git import GitWorkspaceWriter
        from duet.workspaces.service import WorkspaceService
        service = WorkspaceService(self.planning.store.root)
        proposed = self.create_input()
        preview = service.preview_create(proposed)
        confirmed = {**proposed, 'operation_id': 'external-index',
            'confirmed_digest': preview['result']['confirmation_digest']}
        original = GitWorkspaceWriter.materialize
        observed = []
        def interfere(writer):
            index = Path(writer.ownership()['git_dir']) / 'index'
            index.write_bytes(b'external staged metadata')
            observed.append(index)
            return original(writer)
        with patch.object(GitWorkspaceWriter, 'materialize', interfere):
            self.code('workspace_uncertain', service.create, confirmed)
        self.assertEqual(observed[0].read_bytes(), b'external staged metadata')
        self.assertEqual((self.project / '.git/index').read_bytes(), self.original_index)

    def test_create_replays_completion_that_wins_repository_lock_race(self):
        from duet.workspaces.service import WorkspaceService, RepositoryCoordinator
        service = WorkspaceService(self.planning.store.root)
        proposed = self.create_input()
        preview = service.preview_create(proposed)
        confirmed = {**proposed, 'operation_id': 'raced-completion',
            'confirmed_digest': preview['result']['confirmation_digest']}
        original = RepositoryCoordinator.__enter__
        interposed, completed = [False], []
        def enter(repository):
            if not interposed[0]:
                interposed[0] = True
                completed.append(WorkspaceService(self.planning.store.root).create(confirmed))
            return original(repository)
        with patch.object(RepositoryCoordinator, '__enter__', enter):
            result = service.create(confirmed)
        self.assertEqual(result, completed[0])
        self.assertEqual(len(service.show()['result']['records']), 1)

    def test_failed_initial_snapshot_save_preserves_source_and_root(self):
        from duet.workspaces.service import WorkspaceService
        service = WorkspaceService(self.planning.store.root)
        proposed = self.create_input()
        preview = service.preview_create(proposed)
        confirmed = {**proposed, 'operation_id': 'save-failed',
            'confirmed_digest': preview['result']['confirmation_digest']}
        original = self.planning.store.path.read_bytes()
        with patch.object(service.store, 'save', side_effect=OSError('fixture save failure')):
            with self.assertRaises(OSError):
                service.create(confirmed)
        self.assertEqual(self.planning.store.path.read_bytes(), original)
        self.assertEqual(list((self.root / 'task-work').iterdir()), [])
        self.assertFalse(service.show()['result']['records'])
        self.assertEqual(self.fixture_git('for-each-ref', '--format=%(refname)', 'refs/heads/duet'), b'')
        self.assertEqual((self.project / '.git/index').read_bytes(), self.original_index)

    def test_two_repositories_cannot_initialize_one_root_differently(self):
        from duet.workspaces.service import RepositoryCoordinator, RootOwnership
        second = self.root / 'second-source'
        second.mkdir()
        self.fixture_git('-C', str(second), 'init', '--quiet')
        root = self.root / 'raced-root'
        root.mkdir()
        barrier = threading.Barrier(2)
        def initialize(common):
            sid = uuid.uuid4().hex
            with RepositoryCoordinator(common, 'sha1', sid, 'race', initialize=True) as repo:
                token = repo.begin(session_id=sid, session_root=str(self.root / ('session-' + sid)),
                    operation_id='race', workspace_id=uuid.uuid4().hex,
                    request_digest='a'*64, intent_digest='b'*64, kind='create', expected_resources={})
                owner = RootOwnership(root)
                observed = owner.preview()
                barrier.wait(timeout=10)
                try:
                    header = owner.initialize(observed, uuid.uuid4().hex, repo.header, sid, 'race', token)
                except PlanningError as exc:
                    return exc.code
                receipt = repo.receipt(token)
                receipt.update(status='failed', result_digest=digest(header), expected_resources={'root_header': header})
                repo.save_receipt(receipt)
                return 'claimed'
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(initialize, path) for path in (self.project / '.git', second / '.git')]
            results = [future.result(timeout=20) for future in futures]
        self.assertEqual(sorted(results), ['claimed', 'ownership_mismatch'])
        self.assertEqual(len(list(root.iterdir())), 1)
        self.assertIsNotNone(RootOwnership(root).preview()['header'])
        self.assertEqual(self.fixture_git('rev-parse', 'HEAD'), self.original_head)


if __name__ == '__main__':
    unittest.main()

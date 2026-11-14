"""Exact unreviewed Git candidates in disposable owned workspaces."""
import copy
import asyncio
import json
import os
import shutil
from pathlib import Path
import unittest
from unittest.mock import patch

import test_workspaces as setup
from duet.planning.models import PlanningError
from duet.workspaces.service import WorkspaceService


class WorkspaceCaptureTests(unittest.TestCase):
    setUp = setup.WorkspaceFoundationTests.setUp
    fixture_git = setup.WorkspaceFoundationTests.fixture_git
    request = setup.WorkspaceFoundationTests.request
    prepare_run = setup.WorkspaceFoundationTests.prepare_run
    create_input = setup.WorkspaceFoundationTests.create_input
    code = setup.WorkspaceFoundationTests.code

    def workspace(self, *, new_paths=(), delete_paths=()):
        self.service = WorkspaceService(self.planning.store.root)
        proposed = self.create_input()
        proposed['policy'].update(new_paths=list(new_paths), delete_paths=list(delete_paths))
        preview = self.service.preview_create(proposed)
        created = self.service.create({**proposed, 'operation_id': 'capture-workspace',
            'confirmed_digest': preview['result']['confirmation_digest']})
        self.wid = proposed['workspace_id']
        self.work = Path(created['result']['path'])

    def capture_request(self):
        preview = self.service.preview_capture({'workspace_id': self.wid,
            'expected_state_version': self.planning._current()['state_version']})
        return self.request(workspace_id=self.wid, confirmed_digest=preview['result']['confirmation_digest']), preview

    def test_exact_candidates_parent_chain_nochange_and_replay(self):
        self.workspace(new_paths=['new.dat'])
        (self.work / 'main.py').write_bytes(b"print('candidate')\n")
        binary = bytes(range(256)) * 3
        (self.work / 'new.dat').write_bytes(binary)
        request, preview = self.capture_request()
        self.assertEqual(set(preview['result']['changed_paths']), {'main.py', 'new.dat'})
        first = self.service.capture(request)
        self.assertEqual(self.service.capture(request), first)
        cid = first['result']['candidate_id']
        saved = copy.deepcopy(self.planning._current()['workspace_state']['candidates'][cid])
        self.assertEqual(saved['parent_commit'], self.original_head.decode())
        self.assertEqual(saved['review_status'], 'unreviewed')
        self.assertTrue(preview['result']['summary']['observed']['changes']['new.dat']['binary'])
        self.assertEqual(self.fixture_git('show', '-s', '--format=%an <%ae>%n%cn <%ce>', saved['commit_id']),
            b'Duet <checkpoint@duet.invalid>\nDuet <checkpoint@duet.invalid>')
        self.assertEqual(self.fixture_git('show', saved['commit_id'] + ':main.py'), b"print('candidate')")
        self.assertEqual(self.fixture_git('show', saved['commit_id'] + ':new.dat'), binary)
        (self.work / 'main.py').write_bytes(b"print('second')\n")
        second_request, _ = self.capture_request()
        second = self.service.capture(second_request)
        state = self.planning._current()
        second_candidate = state['workspace_state']['candidates'][second['result']['candidate_id']]
        self.assertEqual(second_candidate['parent_commit'], saved['commit_id'])
        self.assertEqual(state['workspace_state']['candidates'][cid], saved)
        nochange_request, _ = self.capture_request()
        nochange = self.service.capture(nochange_request)
        self.assertTrue(nochange['result']['no_change'])
        self.assertEqual(len(self.planning._current()['workspace_state']['candidates']), 2)
        inspected = self.service.inspect({'workspace_id': self.wid})['result']
        self.assertTrue(inspected['inspection_complete'])
        self.assertEqual(inspected['changed_paths'], [])
        self.assertEqual(set(inspected['changes_from_base']), {'main.py', 'new.dat'})
        self.assertEqual((self.project / '.git/index').read_bytes(), self.original_index)
        self.assertEqual(self.fixture_git('rev-parse', 'HEAD'), self.original_head)
        self.assertEqual(self.planning._current()['usage'], self.original_usage)
        self.assertEqual(self.planning._current()['execution']['runs'][self.run_id]['tasks']['T1']['phase'], 'pending')

    def test_unapproved_staged_and_changed_confirmation_refused(self):
        self.workspace()
        (self.work / 'unexpected.txt').write_bytes(b'keep')
        self.code('scope_unavailable', self.capture_request)
        (self.work / 'unexpected.txt').unlink()
        (self.work / 'main.py').write_bytes(b"print('staged')\n")
        self.fixture_git('-C', str(self.work), 'add', 'main.py')
        self.code('workspace_staged', self.capture_request)
        self.fixture_git('-C', str(self.work), 'read-tree', self.original_head.decode())
        request, _ = self.capture_request()
        (self.work / 'main.py').write_bytes(b"print('changed after preview')\n")
        self.code('stale_approval', self.service.capture, request)
        self.assertFalse(self.planning._current()['workspace_state']['candidates'])
        self.assertEqual((self.project / '.git/index').read_bytes(), self.original_index)
        metadata = self.project / '.git'
        retained = self.root / 'retained-original-git'
        metadata.rename(retained)
        shutil.copytree(retained, metadata)
        self.service = WorkspaceService(self.planning.store.root)
        self.code('ownership_mismatch', self.capture_request)

    def test_delete_is_scoped_and_inspection_survives_stale_source(self):
        self.workspace(delete_paths=['main.py'])
        (self.work / 'main.py').unlink()
        (self.project / 'main.py').write_bytes(b'user source edit\n')
        inspected = self.service.inspect({'workspace_id': self.wid})['result']
        self.assertTrue(inspected['inspection_complete'])
        self.assertFalse(inspected['authority_current'])
        self.assertEqual(inspected['changed_paths'], ['main.py'])
        (self.project / 'main.py').write_bytes(self.original_files['main.py'])
        request, preview = self.capture_request()
        self.assertIn('delete', preview['result']['required_categories'])
        result = self.service.capture(request)
        candidate = self.planning._current()['workspace_state']['candidates'][result['result']['candidate_id']]
        self.assertEqual(self.fixture_git('ls-tree', '-r', '--name-only', candidate['commit_id']), b'.gitignore')
        self.assertEqual((self.project / 'main.py').read_bytes(), self.original_files['main.py'])

    def test_post_publication_failure_blocks_reexecution_and_preserves_files(self):
        self.workspace()
        (self.work / 'main.py').write_bytes(b"print('retained')\n")
        request, _ = self.capture_request()
        with patch('duet.workspaces.git.GitWorkspaceWriter.sync_index',
                side_effect=PlanningError('git_failed', 'fixture index sync interruption')):
            self.code('workspace_uncertain', self.service.capture, request)
        with patch('duet.workspaces.git.run_process', side_effect=AssertionError('must not replay Git')):
            self.code('workspace_uncertain', self.service.capture, request)
        state = self.planning._current()
        mutation = state['workspace_state']['mutations'][request['operation_id']]
        self.assertIsNotNone(mutation['expected_commit'])
        self.assertEqual(state['workspace_state']['records'][self.wid]['lifecycle'], 'uncertain')
        self.assertEqual((self.work / 'main.py').read_bytes(), b"print('retained')\n")
        self.assertEqual((self.project / '.git/index').read_bytes(), self.original_index)
        self.assertEqual(state['usage'], self.original_usage)

    def test_ignored_private_oversized_and_denied_changes_are_preserved(self):
        self.workspace(new_paths=['ignored.txt'])
        ignored = self.work / 'ignored.txt'
        ignored.write_bytes(b'keep ignored content')
        self.code('scope_unavailable', self.capture_request)
        self.assertEqual(ignored.read_bytes(), b'keep ignored content')
        ignored.unlink()
        private = self.work / '.env.local'
        private.write_bytes(b'private fixture')
        self.code('path_unsupported', self.capture_request)
        private.unlink()
        attributes = self.work / '.gitattributes'
        attributes.write_bytes(b'*.py filter=must-not-run\n')
        self.code('unsupported_repository', self.capture_request)
        attributes.unlink()
        source = self.work / 'main.py'
        source.write_bytes(b'x' * (8 * 1024 * 1024 + 1))
        inspected = self.service.inspect({'workspace_id': self.wid})['result']
        self.assertFalse(inspected['inspection_complete'])
        self.assertIsNone(inspected['changed_paths'])
        self.assertEqual(inspected['blockers'][0]['code'], 'quota_exceeded')
        source.write_bytes(b'changed\n')
        settings = copy.deepcopy(self.planning._current()['settings'])
        settings['permissions']['commit'] = 'deny'
        self.planning.configure(self.request(settings=settings))
        self.planning.approve(self.request(confirmed_digest=self.planning.show()['result']['plan_digest']))
        self.code('permission_denied', self.capture_request)
        self.assertEqual(source.read_bytes(), b'changed\n')

    def test_fixture_dispatch_cannot_accept_real_workspace(self):
        from duet.execution.fixtures import FixtureExecutor
        self.workspace()
        action = {'kind': 'edit', 'role': 'agy', 'scope': {'project_root': str(self.project),
            'paths': ['main.py']}, 'requirement_ids': ['R1'], 'required_categories': [],
            'known_effects': ['Simulated scoped work']}
        aid = self.execution.request_action(self.request(run_id=self.run_id,
            task_id='T1', action=action))['result']['action_id']
        self.code('capability_unavailable', asyncio.run,
            self.execution.dispatch(self.request(action_id=aid), executor=FixtureExecutor()))
        self.assertEqual(self.planning._current()['usage'], self.original_usage)

    def test_external_staging_during_publication_is_not_overwritten(self):
        from duet.workspaces.git import GitWorkspaceWriter
        self.workspace()
        source = self.work / 'main.py'
        source.write_bytes(b'candidate\n')
        request, _ = self.capture_request()
        sync = GitWorkspaceWriter.sync_index
        external_index = []
        def stage_then_sync(writer, record, expected):
            source.write_bytes(b'external staged bytes\n')
            self.fixture_git('-C', str(self.work), 'add', 'main.py')
            index = Path(record['worktree_git_dir']) / 'index'
            external_index.append(index.read_bytes())
            return sync(writer, record, expected)
        with patch.object(GitWorkspaceWriter, 'sync_index', stage_then_sync):
            self.code('workspace_uncertain', self.service.capture, request)
        record = self.planning._current()['workspace_state']['records'][self.wid]
        self.assertEqual((Path(record['worktree_git_dir']) / 'index').read_bytes(), external_index[0])
        self.assertEqual(source.read_bytes(), b'external staged bytes\n')
        self.assertEqual((self.project / '.git/index').read_bytes(), self.original_index)

    def test_changed_slot_ref_and_executable_mode_refused_before_effects(self):
        self.workspace()
        slot = self.work.parent / '.duet-ownership' / (self.wid + '.json')
        original_slot = slot.read_bytes()
        altered = json.loads(original_slot)
        altered['nonce'] = 'a' * 32
        slot.write_text(json.dumps(altered), encoding='utf-8')
        self.code('ownership_mismatch', self.capture_request)
        slot.write_bytes(original_slot)
        ref = self.planning._current()['workspace_state']['records'][self.wid]['task_ref']
        self.fixture_git('symbolic-ref', ref, 'refs/heads/master')
        self.code('ownership_mismatch', self.capture_request)
        self.fixture_git('update-ref', '--no-deref', ref, self.original_head.decode())
        if os.name != 'nt':
            source = self.work / 'main.py'
            source.chmod(0o755)
            self.code('path_unsupported', self.capture_request)
            source.chmod(0o644)
        self.assertFalse(self.planning._current()['workspace_state']['candidates'])
        self.assertEqual((self.project / '.git/index').read_bytes(), self.original_index)

"""Reopen interrupted actual-file work without repeating Git mutations."""
import copy
from pathlib import Path
import unittest
from unittest.mock import patch

import test_workspace_capture as fixture
from duet.planning.models import PlanningError
from duet.workspaces.service import WorkspaceService, WorkspaceJournal, RepositoryCoordinator


class WorkspaceRecoveryTests(unittest.TestCase):
    setUp = fixture.WorkspaceCaptureTests.setUp
    fixture_git = fixture.WorkspaceCaptureTests.fixture_git
    request = fixture.WorkspaceCaptureTests.request
    prepare_run = fixture.WorkspaceCaptureTests.prepare_run
    create_input = fixture.WorkspaceCaptureTests.create_input
    code = fixture.WorkspaceCaptureTests.code
    workspace = fixture.WorkspaceCaptureTests.workspace
    capture_request = fixture.WorkspaceCaptureTests.capture_request

    def recover(self, operation):
        self.service = WorkspaceService(self.planning.store.root)
        request = self.request(mutation_operation_id=operation)
        with patch('duet.workspaces.git.GitWorkspaceWriter._effect',
                side_effect=AssertionError('Recovery must never mutate Git')):
            result = self.service.reconcile(request)
            self.assertEqual(self.service.reconcile(request), result)
            self.code('operation_conflict', self.service.reconcile,
                {**request, 'expected_state_version': request['expected_state_version'] + 1})
        before = self.planning.store.path.read_bytes()
        history = self.service.show()['result']['reconciliations']
        self.assertEqual(history[-1]['operation_id'], request['operation_id'])
        self.assertEqual(history[-1]['classification'], result['result']['classification'])
        self.assertEqual(self.planning.store.path.read_bytes(), before)
        self.assertEqual((self.project / '.git/index').read_bytes(), self.original_index)
        self.assertEqual(self.planning._current()['usage'], self.original_usage)
        return result['result']

    def interrupted_capture(self, boundary):
        self.workspace()
        (self.work / 'main.py').write_bytes(b"print('recover exact bytes')\n")
        request, _ = self.capture_request()
        with patch(boundary, side_effect=PlanningError('fixture_stop', 'offline interruption')):
            self.code('workspace_uncertain', self.service.capture, request)
        return request

    def test_completed_creation_recovered_under_stale_source(self):
        self.service = WorkspaceService(self.planning.store.root)
        proposed = self.create_input()
        preview = self.service.preview_create(proposed)
        request = {**proposed, 'operation_id': 'interrupted-create',
            'confirmed_digest': preview['result']['confirmation_digest']}
        with patch.object(WorkspaceJournal, 'finish', side_effect=PlanningError('fixture_stop', 'stop')):
            self.code('workspace_uncertain', self.service.create, request)
        (self.project / 'main.py').write_bytes(b'new original user work\n')
        result = self.recover(request['operation_id'])
        self.assertTrue(result['reconciled'])
        self.assertEqual(result['classification'], 'create_completed')
        record = self.planning._current()['workspace_state']['records'][proposed['workspace_id']]
        self.assertEqual(record['lifecycle'], 'ready')
        self.assertEqual((self.project / 'main.py').read_bytes(), b'new original user work\n')
        self.assertEqual(self.service.create(request)['result']['workspace_id'], proposed['workspace_id'])
        self.assertFalse(self.service.inspect({'workspace_id': proposed['workspace_id']})['result']['authority_current'])

    def test_synced_candidate_attaches_once_and_old_create_does_not_roll_it_back(self):
        request = self.interrupted_capture('duet.workspaces.service.WorkspaceJournal.finish')
        result = self.recover(request['operation_id'])
        self.assertEqual(result['classification'], 'capture_completed')
        state = self.planning._current()
        record = state['workspace_state']['records'][self.wid]
        self.assertEqual(len(record['candidate_ids']), 1)
        candidate = state['workspace_state']['candidates'][record['candidate_ids'][0]]
        self.assertEqual(candidate['review_status'], 'unreviewed')
        self.assertEqual(self.fixture_git('show', candidate['commit_id'] + ':main.py'), b"print('recover exact bytes')")
        self.assertEqual(self.service.capture(request)['result']['candidate_id'], candidate['id'])
        saved = copy.deepcopy(candidate)
        self.assertTrue(self.recover('capture-workspace')['reconciled'])
        self.assertEqual(self.planning._current()['workspace_state']['candidates'][candidate['id']], saved)
        self.assertEqual(self.planning._current()['workspace_state']['records'][self.wid]['current_parent'], candidate['commit_id'])

    def test_unpublished_candidate_finalizes_known_failed_outcome_without_retry(self):
        request = self.interrupted_capture('duet.workspaces.git.GitWorkspaceWriter.publish')
        result = self.recover(request['operation_id'])
        self.assertEqual(result['classification'], 'capture_unpublished')
        state = self.planning._current()
        self.assertEqual(state['workspace_state']['mutations'][request['operation_id']]['status'], 'failed')
        self.assertFalse(state['workspace_state']['candidates'])
        self.assertEqual(state['workspace_state']['records'][self.wid]['lifecycle'], 'ready')
        self.assertEqual((self.work / 'main.py').read_bytes(), b"print('recover exact bytes')\n")

    def test_published_unsynced_candidate_and_missing_evidence_stay_blocked(self):
        request = self.interrupted_capture('duet.workspaces.git.GitWorkspaceWriter.sync_index')
        result = self.recover(request['operation_id'])
        self.assertFalse(result['reconciled'])
        self.assertEqual(result['classification'], 'index_sync_incomplete')
        state = self.planning._current()
        mutation = state['workspace_state']['mutations'][request['operation_id']]
        proof = self.planning.store.root / 'workspace-operations' / request['operation_id'] / (
            mutation['process_evidence']['cleanup_receipt_digest'] + '.json')
        retained = proof.read_bytes()
        proof.unlink()
        self.assertFalse(self.recover(request['operation_id'])['reconciled'])
        proof.write_bytes(retained)
        self.assertEqual(self.fixture_git('rev-parse', state['workspace_state']['records'][self.wid]['task_ref']).decode(),
                         mutation['expected_commit'])
        self.assertFalse(self.planning._current()['workspace_state']['candidates'])

    def test_terminal_session_pending_receipt_finishes_without_rewriting_session_outcome(self):
        self.service = WorkspaceService(self.planning.store.root)
        proposed = self.create_input()
        preview = self.service.preview_create(proposed)
        request = {**proposed, 'operation_id': 'split-create',
            'confirmed_digest': preview['result']['confirmation_digest']}
        save = RepositoryCoordinator.save_receipt
        def split(repository, value):
            if value['status'] == 'completed':
                raise OSError('offline receipt save interruption')
            return save(repository, value)
        with patch.object(RepositoryCoordinator, 'save_receipt', split):
            self.code('workspace_uncertain', self.service.create, request)
        original = copy.deepcopy(self.planning._current()['operations'][request['operation_id']]['response'])
        from duet.workspaces.git import GitRepository
        inspect = GitRepository.inspect_workspace
        def unrelated_update(git, record):
            observed = inspect(git, record)
            with self.planning.store.transaction() as state:
                state['state_version'] += 1
                self.planning.store.save(state)
            return observed
        with patch.object(GitRepository, 'inspect_workspace', unrelated_update):
            self.assertTrue(self.recover(request['operation_id'])['reconciled'])
        self.assertEqual(self.service.create(request), original)
        self.assertFalse(self.service.show()['result']['blockers'])

    def test_missing_repository_receipt_does_not_authorize_relaunch(self):
        self.service = WorkspaceService(self.planning.store.root)
        proposed = self.create_input()
        preview = self.service.preview_create(proposed)
        request = {**proposed, 'operation_id': 'orphan-intent',
            'confirmed_digest': preview['result']['confirmation_digest']}
        with patch.object(RepositoryCoordinator, 'begin', side_effect=OSError('offline disk failure')):
            self.code('workspace_uncertain', self.service.create, request)
        result = self.recover(request['operation_id'])
        self.assertFalse(result['reconciled'])
        self.assertEqual(result['classification'], 'missing_repository_receipt')
        self.assertFalse((Path(proposed['policy']['work_root']) / ('w-' + proposed['workspace_id'])).exists())

    def test_tree_written_before_expected_commit_is_retained_as_unpublished(self):
        request = self.interrupted_capture('duet.workspaces.service.WorkspaceJournal.checkpoint')
        mutation = self.planning._current()['workspace_state']['mutations'][request['operation_id']]
        self.assertNotIn('expected_commit', mutation)
        self.assertEqual(self.recover(request['operation_id'])['classification'], 'capture_unpublished')

    def test_nochange_terminal_save_gap_needs_no_process_proof(self):
        self.workspace()
        request, _ = self.capture_request()
        save = RepositoryCoordinator.save_receipt
        def split(repository, value):
            if value['status'] == 'no_change':
                raise OSError('offline metadata save gap')
            return save(repository, value)
        with patch.object(RepositoryCoordinator, 'save_receipt', split):
            self.code('workspace_uncertain', self.service.capture, request)
        self.assertTrue(self.recover(request['operation_id'])['reconciled'])
        self.assertTrue(self.service.capture(request)['result']['no_change'])
        self.assertFalse(self.planning._current()['workspace_state']['candidates'])

    def test_lost_process_receipt_blocks_other_sessions_even_if_origin_moves(self):
        request = self.interrupted_capture('duet.workspaces.service.WorkspaceJournal.after')
        with RepositoryCoordinator(self.project / '.git', 'sha1', 'other-owner', 'busy'):
            self.code('repository_busy', self.service.reconcile,
                self.request(mutation_operation_id=request['operation_id']))
        result = self.recover(request['operation_id'])
        self.assertFalse(result['reconciled'])
        self.assertEqual(result['classification'], 'process_outcome_unknown')
        blocker = next(b for b in self.service.show()['result']['blockers'] if b['code'] == 'repository_uncertain')
        self.assertEqual(blocker['operation_id'], request['operation_id'])
        self.assertEqual(blocker['process_state'], 'may_run')
        self.assertFalse(blocker['cleanup_recorded'])
        common = self.project / '.git'
        for session_id in ('second-session', 'third-session'):
            with RepositoryCoordinator(common, 'sha1', session_id, 'unrelated-operation') as repository:
                self.code('repository_uncertain', repository.require_clear)
        original = self.planning.store.root
        retained = self.root / 'retained-session'
        self.assertEqual(original.parent, self.root)
        original.rename(retained)
        with RepositoryCoordinator(common, 'sha1', 'fourth-session', 'unrelated-operation') as repository:
            self.code('repository_uncertain', repository.require_clear)
        self.assertTrue((retained / 'state.json').exists())

    def test_registered_but_unmaterialized_workspace_is_retained(self):
        self.service = WorkspaceService(self.planning.store.root)
        proposed = self.create_input()
        preview = self.service.preview_create(proposed)
        request = {**proposed, 'operation_id': 'partial-registration',
            'confirmed_digest': preview['result']['confirmation_digest']}
        with patch('duet.workspaces.git.GitWorkspaceWriter.materialize', side_effect=OSError('offline interruption')):
            self.code('workspace_uncertain', self.service.create, request)
        self.assertFalse(self.recover(request['operation_id'])['reconciled'])
        record = self.planning._current()['workspace_state']['records'][proposed['workspace_id']]
        self.assertEqual(record['lifecycle'], 'uncertain')
        self.assertEqual([p.name for p in Path(record['path']).iterdir()], ['.git'])

    def test_cleanup_saved_in_session_before_repository_can_be_reconciled(self):
        self.service = WorkspaceService(self.planning.store.root)
        proposed = self.create_input()
        preview = self.service.preview_create(proposed)
        request = {**proposed, 'operation_id': 'split-cleanup',
            'confirmed_digest': preview['result']['confirmation_digest']}
        save = RepositoryCoordinator.save_receipt
        def split(repository, value):
            if value['phase'] == 'materialize' and value['process_state'] == 'stopped':
                raise OSError('offline saved cleanup / pending receipt gap')
            return save(repository, value)
        with patch.object(RepositoryCoordinator, 'save_receipt', split):
            self.code('workspace_uncertain', self.service.create, request)
        self.assertTrue(self.recover(request['operation_id'])['reconciled'])
        self.assertFalse(self.service.show()['result']['blockers'])

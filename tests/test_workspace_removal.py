"""Conservative clean-copy removal, retained history and interruption proof."""
import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import test_workspace_capture as fixture
from duet.planning.models import PlanningError
from duet.workspaces.service import WorkspaceJournal


class WorkspaceRemovalTests(unittest.TestCase):
    setUp = fixture.WorkspaceCaptureTests.setUp
    fixture_git = fixture.WorkspaceCaptureTests.fixture_git
    request = fixture.WorkspaceCaptureTests.request
    prepare_run = fixture.WorkspaceCaptureTests.prepare_run
    create_input = fixture.WorkspaceCaptureTests.create_input
    code = fixture.WorkspaceCaptureTests.code
    workspace = fixture.WorkspaceCaptureTests.workspace
    capture_request = fixture.WorkspaceCaptureTests.capture_request

    def removal_request(self):
        proposed = {'workspace_id': self.wid, 'expected_state_version': self.planning._current()['state_version']}
        preview = self.service.preview_remove(proposed)
        return self.request(workspace_id=self.wid, confirmed_digest=preview['result']['confirmation_digest'])

    def test_clean_candidate_copy_removed_but_ref_history_and_original_survive(self):
        self.workspace()
        (self.work / 'main.py').write_bytes(b"print('retained candidate')\n")
        capture, _ = self.capture_request()
        candidate = self.service.capture(capture)['result']
        before = self.planning.store.path.read_bytes()
        removal = self.removal_request()
        self.assertEqual(self.planning.store.path.read_bytes(), before)
        result = self.service.remove(removal)
        self.assertEqual(self.service.remove(removal), result)
        self.assertFalse(self.work.exists())
        state = self.planning._current()
        record = state['workspace_state']['records'][self.wid]
        self.assertEqual(record['lifecycle'], 'removed')
        self.assertEqual(self.fixture_git('rev-parse', record['task_ref']).decode(), candidate['commit_id'])
        self.assertEqual(state['workspace_state']['candidates'][candidate['candidate_id']]['review_status'], 'unreviewed')
        slot = json.loads((self.work.parent / '.duet-ownership' / (self.wid + '.json')).read_text())
        self.assertTrue(slot['removed'])
        self.assertEqual((self.project / '.git/index').read_bytes(), self.original_index)
        self.assertEqual(self.planning._current()['usage'], self.original_usage)
        for name, raw in self.original_files.items():
            self.assertEqual((self.project / name).read_bytes(), raw)

    def test_dirty_staged_ignored_unknown_and_stale_confirmation_preserve_files(self):
        self.workspace()
        source = self.work / 'main.py'
        original = source.read_bytes()
        for name in ('unexpected.txt', 'ignored.txt'):
            path = self.work / name
            path.write_bytes(b'keep user data')
            self.code('workspace_dirty', self.removal_request)
            self.assertEqual(path.read_bytes(), b'keep user data')
            path.unlink()
        source.write_bytes(b'user edit\n')
        self.code('workspace_dirty', self.removal_request)
        self.fixture_git('-C', str(self.work), 'add', 'main.py')
        self.code('workspace_staged', self.removal_request)
        self.fixture_git('-C', str(self.work), 'read-tree', self.original_head.decode())
        source.write_bytes(original)
        removal = self.removal_request()
        source.write_bytes(b'changed after confirmation\n')
        self.code('workspace_dirty', self.service.remove, removal)
        self.assertTrue(self.work.exists())
        self.assertEqual(source.read_bytes(), b'changed after confirmation\n')

    def test_stale_plan_and_terminal_task_cleanup_uses_only_current_delete_authority(self):
        self.workspace()
        settings = copy.deepcopy(self.planning._current()['settings'])
        settings['permissions']['delete'] = 'deny'
        self.planning.configure(self.request(settings=settings))
        self.code('permission_denied', self.removal_request)
        settings['permissions']['delete'] = 'ask'
        self.planning.configure(self.request(settings=settings))
        with self.planning.store.transaction() as state:
            state['execution']['runs'][self.run_id]['tasks']['T1']['phase'] = 'cancelled'
            self.planning.store.save(state)
        (self.project / 'main.py').write_bytes(b'new staged user source\n')
        self.fixture_git('add', 'main.py')
        user_index = (self.project / '.git/index').read_bytes()
        result = self.service.remove(self.removal_request())
        self.assertEqual(result['result']['lifecycle'], 'removed')
        self.assertEqual((self.project / '.git/index').read_bytes(), user_index)
        self.assertEqual((self.project / 'main.py').read_bytes(), b'new staged user source\n')

    def test_partial_unlock_retained_and_completed_removal_reconciled_without_retry(self):
        self.workspace()
        from duet.workspaces.git import GitWorkspaceWriter
        effect = GitWorkspaceWriter._effect
        def interrupt(writer, phase, *args, **kwargs):
            if phase == 'remove-worktree':
                raise OSError('offline interruption after unlock')
            return effect(writer, phase, *args, **kwargs)
        removal = self.removal_request()
        with patch.object(GitWorkspaceWriter, '_effect', interrupt):
            self.code('workspace_uncertain', self.service.remove, removal)
        result = self.service.reconcile(self.request(mutation_operation_id=removal['operation_id']))
        self.assertFalse(result['result']['reconciled'])
        self.assertTrue(self.work.exists())
        self.assertEqual((self.work / 'main.py').read_bytes(), self.original_files['main.py'])

    def test_removed_before_final_attachment_recovers_retained_tombstone(self):
        self.workspace()
        removal = self.removal_request()
        with patch.object(WorkspaceJournal, 'finish', side_effect=OSError('offline final metadata interruption')):
            self.code('workspace_uncertain', self.service.remove, removal)
        self.assertFalse(self.work.exists())
        with patch('duet.workspaces.git.GitWorkspaceWriter._effect', side_effect=AssertionError('no Git retry')):
            result = self.service.reconcile(self.request(mutation_operation_id=removal['operation_id']))
        self.assertTrue(result['result']['reconciled'])
        self.assertEqual(result['result']['classification'], 'remove_completed')
        self.assertEqual(self.service.remove(removal)['result']['lifecycle'], 'removed')
        self.assertEqual((self.project / '.git/index').read_bytes(), self.original_index)

    def test_changed_ownership_and_uncertain_capture_never_allow_cleanup(self):
        self.workspace()
        slot_path = self.work.parent / '.duet-ownership' / (self.wid + '.json')
        raw = slot_path.read_bytes()
        slot = json.loads(raw)
        slot['nonce'] = 'b' * 32
        slot_path.write_text(json.dumps(slot))
        self.code('ownership_mismatch', self.removal_request)
        slot_path.write_bytes(raw)
        (self.work / 'main.py').write_bytes(b'keep unfinished work\n')
        request, _ = self.capture_request()
        with patch('duet.workspaces.git.GitWorkspaceWriter.publish', side_effect=OSError('offline interruption')):
            self.code('workspace_uncertain', self.service.capture, request)
        self.code('workspace_uncertain', self.removal_request)
        self.assertEqual((self.work / 'main.py').read_bytes(), b'keep unfinished work\n')

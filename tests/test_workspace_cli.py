"""Exercise workspace controls through the installed-style module interface."""
import json
from pathlib import Path
import subprocess
import sys
import unittest
import test_workspaces as fixture_setup


class WorkspaceCLITests(unittest.TestCase):
    # Reuse only setup helpers, never inherit/re-run the foundation test cases.
    setUp = fixture_setup.WorkspaceFoundationTests.setUp
    fixture_git = fixture_setup.WorkspaceFoundationTests.fixture_git
    request = fixture_setup.WorkspaceFoundationTests.request
    prepare_run = fixture_setup.WorkspaceFoundationTests.prepare_run
    create_input = fixture_setup.WorkspaceFoundationTests.create_input

    def invoke(self, command, request=None, *, extra=()):
        argv = [sys.executable, '-B', '-m', 'duet.workspaces', command,
                '--session', str(self.planning.store.root), *extra]
        if request is not None:
            path = self.root / 'cli-request.json'
            path.write_text(json.dumps(request), encoding='utf-8')
            argv += ['--input', str(path)]
        result = subprocess.run(argv, cwd=Path(__file__).resolve().parents[1],
            capture_output=True, timeout=150, check=False)
        return result.returncode, json.loads(result.stdout)

    def test_preview_create_show_and_exact_replay(self):
        request = self.create_input()
        request['policy']['work_root'] = Path(request['policy']['work_root']).as_posix()
        code, preview = self.invoke('preview-create', request)
        self.assertEqual(code, 0, preview)
        self.assertEqual(preview['schema_version'], 1)
        confirmed = {**request, 'operation_id': 'cli-create',
            'confirmed_digest': preview['result']['confirmation_digest']}
        code, created = self.invoke('create', confirmed)
        self.assertEqual(code, 0, created)
        self.assertFalse(created['real_builder_available'])
        self.assertFalse(created['project_execution_complete'])
        self.assertEqual(self.invoke('create', confirmed), (0, created))
        code, shown = self.invoke('show')
        self.assertEqual(code, 0, shown)
        record = shown['result']['records'][request['workspace_id']]
        self.assertEqual(record['lifecycle'], 'ready')
        self.assertEqual(self.planning._current()['schema_version'], 3)
        self.assertEqual((self.project / '.git/index').read_bytes(), self.original_index)
        self.assertEqual(self.planning._current()['usage'], self.original_usage)
        (Path(record['path']) / 'main.py').write_bytes(b"print('cli candidate')\n")
        code, inspected = self.invoke('inspect', {'workspace_id': request['workspace_id']})
        self.assertEqual(code, 0, inspected)
        self.assertTrue(inspected['result']['inspection_complete'])
        self.assertEqual(inspected['result']['changed_paths'], ['main.py'])
        proposed = {'workspace_id': request['workspace_id'],
            'expected_state_version': self.planning._current()['state_version']}
        code, preview = self.invoke('preview-capture', proposed)
        self.assertEqual(code, 0, preview)
        capture = {**proposed, 'operation_id': 'cli-capture',
            'confirmed_digest': preview['result']['confirmation_digest']}
        code, candidate = self.invoke('capture', capture)
        self.assertEqual(code, 0, candidate)
        self.assertEqual(candidate['result']['review_status'], 'unreviewed')
        self.assertEqual(self.invoke('capture', capture), (0, candidate))
        reconciliation = self.request(mutation_operation_id='cli-capture')
        code, recovered = self.invoke('reconcile', reconciliation)
        self.assertEqual(code, 0, recovered)
        self.assertEqual(recovered['result']['classification'], 'already_completed')
        self.assertEqual(self.invoke('reconcile', reconciliation), (0, recovered))
        proposed_remove = {'workspace_id': request['workspace_id'],
            'expected_state_version': self.planning._current()['state_version']}
        code, preview = self.invoke('preview-remove', proposed_remove)
        self.assertEqual(code, 0, preview)
        removal = {**proposed_remove, 'operation_id': 'cli-remove',
            'confirmed_digest': preview['result']['confirmation_digest']}
        code, removed = self.invoke('remove', removal)
        self.assertEqual(code, 0, removed)
        self.assertEqual(removed['result']['lifecycle'], 'removed')
        self.assertEqual(self.invoke('remove', removal), (0, removed))
        code, inspected = self.invoke('inspect', {'workspace_id': request['workspace_id']})
        self.assertEqual(code, 0, inspected)
        self.assertTrue(inspected['result']['inspection_complete'])
        self.assertFalse(inspected['result']['live_working_copy'])
        self.assertEqual((self.project / '.git/index').read_bytes(), self.original_index)
        self.assertEqual(self.planning._current()['usage'], self.original_usage)

    def test_unknown_settings_commands_and_bad_confirmation_are_typed(self):
        for command, request, extra in (
                ('push', None, ()), ('show', {}, ()), ('show', None, ('--git-executable', 'other')),
                ('preview-create', dict(self.create_input(), executable='other'), ())):
            with self.subTest(command=command, extra=extra):
                code, result = self.invoke(command, request, extra=extra)
                self.assertEqual(code, 2, result)
                self.assertEqual(result['error']['code'], 'invalid_input')
        request = {**self.create_input(), 'operation_id': 'bad', 'confirmed_digest': 'a'*64}
        code, result = self.invoke('create', request)
        self.assertEqual(code, 3, result)
        self.assertEqual(result['error']['code'], 'stale_approval')
        self.assertFalse((self.project / '.git/duet-workspaces').exists())


if __name__ == '__main__':
    unittest.main()

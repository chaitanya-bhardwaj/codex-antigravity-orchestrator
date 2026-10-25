import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from duet.actions import Actions, package_passed, source_hash
from duet.coordinator import Coordinator
from duet.guest import main as guest_main
from duet.profiles import ChecksProfile, failure_signature
from duet.state import State, StopRun
from test_duet import FakeAgents, FakeProfile, passing, response, tasks


class ReviewTests(unittest.IsolatedAsyncioTestCase):
    def test_changed_error_diagnostic_is_not_same_failure(self):
        first = {'records': [{'name': 'normal_compile', 'exit': 1, 'stdout_sha256': 'empty',
                              'stderr_sha256': 'syntax-error'}]}
        second = {'records': [{'name': 'normal_compile', 'exit': 1, 'stdout_sha256': 'empty',
                               'stderr_sha256': 'missing-library'}]}
        self.assertNotEqual(failure_signature(first), failure_signature(second))

    def test_malformed_task_checkpoint_is_preserved(self):
        valid = {'phase': 'done', 'history': [], 'instructions': '', 'rounds': 0,
                 'outcome': 'passed', 'summary': 'fixture'}
        for field, value in [('history', 'not a list'), ('phase', []), ('outcome', [])]:
            with self.subTest(field=field), tempfile.TemporaryDirectory() as tmp:
                state = State(tmp, {})
                state.data['tasks']['broken'] = {**valid, field: value}
                state.save()
                state.close()
                path = Path(tmp) / 'state.json'
                before = path.read_bytes()
                with self.assertRaises(StopRun):
                    restored = State(tmp, {})
                    restored.close()
                self.assertEqual(path.read_bytes(), before)

    def test_latest_failure_supersedes_previous_pass(self):
        failed = passing()
        failed['records'][-1]['exit'] = 1
        self.assertFalse(package_passed([passing(), failed]))
        profile = ChecksProfile()
        task = {'checks': [{'name': 'unit'}]}
        good = {'records': [{'name': 'unit', 'passed': True}]}
        bad = {'records': [{'name': 'unit', 'passed': False}]}
        self.assertFalse(profile.passed(task, [good, {'files': {}}, bad]))
        self.assertTrue(profile.passed(task, [bad, good, {'files': {}}]))
        self.assertFalse(profile.passed(task, [good, {'execution_failed': True}]))
        self.assertFalse(package_passed([passing(), {'execution_failed': True}]))

    async def test_reviewer_rerun_requests_fresh_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state = State(root / 'run', {'tools': 'same'})
            class ActionsFixture:
                def snapshot(self, task):
                    return root

                async def execute(self, task, action, attempt, repeat=False):
                    repeats.append(repeat)
                    return passing()

            repeats = []
            agents = FakeAgents([response('action', action_json='{"type":"package"}'), response('passed')])
            try:
                await Coordinator({'tasks': tasks('one'), 'limits': {'rounds_per_package': 8}},
                                  state, agents, ActionsFixture(), FakeProfile()).run()
                self.assertEqual(repeats, [False, True])
            finally:
                state.close()

    def test_snapshot_preserves_tracked_build_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project = root / 'project'
            (project / 'build').mkdir(parents=True)
            (project / 'build' / 'input.txt').write_text('tracked source')
            subprocess.run(['git', 'init', str(project)], check=True, capture_output=True)
            subprocess.run(['git', '-C', str(project), 'add', 'build/input.txt'], check=True, capture_output=True)
            state = State(root / 'run', {'sources': {'fixture': source_hash(project)}})
            try:
                actions = Actions({'profile': {'name': 'checks'}}, state)
                task = {'name': 'fixture', 'path': str(project)}
                snapshot = actions.snapshot(task)
                self.assertEqual((snapshot / 'build/input.txt').read_text(), 'tracked source')
                self.assertEqual(actions.snapshot(task), snapshot)
            finally:
                state.close()

    def test_probe_compilers_do_not_share_module_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            (work / 'mre.f90').write_text('end')
            spec = {'work': tmp, 'env': tmp, 'compiler': 'lfortran', 'type': 'probe',
                    'files': [{'path': 'mre.f90', 'content': 'end'}],
                    'memory_mb': 4096, 'seconds': 10, 'jobs': 1}
            directories = []

            def compiler(argv, **kwargs):
                if '--version' not in argv and '-o' in argv:
                    directory = Path(kwargs['cwd'])
                    self.assertFalse((directory / 'previous.mod').exists(), 'another compiler left a module here')
                    self.assertTrue((directory / 'mre.f90').is_file())
                    (directory / 'previous.mod').write_text('compiler-specific module')
                    directories.append(directory)
                return subprocess.CompletedProcess(argv, 0)

            with patch('sys.argv', ['guest.py', json.dumps(spec)]), patch('duet.guest.subprocess.run', side_effect=compiler), \
                    patch('builtins.print'):
                if sys.platform != 'win32':
                    with patch('resource.setrlimit'):
                        guest_main()
                else:
                    guest_main()
            self.assertEqual(len(set(directories)), 4)

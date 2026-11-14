"""Public fresh-destination offline journey, with actual Git and no agent services."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class WorkspaceDemoTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()

    def invoke(self, request, *extra):
        path = self.root / 'request.json'
        path.write_text(json.dumps(request), encoding='utf-8')
        result = subprocess.run([sys.executable, '-B', '-m', 'duet.workspaces', 'demo', '--input', str(path), *extra],
            cwd=Path(__file__).resolve().parents[1], capture_output=True, timeout=240, check=False)
        return result.returncode, json.loads(result.stdout)

    def test_actual_git_journey_retains_candidate_and_removes_only_clean_second_copy(self):
        destination = self.root / 'owned-demo'
        request = {'operation_id': 'public-offline-demo', 'destination': str(destination)}
        code, result = self.invoke(request)
        self.assertEqual(code, 0, result)
        report = result['result']
        self.assertTrue(report['actual_git'])
        self.assertTrue(report['simulated_lead'])
        self.assertEqual(report['agent_calls'], 0)
        self.assertEqual(report['initial_state_version'], 0)
        self.assertEqual(report['candidate']['review_status'], 'unreviewed')
        self.assertEqual(report['candidate']['task_id'], 'T1')
        self.assertEqual(report['candidate']['original_base'], report['candidate']['parent_commit'])
        self.assertTrue(report['retained_refs'])
        self.assertFalse(result['project_execution_complete'])
        self.assertTrue(all(report[key] for key in ('source_preserved', 'index_preserved',
            'starting_refs_preserved', 'candidate_exact', 'separate_workspaces', 'clean_copy_removed', 'usage_preserved')))
        self.assertEqual((destination / 'source/main.py').read_bytes(), b"print('hello')\n")
        self.assertTrue((destination / 'report.json').exists())
        saved = (destination / 'report.json').read_bytes()
        code, refusal = self.invoke(request)
        self.assertEqual(code, 4, refusal)
        self.assertEqual((destination / 'report.json').read_bytes(), saved)

    def test_unknown_settings_session_relative_and_existing_outputs_refused(self):
        fresh = self.root / 'not-created'
        request = {'operation_id': 'bad-demo', 'destination': str(fresh)}
        for proposed, extra in (({**request, 'settings': {}}, ()),
                ({**request, 'expected_state_version': 0}, ()),
                ({**request, 'destination': 'relative-demo'}, ()),
                (request, ('--session', str(self.root / 'other-session')))):
            code, error = self.invoke(proposed, *extra)
            self.assertEqual(code, 2, error)
            self.assertFalse(fresh.exists())
        fresh.mkdir()
        (fresh / 'keep.txt').write_bytes(b'keep partial previous output')
        code, error = self.invoke(request)
        self.assertEqual(code, 4, error)
        self.assertEqual((fresh / 'keep.txt').read_bytes(), b'keep partial previous output')

import json
from pathlib import Path
import subprocess
import sys
import unittest
import test_execution as support


class ExecutionCLITests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = support.ExecutionTests.asyncSetUp
    asyncTearDown = support.ExecutionTests.asyncTearDown
    request = support.ExecutionTests.request
    prepare = support.ExecutionTests.prepare
    action = support.ExecutionTests.action
    add_action = support.ExecutionTests.add_action
    def cli(self, command, request=None):
        args = [sys.executable, '-B', '-m', 'duet.execution', command, '--session', str(self.service.store.root)]
        if request is not None:
            path = self.root / 'request.json'
            path.write_text(json.dumps(request), encoding='utf-8')
            args += ['--input', str(path)]
        result = subprocess.run(args, capture_output=True, text=True, timeout=20)
        return result.returncode, json.loads(result.stdout)

    async def test_cli_prepare_show_and_stale_request(self):
        code, preview = self.cli('preview', self.request(manifest={}))
        self.assertEqual(code, 0)
        req = self.request(manifest={}, confirmed_digest=preview['result']['preparation_digest'])
        code, prepared = self.cli('prepare', req)
        self.assertEqual(code, 0)
        self.assertEqual(self.cli('prepare', req)[1], prepared)
        code, shown = self.cli('show')
        self.assertEqual(code, 0)
        self.assertFalse(shown['result']['dispatchable'])
        req['operation_id'] = 'different'
        self.assertEqual(self.cli('prepare', req)[0], 3)

    async def test_cli_permission_decision_and_no_public_dispatch(self):
        self.prepare()
        req = self.request(run_id=self.run_id, task_id='T1', action=self.action('install'))
        code, added = self.cli('request-action', req)
        self.assertEqual(code, 0)
        req = self.request(run_id=self.run_id, action_id=added['result']['action_id'],
                           action_digest=added['result']['action_digest'], decision='allow')
        self.assertEqual(self.cli('decide', req)[0], 0)
        shown = self.cli('show')[1]['result']
        self.assertEqual(shown['usage']['agy']['reserved_calls'], 0)
        self.assertFalse(shown['dispatchable'])
        rejected = subprocess.run([sys.executable, '-B', '-m', 'duet.execution', 'dispatch', '--session', str(self.service.store.root)],
                                  capture_output=True, text=True, timeout=20)
        self.assertEqual(rejected.returncode, 2)

    async def test_demo_fresh_bootstrap_and_no_overwrite_or_external_input(self):
        destination = self.root / 'demo'
        path = self.root / 'demo-request.json'
        request = {'operation_id': 'demo1', 'destination': str(destination)}
        def invoke(extra_args=()):
            path.write_text(json.dumps(request))
            return subprocess.run([sys.executable, '-B', '-m', 'duet.execution', 'demo', '--input', str(path), *extra_args],
                                  capture_output=True, text=True, timeout=30)
        request['expected_state_version'] = 0
        self.assertEqual(invoke().returncode, 2)
        self.assertFalse(destination.exists())
        del request['expected_state_version']
        self.assertEqual(invoke(('--session', str(self.service.store.root))).returncode, 2)
        first = invoke()
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        report = json.loads(first.stdout)
        self.assertTrue(report['simulated'])
        self.assertTrue(report['source_unchanged'])
        self.assertEqual(report['agent_processes'], 0)
        self.assertTrue(report['independent_task_ready'])
        self.assertEqual(report['all_approved_policy'], 'allowed')
        self.assertEqual(report['deny_override_policy'], 'denied')
        before = (destination / 'report.json').read_bytes()
        self.assertEqual(invoke().returncode, 4)
        self.assertEqual((destination / 'report.json').read_bytes(), before)
        self.assertEqual(self.source.read_bytes(), b"print('hello')\n")

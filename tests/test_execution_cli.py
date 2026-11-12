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

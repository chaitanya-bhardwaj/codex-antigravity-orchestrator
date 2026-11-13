"""Native offline process proof and binary-input regression cases."""
import asyncio
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from duet.platform import minimal_env
from duet.process import run_process, ProcessFailure


class WorkspaceProcessTests(unittest.TestCase):
    def test_binary_stdin_and_native_stopped_process_receipt(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            raw = bytes(range(256)) * 8193
            result = asyncio.run(run_process([sys.executable, '-I', '-c',
                'import sys; sys.stdout.buffer.write(sys.stdin.buffer.read())'], root,
                root / 'binary', 10, stdin=raw, env=minimal_env(),
                require_process_proof=True))
            self.assertEqual(result['exit'], 0)
            self.assertEqual((root / 'binary.stdout').read_bytes(), raw)
            proof = result['process_proof']
            self.assertTrue(proof['stopped'])
            self.assertEqual(proof['mechanism'], 'windows-job-empty' if os.name == 'nt' else 'posix-group-absent')
            self.assertEqual(len(proof['owner_nonce']), 32)

    def test_binary_input_bound_refuses_before_launch(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            with patch('asyncio.BaseEventLoop.subprocess_exec', side_effect=AssertionError('must not launch')):
                with self.assertRaises(ProcessFailure):
                    asyncio.run(run_process([sys.executable, '-I', '-c', 'raise SystemExit(0)'],
                        root, root / 'bound', 10, stdin=b'x' * (8 * 1024 * 1024 + 1),
                        env=minimal_env(), require_process_proof=True))

    @unittest.skipUnless(os.name == 'nt', 'Native Windows Job proof')
    def test_nonempty_job_cannot_return_stopped_proof(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            with patch('duet.platform.WindowsJob.is_empty', return_value=False):
                with self.assertRaisesRegex(ProcessFailure, 'stopped proof unavailable'):
                    asyncio.run(run_process([sys.executable, '-I', '-c', 'print("done")'],
                        root, root / 'unknown', 10, env=minimal_env(), require_process_proof=True))

    def test_timeout_does_not_return_successful_cleanup_receipt(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            with self.assertRaises(TimeoutError):
                asyncio.run(run_process([sys.executable, '-I', '-c', 'import time; time.sleep(30)'],
                    root, root / 'timeout', 0.2, env=minimal_env(), require_process_proof=True))


if __name__ == '__main__':
    unittest.main()

"""Native offline process proof and binary-input regression cases."""
import asyncio
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

from duet.platform import minimal_env, WindowsJob
from duet.process import run_process, ProcessFailure


class WorkspaceProcessTests(unittest.TestCase):
    @unittest.skipUnless(os.name == 'nt', 'Native Windows handle lifetime')
    def test_repeated_cancellation_keeps_handles_open_until_native_wait_finishes(self):
        entered, release = threading.Event(), threading.Event()
        waiting = threading.Event()
        original_wait, original_close = WindowsJob.wait_terminated, WindowsJob.close
        closed_during_wait = []

        def wait(job):
            waiting.set()
            try:
                value = original_wait(job)
                entered.set()
                if not release.wait(5):
                    raise TimeoutError('Fixture wait was not released')
                return value
            finally:
                waiting.clear()

        def close(job):
            if waiting.is_set():
                closed_during_wait.append(True)
            original_close(job)

        async def exercise(root):
            task = asyncio.create_task(run_process([sys.executable, '-I', '-c', 'print("done")'],
                root, root / 'cancel', 10, env=minimal_env(), require_process_proof=True))
            try:
                self.assertTrue(await asyncio.to_thread(entered.wait, 4))
                task.cancel()
                await asyncio.sleep(0)  # Deliver cancellation while native wait owns handles.
                task.cancel()
            finally:
                release.set()
            with self.assertRaises(asyncio.CancelledError):
                await task

        with tempfile.TemporaryDirectory() as temporary:
            with patch.object(WindowsJob, 'wait_terminated', wait), patch.object(WindowsJob, 'close', close):
                asyncio.run(exercise(Path(temporary).resolve()))
        self.assertEqual(closed_during_wait, [])

    @unittest.skipUnless(os.name == 'nt', 'Native Windows process handles')
    def test_default_runner_waits_for_owned_child_termination_before_return(self):
        # Closed stdout is not proof that a descendant released its current dir.
        # Repeated fresh cwd removal exercises the race seen on Python 3.11 CI.
        for attempt in range(4):
            with self.subTest(attempt=attempt), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary).resolve()
                code = ('import subprocess,sys; '
                        'child=subprocess.Popen([sys.executable,"-c","import time;time.sleep(30)"],'
                        'stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); '
                        'print(child.pid,flush=True)')
                result = asyncio.run(run_process([sys.executable, '-I', '-c', code],
                    root, root / 'tree', 10, env=minimal_env()))
                self.assertEqual(result['exit'], 0)
                # TemporaryDirectory.__exit__ immediately removes this cwd. A
                # still-terminating child must not keep it locked after success.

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

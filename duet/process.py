import asyncio
import base64
import contextlib
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import uuid

from .platform import WindowsJob, validate_windows_command


class ProcessFailure(RuntimeError):
    pass


class Capture(asyncio.SubprocessProtocol):
    def __init__(self, loop, logs, limit, terminate):
        self.closed = loop.create_future()
        self.logs, self.limit, self.terminate = logs, limit, terminate
        self.chunks = {1: bytearray(), 2: bytearray()}
        self.total, self.error, self.transport = 0, None, None

    def connection_made(self, transport):
        self.transport = transport

    def fail(self, error):
        if self.error is None:
            self.error = error
            self.terminate(self.transport)

    def pipe_data_received(self, fd, data):
        self.total += len(data)
        if self.error is not None:
            return
        if self.total > self.limit:
            self.fail(ProcessFailure("process output limit exceeded"))
            return
        try:
            self.logs[fd].write(data)
            self.logs[fd].flush()
            self.chunks[fd].extend(data)
        except OSError as exc:
            self.fail(exc)

    def process_exited(self):
        # Python 3.11/3.12 Process.wait() can depend on pipe EOF. This callback does not.
        self.terminate(self.transport)

    def connection_lost(self, exc):
        if exc is not None and self.error is None:
            self.error = exc
        if not self.closed.done():
            self.closed.set_result(None)


async def run_process(argv, directory, log, timeout, *, stdin=None, env=None,
                      output_limit=4_000_000, memory_mb=None, require_process_proof=False):
    """React to subprocess and pipe callbacks without task-status polling."""
    log = Path(log)
    log.parent.mkdir(parents=True, exist_ok=True)
    argv = list(map(str, argv))
    if not argv:
        raise ValueError("empty command")
    validate_windows_command(argv)
    if os.name == "nt" and len(subprocess.list2cmdline(argv).encode("utf-16-le")) > 60000:
        raise ProcessFailure("Windows command line exceeds its safe bound; reduce context or use a stdin-capable command")
    options = {"start_new_session": True} if os.name != "nt" else {
        "creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
    job = WindowsJob(memory_mb=memory_mb) if os.name == "nt" else None
    owner_nonce = uuid.uuid4().hex if require_process_proof else None
    if isinstance(stdin, bytes) and len(stdin) > 8 * 1024 * 1024:
        if job is not None:
            job.close()
        raise ProcessFailure('binary process input exceeds its bound')
    if job is not None:
        binary = isinstance(stdin, bytes)
        payload = ({'stdin_base64': base64.b64encode(stdin).decode('ascii')} if binary else {'stdin': stdin})
        stdin = json.dumps({"argv": argv, **payload}) + "\n"
        if len(stdin.encode()) > (12_000_000 if binary else 1_000_000):
            job.close()
            raise ProcessFailure("Windows launch payload exceeds its bound")
        # A Windows venv redirector can spawn Python before Job assignment. Gate
        # the actual interpreter so the requested command starts inside the Job.
        gate_python = getattr(sys, "_base_executable", None) or sys.executable
        argv = [gate_python, "-I", str(Path(__file__).with_name("windows_gate.py"))]

    termination_error = None
    cleanup_task = None

    def terminate(transport):
        nonlocal termination_error
        if job is not None:
            try:
                job.terminate()
            except OSError as exc:
                termination_error = exc
        elif transport is not None:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(transport.get_pid(), signal.SIGKILL)

    async def wait_cleanup():
        nonlocal cleanup_task
        if job is not None:
            if cleanup_task is None:
                cleanup_task = asyncio.create_task(asyncio.to_thread(job.wait_terminated))
            cancelled = None
            # A second cancel must not close native handles while the bounded
            # worker thread is still waiting on them (undefined Win32 behavior).
            while not cleanup_task.done():
                try:
                    await asyncio.shield(cleanup_task)
                except asyncio.CancelledError as exc:
                    cancelled = exc
            empty = cleanup_task.result()
            if cancelled is not None:
                raise cancelled
            if termination_error is not None:
                raise ProcessFailure('owned Job cleanup could not be verified') from termination_error
            if not empty:
                raise ProcessFailure('owned Job still has processes; stopped proof unavailable')

    started = time.monotonic()
    protocol = None
    try:
        with log.with_suffix(".stdout").open("wb") as out, log.with_suffix(".stderr").open("wb") as err:
            loop = asyncio.get_running_loop()
            protocol = Capture(loop, {1: out, 2: err}, output_limit, terminate)
            async with asyncio.timeout(timeout):
                transport, _ = await loop.subprocess_exec(
                    lambda: protocol, *argv, cwd=directory, env=env,
                    stdin=asyncio.subprocess.PIPE if stdin is not None else asyncio.subprocess.DEVNULL,
                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE, **options)
                if job is not None:
                    job.assign(transport.get_pid())
                if stdin is not None:
                    pipe = transport.get_pipe_transport(0)
                    pipe.write(stdin if isinstance(stdin, bytes) else stdin.encode("utf-8"))
                    pipe.close()
                await asyncio.shield(protocol.closed)
            await wait_cleanup()
            if protocol.error is not None:
                raise protocol.error
            result = {"exit": transport.get_returncode(), "seconds": round(time.monotonic() - started, 3)}
            if require_process_proof:
                if job is not None:
                    if not job.is_empty():
                        raise ProcessFailure('owned Job still has processes; stopped proof unavailable')
                    mechanism = 'windows-job-empty'
                else:
                    try:
                        os.killpg(transport.get_pid(), 0)
                    except ProcessLookupError:
                        pass
                    else:
                        raise ProcessFailure('owned process group remains; stopped proof unavailable')
                    mechanism = 'posix-group-absent'
                result['process_proof'] = {'stopped': True, 'mechanism': mechanism,
                    'owner_nonce': owner_nonce, 'native_identity': transport.get_pid()}
            for fd, name in ((1, "stdout"), (2, "stderr")):
                raw = bytes(protocol.chunks[fd])
                result[name] = raw.decode("utf-8", "replace")
                result[name + "_sha256"] = hashlib.sha256(raw).hexdigest()
            return result
    except BaseException as exc:
        if protocol is not None and protocol.error is None:
            protocol.error = exc
        if protocol is not None and protocol.transport is not None:
            terminate(protocol.transport)
            protocol.transport.close()
            with contextlib.suppress(TimeoutError):
                async with asyncio.timeout(5):
                    await asyncio.shield(protocol.closed)
            await wait_cleanup()
        raise
    finally:
        if protocol is not None and protocol.transport is not None:
            protocol.transport.close()
        if job is not None:
            job.close()

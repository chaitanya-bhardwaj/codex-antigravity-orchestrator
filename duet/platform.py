import os
from pathlib import Path
import signal
import sys
import time


class FileLock:
    def __init__(self, path):
        self.handle = Path(path).open("a+b")
        try:
            if os.name == "nt":
                import msvcrt
                self.handle.seek(0, 2)
                if not self.handle.tell():
                    self.handle.write(b"\0")
                    self.handle.flush()
                self.handle.seek(0)
                msvcrt.locking(self.handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.handle.close()
            raise

    def close(self):
        self.handle.close()


def install_signals(loop, task):
    saved = {}
    for sig in (signal.SIGINT, signal.SIGTERM):
        saved[sig] = signal.getsignal(sig)
        if os.name == "nt":
            signal.signal(sig, lambda signum, frame: loop.call_soon_threadsafe(task.cancel))
        else:
            loop.add_signal_handler(sig, task.cancel)

    def restore():
        for sig, previous in saved.items():
            if os.name != "nt":
                loop.remove_signal_handler(sig)
            signal.signal(sig, previous)
    return restore


def minimal_env(*, authenticated=False):
    keys = {"PATH", "LANG", "SYSTEMROOT", "SystemRoot", "WINDIR", "COMSPEC", "PATHEXT"}
    if authenticated:
        keys |= {"HOME", "USER", "USERNAME", "USERPROFILE", "APPDATA", "LOCALAPPDATA",
                 "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_RUNTIME_DIR", "CODEX_HOME",
                 "TEMP", "TMP"}
    return {key: value for key, value in os.environ.items() if key in keys}


def executable_name(name):
    return name + (".exe" if os.name == "nt" else "")


def validate_windows_command(argv):
    if os.name == "nt" and Path(argv[0]).suffix.lower() not in {".exe", ".com"}:
        raise ValueError("Windows requires a native executable, not a .cmd/.bat/.ps1 wrapper; configure its .exe path or a node.exe + entry-script command")


class WindowsJob:
    """Contain a gated worker and its descendants before allowing the real command to start."""
    def __init__(self, *, memory_mb=None, processes=128):
        if os.name != "nt":
            raise RuntimeError("Windows Job Objects require native Windows")
        import ctypes
        from ctypes import wintypes

        class Basic(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                        ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                        ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                        ("SchedulingClass", wintypes.DWORD)]

        class Io(ctypes.Structure):
            _fields_ = [(name, ctypes.c_uint64) for name in (
                "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

        class Extended(ctypes.Structure):
            _fields_ = [("BasicLimitInformation", Basic), ("IoInfo", Io),
                        ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                        ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

        self.ctypes = ctypes
        self.process_handles = []
        self.process_limit = processes
        self.termination_requested = False
        self.kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        self.kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        self.kernel.CreateJobObjectW.restype = wintypes.HANDLE
        self.kernel.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        self.kernel.SetInformationJobObject.restype = wintypes.BOOL
        self.kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        self.kernel.OpenProcess.restype = wintypes.HANDLE
        self.kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        self.kernel.AssignProcessToJobObject.restype = wintypes.BOOL
        self.kernel.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
        self.kernel.TerminateJobObject.restype = wintypes.BOOL
        self.kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        self.kernel.CloseHandle.restype = wintypes.BOOL
        self.kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        self.kernel.WaitForSingleObject.restype = wintypes.DWORD
        self.kernel.IsProcessInJob.argtypes = [wintypes.HANDLE, wintypes.HANDLE, ctypes.POINTER(wintypes.BOOL)]
        self.kernel.IsProcessInJob.restype = wintypes.BOOL
        self.kernel.QueryInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int,
            ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p]
        self.kernel.QueryInformationJobObject.restype = wintypes.BOOL
        self.handle = self.kernel.CreateJobObjectW(None, None)
        if not self.handle:
            raise ctypes.WinError(ctypes.get_last_error())
        limits = Extended()
        limits.BasicLimitInformation.LimitFlags = 0x2000 | 0x8  # kill on close, active process cap
        limits.BasicLimitInformation.ActiveProcessLimit = processes
        if memory_mb is not None:
            limits.BasicLimitInformation.LimitFlags |= 0x200
            limits.JobMemoryLimit = memory_mb * 1024 * 1024
        if not self.kernel.SetInformationJobObject(self.handle, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
            error = ctypes.WinError(ctypes.get_last_error())
            self.close()
            raise error

    def assign(self, pid):
        process = self.kernel.OpenProcess(0x100 | 0x1 | 0x100000, False, pid)
        if not process:
            raise self.ctypes.WinError(self.ctypes.get_last_error())
        try:
            if not self.kernel.AssignProcessToJobObject(self.handle, process):
                raise self.ctypes.WinError(self.ctypes.get_last_error())
        except BaseException:
            self.kernel.CloseHandle(process)
            raise
        self.process_handles.append(process)

    def _retain_members(self):
        """Retain native handles before killing; never trust a later reused PID."""
        from ctypes import wintypes
        ctypes = self.ctypes

        class Members(ctypes.Structure):
            _fields_ = [('assigned', wintypes.DWORD), ('count', wintypes.DWORD),
                        ('pids', ctypes.c_size_t * self.process_limit)]

        members = Members()
        if not self.kernel.QueryInformationJobObject(self.handle, 3, ctypes.byref(members),
                                                     ctypes.sizeof(members), None):
            raise ctypes.WinError(ctypes.get_last_error())
        if members.count > self.process_limit or members.assigned > members.count:
            raise OSError('Owned Job member snapshot exceeds its bound')
        for pid in members.pids[:members.count]:
            process = self.kernel.OpenProcess(0x100000 | 0x1000, False, pid)
            if not process:
                error = ctypes.get_last_error()
                if error == 87:  # Already exited and its PID no longer exists.
                    continue
                raise ctypes.WinError(error)
            try:
                owned = wintypes.BOOL()
                if not self.kernel.IsProcessInJob(process, self.handle, ctypes.byref(owned)):
                    raise ctypes.WinError(ctypes.get_last_error())
                if owned.value:
                    self.process_handles.append(process)
                    process = None
            finally:
                if process:
                    self.kernel.CloseHandle(process)

    def terminate(self):
        if self.handle and not self.termination_requested:
            self.termination_requested = True
            try:
                self._retain_members()
            finally:
                if not self.kernel.TerminateJobObject(self.handle, 125):
                    raise self.ctypes.WinError(self.ctypes.get_last_error())

    def wait_terminated(self, seconds=5):
        """Bounded kernel waits for retained processes, followed by Job accounting.

        TerminateJobObject/kill-on-close only request termination. Pipe EOF or a
        closed leader does not mean descendants have released their working dirs.
        """
        deadline = time.monotonic() + seconds
        for process in self.process_handles:
            remaining = max(0, int((deadline - time.monotonic()) * 1000))
            result = self.kernel.WaitForSingleObject(process, remaining)
            if result == 258:
                raise TimeoutError('Owned process termination deadline exceeded')
            if result != 0:
                raise self.ctypes.WinError(self.ctypes.get_last_error())
        return self.is_empty()

    def is_empty(self):
        """One kernel observation of this owned Job, not a PID/liveness inference."""
        from ctypes import wintypes

        class Accounting(self.ctypes.Structure):
            _fields_ = [(name, self.ctypes.c_int64) for name in (
                'TotalUserTime', 'TotalKernelTime', 'ThisPeriodTotalUserTime', 'ThisPeriodTotalKernelTime')]
            _fields_ += [(name, wintypes.DWORD) for name in (
                'TotalPageFaultCount', 'TotalProcesses', 'ActiveProcesses', 'TotalTerminatedProcesses')]

        self.kernel.QueryInformationJobObject.argtypes = [wintypes.HANDLE, self.ctypes.c_int,
            self.ctypes.c_void_p, wintypes.DWORD, self.ctypes.c_void_p]
        self.kernel.QueryInformationJobObject.restype = wintypes.BOOL
        value = Accounting()
        if not self.handle or not self.kernel.QueryInformationJobObject(
                self.handle, 1, self.ctypes.byref(value), self.ctypes.sizeof(value), None):
            raise self.ctypes.WinError(self.ctypes.get_last_error())
        return value.ActiveProcesses == 0

    def close(self):
        if self.handle:
            self.kernel.CloseHandle(self.handle)
            self.handle = None
        for process in self.process_handles:
            self.kernel.CloseHandle(process)
        self.process_handles.clear()

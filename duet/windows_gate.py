"""Wait for the parent to assign this process to a Job before starting any supplied command."""
import json
import subprocess
import sys


def main():
    raw = sys.stdin.buffer.readline(1_000_001)
    if not raw.endswith(b"\n") or len(raw) > 1_000_000:
        raise SystemExit(125)
    request = json.loads(raw)
    argv = request["argv"]
    if not argv[0].lower().endswith((".exe", ".com")):
        raise SystemExit(125)
    value = request["stdin"]
    data = value.encode("utf-8") if value is not None else None
    result = subprocess.run(argv, input=data, stdin=subprocess.DEVNULL if data is None else None,
                            shell=False, close_fds=True)
    raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()

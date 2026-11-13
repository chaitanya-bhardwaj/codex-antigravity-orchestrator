"""Wait for the parent to assign this process to a Job before starting any supplied command."""
import json
import base64
import subprocess
import sys


def main():
    raw = sys.stdin.buffer.readline(12_000_001)
    if not raw.endswith(b"\n") or len(raw) > 12_000_000:
        raise SystemExit(125)
    request = json.loads(raw)
    argv = request["argv"]
    if not argv[0].lower().endswith((".exe", ".com")):
        raise SystemExit(125)
    if 'stdin_base64' in request:
        if set(request) != {'argv', 'stdin_base64'}:
            raise SystemExit(125)
        data = base64.b64decode(request['stdin_base64'], validate=True)
        if len(data) > 8 * 1024 * 1024:
            raise SystemExit(125)
    else:
        if set(request) != {'argv', 'stdin'} or len(raw) > 1_000_000:
            raise SystemExit(125)
        value = request['stdin']
        data = value.encode('utf-8') if value is not None else None
    result = subprocess.run(argv, input=data, stdin=subprocess.DEVNULL if data is None else None,
                            shell=False, close_fds=True)
    raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()

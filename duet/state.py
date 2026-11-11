import hashlib
import json
import os
import tempfile
from pathlib import Path

from .platform import FileLock


class StopRun(RuntimeError):
    def __init__(self, message, *, reason="execution_error"):
        super().__init__(message)
        self.reason = reason


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def atomic_json(path, value):
    path = Path(path)
    fd, name = tempfile.mkstemp(prefix=".checkpoint-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(value, handle, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(name, path)
        if os.name != "nt":
            directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
    finally:
        if os.path.exists(name):
            os.unlink(name)


class State:
    def __init__(self, root, identity):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        try:
            self.lock = FileLock(self.root / "run.lock")
        except OSError:
            raise StopRun("this run is already active") from None
        path = self.root / "state.json"
        try:
            self.data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {
                "identity": identity, "calls": {"codex": 0, "agy": 0},
                "tasks": {}, "events": [], "stop_reason": ""}
            if (not isinstance(self.data, dict) or not {"identity", "calls", "tasks", "events", "stop_reason"} <= set(self.data)
                    or not isinstance(self.data["tasks"], dict) or not isinstance(self.data["events"], list)
                    or not isinstance(self.data["calls"], dict)
                    or not isinstance(self.data["stop_reason"], str)
                    or not isinstance(self.data.get("requests", {}), dict)
                    or set(self.data["calls"]) != {"codex", "agy"}
                    or any(type(n) is not int or n < 0 for n in self.data["calls"].values())):
                raise StopRun("invalid checkpoint; preserve it for inspection and use a fresh run directory")
            for name, task in self.data["tasks"].items():
                if (not isinstance(name, str) or not isinstance(task, dict)
                        or not isinstance(task.get("phase"), str)
                        or task.get("phase") not in {"baseline", "action", "worker", "review", "finalize", "done"}
                        or not isinstance(task.get("instructions"), str)
                        or type(task.get("rounds")) is not int or task["rounds"] < 0
                        or not isinstance(task.get("history"), list)
                        or any(not isinstance(item, dict) or not isinstance(item.get("action"), dict)
                               or not isinstance(item.get("result"), dict) for item in task["history"])
                        or (task["phase"] == "done" and (not isinstance(task.get("outcome"), str) or task.get("outcome") not in
                            {"candidate", "passed", "duplicate", "blocked"} or not isinstance(task.get("summary"), str)))):
                    raise StopRun("invalid task checkpoint; preserve it for inspection and use a fresh run directory")
                if task["phase"] in {"action", "finalize"} or "pending" in task:
                    from .agents import parse_response
                    try:
                        pending = parse_response(json.dumps(task.get("pending")))
                        if task["phase"] == "action" and (pending["status"] != "action" or not pending["action_json"]):
                            raise ValueError("missing action")
                        if task["phase"] == "finalize" and pending["status"] not in {"candidate", "passed", "duplicate", "blocked"}:
                            raise ValueError("missing final recommendation")
                    except ValueError:
                        raise StopRun("invalid pending checkpoint response; preserve it for inspection") from None
        except (ValueError, OSError):
            self.close()
            raise
        except StopRun:
            self.close()
            raise
        if self.data["identity"] != identity:
            self.close()
            raise StopRun("configuration/source/compiler identity changed; use a new run directory")
        self.save()

    def save(self):
        atomic_json(self.root / "state.json", self.data)

    def event(self, kind, **detail):
        import datetime
        self.data["events"].append({"time": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                                    "kind": kind, **detail})
        self.save()

    def reserve(self, agent, limit):
        if self.data["calls"][agent] >= limit:
            raise StopRun(f"{agent} call budget exhausted", reason="budget_exhausted")
        self.data["calls"][agent] += 1
        self.event("call_reserved", agent=agent, number=self.data["calls"][agent])
        return self.data["calls"][agent]

    def close(self):
        self.lock.close()

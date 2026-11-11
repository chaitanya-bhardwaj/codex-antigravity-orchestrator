"""Local control plane for explicitly registered, trusted investigations."""
import asyncio
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import time
import uuid

from .config import load_config
from .coordinator import run, run_identity
from .platform import FileLock
from .profiles import get_profile
from .state import atomic_json, fingerprint


IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}\Z")
OPAQUE = re.compile(r"[a-f0-9]{32}\Z")
DIGEST = re.compile(r"[a-f0-9]{64}\Z")
TERMINAL = {"finished", "cancelled", "failed", "interrupted"}
STATES = TERMINAL | {"starting", "running", "cancelling"}
MAX_REPORT = 1024 * 1024


class ControlError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def identifier(value):
    if not isinstance(value, str) or not IDENTIFIER.fullmatch(value):
        raise ControlError("invalid_input", "Expected a bounded identifier")
    return value


def read_json(path, limit=4 * 1024 * 1024):
    with Path(path).open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("JSON file exceeds size bound")
    return json.loads(raw.decode("utf-8-sig"))


def load_registry(path):
    path = Path(path).resolve(strict=True)
    value = read_json(path, 256 * 1024)
    if (not isinstance(value, dict) or set(value) != {"version", "investigations"}
            or type(value["version"]) is not int or value["version"] != 1
            or not isinstance(value["investigations"], list)
            or not 1 <= len(value["investigations"]) <= 64):
        raise ControlError("invalid_config", "Invalid registry schema")
    result = {}
    for item in value["investigations"]:
        if (not isinstance(item, dict) or set(item) != {"id", "description", "config", "demo"}
                or not isinstance(item["description"], str) or len(item["description"]) > 2000
                or not isinstance(item["config"], str) or not item["config"]
                or type(item["demo"]) is not bool):
            raise ControlError("invalid_config", "Invalid investigation registration")
        name = identifier(item["id"])
        if name.casefold() in {key.casefold() for key in result}:
            raise ControlError("invalid_config", "Duplicate investigation registration")
        config = Path(item["config"])
        result[name] = {**item, "config": str((path.parent / config).resolve())}
    return result


class RunManager:
    def __init__(self, registry, run_root, *, cleanup_timeout=10):
        self.registry = load_registry(registry)
        self.root = Path(run_root).resolve()
        for entry in self.registry.values():
            self._check_scope(load_config(entry["config"]))
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self._lock = None
        try:
            self._lock = FileLock(self.root / "server.lock")
        except OSError as exc:
            raise ControlError("owner_conflict", "Another server owns this run root") from exc
        self._mutex = asyncio.Lock()
        self._active = None
        self._settlers = set()
        self._closing = False
        self.cleanup_timeout = cleanup_timeout
        try:
            path = self.root / "control.json"
            try:
                self.data = read_json(path) if path.exists() else {
                    "schema_version": 1, "preparations": {}, "operations": {}, "runs": {}}
            except (ValueError, UnicodeError) as exc:
                raise ControlError("corrupt_control_state", "Unreadable control manifest; preserve it for inspection") from exc
            self._validate(self.data)
            recovered = copy.deepcopy(self.data)
            for record in recovered["runs"].values():
                if record["state"] not in TERMINAL:
                    record.update(state="interrupted", reason="owner_lost", updated_at=time.time())
            self._commit(recovered)
        except BaseException:
            self._release_lock()
            raise

    def _check_scope(self, config):
        for source in get_profile(config).lock_paths(config):
            path = Path(source).resolve()
            if self.root.is_relative_to(path) or path.is_relative_to(self.root):
                raise ControlError("invalid_config", "Run storage must not overlap project inputs")

    def _validate(self, value):
        try:
            if (not isinstance(value, dict)
                    or set(value) != {"schema_version", "preparations", "operations", "runs"}
                    or type(value["schema_version"]) is not int or value["schema_version"] != 1):
                raise ValueError()
            for field in ("preparations", "operations", "runs"):
                if not isinstance(value[field], dict) or len(value[field]) > 1024:
                    raise ValueError()
            for key, prep in value["preparations"].items():
                if (not OPAQUE.fullmatch(key) or not isinstance(prep, dict)
                        or not DIGEST.fullmatch(prep["digest"])
                        or not isinstance(prep["summary"], dict)):
                    raise ValueError()
                identifier(prep["alias"])
            for key, record in value["runs"].items():
                if (not OPAQUE.fullmatch(key) or not isinstance(record, dict)
                        or record["state"] not in STATES or not isinstance(record["reason"], str)
                        or record["preparation_id"] not in value["preparations"]
                        or not isinstance(record["snapshots"], list) or len(record["snapshots"]) > 4
                        or any(not isinstance(v, str) or not DIGEST.fullmatch(v)
                               for v in record["snapshots"])):
                    raise ValueError()
            for key, operation in value["operations"].items():
                identifier(key)
                if (not isinstance(operation, dict) or operation["run_id"] not in value["runs"]
                        or operation["preparation_id"] not in value["preparations"]
                        or operation["preparation_id"] != value["runs"][operation["run_id"]]["preparation_id"]
                        or not DIGEST.fullmatch(operation["request_digest"])):
                    raise ValueError()
        except (KeyError, TypeError, ValueError) as exc:
            raise ControlError("corrupt_control_state", "Invalid saved control manifest; preserve it for inspection") from exc

    def _commit(self, value):
        self._validate(value)
        atomic_json(self.root / "control.json", value)
        self.data = value

    def _update(self, run_id, **changes):
        value = copy.deepcopy(self.data)
        value["runs"][run_id].update(changes, updated_at=time.time())
        self._commit(value)

    def _release_lock(self):
        if self._lock is not None:
            self._lock.close()
            self._lock = None

    def _record(self, run_id):
        identifier(run_id)
        if run_id not in self.data["runs"]:
            raise ControlError("unknown_run", "Unknown run identifier")
        return self.data["runs"][run_id]

    def _path(self, run_id, relative):
        self._record(run_id)
        base = self.root / "runs" / run_id
        target = base / relative
        if not target.resolve().is_relative_to(base.resolve()) or not base.resolve().is_relative_to(self.root):
            raise ControlError("invalid_input", "Run artifact escapes its storage scope")
        return target

    def _inputs(self, alias):
        entry = self.registry.get(alias)
        if entry is None:
            raise ControlError("unknown_investigation", "Unknown registered investigation")
        try:
            config = load_config(entry["config"])
            self._check_scope(config)
            identity = run_identity(config)
        except ControlError:
            raise
        except (ValueError, RuntimeError, OSError) as exc:
            raise ControlError("invalid_config", str(exc)) from exc
        summary = {"investigation_id": alias, "description": entry["description"],
                   "demo": entry["demo"], "models": config["models"],
                   "efforts": {"codex": "medium", "agy": "high"},
                   "agents": config["agents"], "limits": config["limits"],
                   "profile": config["profile"], "tasks": config["tasks"],
                   "capabilities": "Configured investigations only; no project edits or publishing",
                   "disconnect": "Stop owned work on graceful connection close"}
        return config, fingerprint({"identity": identity, "registration": entry}), summary

    def list_investigations(self):
        return [{"id": value["id"], "description": value["description"], "demo": value["demo"]}
                for value in self.registry.values()]

    async def prepare(self, investigation_id):
        identifier(investigation_id)
        config, digest, summary = await asyncio.to_thread(self._inputs, investigation_id)
        async with self._mutex:
            if self._closing:
                raise ControlError("shutdown_in_progress", "Server is shutting down")
            prep_id = uuid.uuid4().hex
            value = copy.deepcopy(self.data)
            value["preparations"][prep_id] = {"alias": investigation_id, "digest": digest,
                                                "summary": summary, "created_at": time.time()}
            self._commit(value)
        return {"preparation_id": prep_id, "digest": digest, "summary": summary}

    async def start(self, preparation_id, operation_id, confirmed_digest):
        identifier(preparation_id)
        identifier(operation_id)
        if not isinstance(confirmed_digest, str) or not DIGEST.fullmatch(confirmed_digest):
            raise ControlError("confirmation_required", "Confirm the displayed preparation digest first")
        request = fingerprint({"preparation_id": preparation_id, "confirmed_digest": confirmed_digest})
        async with self._mutex:
            previous = self.data["operations"].get(operation_id)
            if previous is not None:
                if previous["request_digest"] != request:
                    raise ControlError("operation_conflict", "Operation identifier already used for different input")
                return self.get_run(previous["run_id"])
            if self._closing:
                raise ControlError("shutdown_in_progress", "Server is shutting down")
            if self._active is not None:
                raise ControlError("busy", "An investigation still owns the active slot")
            preparation = self.data["preparations"].get(preparation_id)
            if preparation is None:
                raise ControlError("invalid_input", "Unknown preparation")
            if preparation["digest"] != confirmed_digest:
                raise ControlError("confirmation_required", "Confirmation does not match the displayed preparation")
            config, current, _ = await asyncio.to_thread(self._inputs, preparation["alias"])
            if current != preparation["digest"]:
                raise ControlError("preparation_changed", "Configured inputs changed; prepare and confirm again")
            run_id = uuid.uuid4().hex
            value = copy.deepcopy(self.data)
            value["runs"][run_id] = {"preparation_id": preparation_id, "state": "starting",
                                       "reason": "", "snapshots": [], "created_at": time.time(),
                                       "updated_at": time.time()}
            value["operations"][operation_id] = {"run_id": run_id, "preparation_id": preparation_id,
                                                  "request_digest": request}
            # No suspension between persisting consumption and registering ownership.
            self._commit(value)
            task = asyncio.create_task(self._execute(run_id, config))
            self._active = (run_id, task)
            task.add_done_callback(lambda done: self._schedule_settle(run_id, done))
            return self.get_run(run_id)

    async def _execute(self, run_id, config):
        self._update(run_id, state="running")
        outcomes = []
        code = await run(config, self._path(run_id, "."), manage_signals=False,
                         report_output=None, on_outcome=outcomes.append)
        return outcomes[-1] if outcomes else {"reason": "execution_error", "exit_code": code}

    def _schedule_settle(self, run_id, task):
        settlement = asyncio.create_task(self._settle(run_id, task))
        self._settlers.add(settlement)
        settlement.add_done_callback(self._settlers.discard)

    async def _settle(self, run_id, task):
        if task.cancelled():
            outcome = {"reason": "cancelled", "exit_code": 1}
        else:
            try:
                outcome = task.result()
            except Exception as exc:
                outcome = {"reason": getattr(exc, "reason", "execution_error"), "exit_code": 1}
        async with self._mutex:
            record = self._record(run_id)
            if record["state"] not in TERMINAL:
                if outcome["reason"] == "catalog_completed":
                    state, reason = "finished", "catalog_completed"
                elif outcome["reason"] == "cancelled":
                    state, reason = "cancelled", record.get("cancel_reason", "user_cancel")
                else:
                    state, reason = "failed", outcome["reason"]
                self._update(run_id, state=state, reason=reason, outcome=outcome)
            self._active = None
            if self._closing:
                self._release_lock()

    def get_run(self, run_id):
        record = copy.deepcopy(self._record(run_id))
        result = {"run_id": run_id, "state": record["state"], "reason": record["reason"],
                  "calls": None, "tokens": None, "tasks": {}, "last_event": None}
        path = self._path(run_id, "state.json")
        if path.exists():
            try:
                checkpoint = read_json(path)
                result["calls"] = checkpoint["calls"]
                result["tasks"] = {name: {"phase": task.get("phase"), "outcome": task.get("outcome")}
                                   for name, task in checkpoint["tasks"].items()}
                events = checkpoint.get("events", [])
                result["last_event"] = events[-1] if events else None
                result["stop_reason"] = checkpoint.get("stop_reason", "")
            except (ValueError, OSError, KeyError, TypeError, AttributeError):
                result["checkpoint_error"] = "Checkpoint unavailable or invalid; evidence preserved"
        return result

    async def cancel(self, run_id, *, reason="user_cancel"):
        async with self._mutex:
            record = self._record(run_id)
            if record["state"] in TERMINAL or record["state"] == "cancelling":
                return self.get_run(run_id)
            self._update(run_id, state="cancelling", cancel_reason=reason)
            if self._active and self._active[0] == run_id:
                self._active[1].cancel()
            return self.get_run(run_id)

    async def close(self, reason="client_disconnect"):
        self._closing = True
        if self._active:
            run_id, task = self._active
            await self.cancel(run_id, reason=reason)
            done, _ = await asyncio.wait({task}, timeout=self.cleanup_timeout)
            if not done:
                self._update(run_id, state="interrupted", reason="cleanup_timeout")
                return False
            # The done callback schedules settlement before this task resumes.
            await asyncio.sleep(0)
            if self._settlers:
                await asyncio.gather(*list(self._settlers))
        self._release_lock()
        return True

    def _capture_report(self, run_id):
        path = self._path(run_id, "morning.md")
        for _ in range(3):
            with path.open("rb") as stream:
                before = os.fstat(stream.fileno())
                raw = stream.read(MAX_REPORT + 1)
                after = os.fstat(stream.fileno())
            if len(raw) > MAX_REPORT:
                raise ControlError("report_too_large", "Report exceeds the 1 MiB bound")
            current = path.stat()
            if (before.st_mtime_ns, before.st_size, before.st_ino) == (
                    after.st_mtime_ns, after.st_size, after.st_ino) == (
                    current.st_mtime_ns, current.st_size, current.st_ino):
                try:
                    raw.decode("utf-8")
                except UnicodeDecodeError as exc:
                    raise ControlError("report_encoding_error", "Report is not valid UTF-8") from exc
                return raw
        raise ControlError("report_changing", "Report changed while being captured; try again")

    async def get_report(self, run_id, *, report_version=None, offset=0, limit=32768):
        self._record(run_id)
        if type(offset) is not int or offset < 0 or type(limit) is not int or not 4 <= limit <= 32768:
            raise ControlError("invalid_input", "Invalid report offset or limit")
        async with self._mutex:
            record = self._record(run_id)
            if report_version is None:
                if offset:
                    raise ControlError("invalid_input", "Continuation requires its report version")
                try:
                    raw = await asyncio.to_thread(self._capture_report, run_id)
                except FileNotFoundError:
                    return {"availability": "unavailable" if record["state"] in TERMINAL else "pending",
                            "finality": "partial", "text": "", "report_version": None, "next_offset": None}
                report_version = hashlib.sha256(raw).hexdigest()
                snapshots = list(record["snapshots"])
                if report_version not in snapshots:
                    directory = self._path(run_id, "reports")
                    directory.mkdir(parents=True, exist_ok=True)
                    target = self._path(run_id, "reports/" + report_version + ".txt")
                    target.write_bytes(raw)
                    snapshots.append(report_version)
                    evicted = snapshots[:-4]
                    self._update(run_id, snapshots=snapshots[-4:])
                    for old in evicted:
                        self._path(run_id, "reports/" + old + ".txt").unlink(missing_ok=True)
            else:
                if (not isinstance(report_version, str) or not DIGEST.fullmatch(report_version)
                        or report_version not in record["snapshots"]):
                    raise ControlError("stale_report", "Unknown or evicted report version; read from the beginning")
                try:
                    with self._path(run_id, "reports/" + report_version + ".txt").open("rb") as stream:
                        raw = stream.read(MAX_REPORT + 1)
                except FileNotFoundError as exc:
                    raise ControlError("stale_report", "Report snapshot is unavailable") from exc
                if len(raw) > MAX_REPORT or hashlib.sha256(raw).hexdigest() != report_version:
                    raise ControlError("stale_report", "Report snapshot changed")
            if offset > len(raw) or (offset < len(raw) and raw[offset] & 0xC0 == 0x80):
                raise ControlError("invalid_input", "Offset is outside a report codepoint boundary")
            chunk = raw[offset:offset + limit]
            while chunk:
                try:
                    text = chunk.decode("utf-8")
                    break
                except UnicodeDecodeError:
                    chunk = chunk[:-1]
            else:
                text = ""
            next_offset = offset + len(chunk)
            return {"availability": "available", "finality": "final" if record["state"] == "finished" else "partial",
                    "report_version": report_version, "text": text,
                    "next_offset": next_offset if next_offset < len(raw) else None}

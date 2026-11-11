import argparse
import asyncio
import json
import os
from pathlib import Path
import sys

from .actions import source_hash
from .agents import Agents
from .config import load_config
from .platform import FileLock, install_signals
from .profiles import get_profile
from .state import State, StopRun, fingerprint


def compact_history(history, limit=16000):
    if len(json.dumps(history)) <= limit:
        return history
    compact = json.loads(json.dumps(history))
    for item in compact:
        for record in item.get("result", {}).get("records", []):
            for name in ("stdout", "stderr"):
                value = record.get(name, "")
                record[name] = value[:350] + ("\n[...]\n" + value[-650:] if len(value) > 1000 else value[350:])
        for name, text in item.get("result", {}).get("files", {}).items():
            item["result"]["files"][name] = text[:2500]
        if item.get("action", {}).get("type") == "probe":
            item["action"]["files"] = [{"path": f["path"], "content": f["content"][:1500]}
                                        for f in item["action"]["files"]]
    if len(json.dumps(compact)) > limit:
        raise StopRun("context limit reached; checkpoint saved for manual follow-up")
    return compact


class Coordinator:
    def __init__(self, config, state, agents=None, actions=None, profile=None):
        self.config, self.state = config, state
        self.profile = profile or get_profile(config)
        self.agents = agents or Agents(config, state)
        self.actions = actions or self.profile.actions(config, state)

    def guard(self):
        if self.profile.identity(self.config) != self.state.data["identity"]["tools"]:
            raise StopRun("selected tools changed during run; mixed-identity evidence rejected",
                          reason="identity_changed")

    async def execute(self, task, entry, action, suffix="", repeat=False):
        self.guard()
        number = len(entry["history"])
        result = await self.actions.execute(task, action, str(number) + suffix, repeat=repeat)
        self.guard()
        return result

    async def task(self, task):
        entry = self.state.data["tasks"].setdefault(task["name"], {
            "phase": "baseline", "history": [], "instructions": task["instructions"], "rounds": 0})
        while entry["phase"] != "done":
            phase = entry["phase"]
            if phase in {"baseline", "action"}:
                action = self.profile.baseline if phase == "baseline" else json.loads(entry["pending"]["action_json"])
                try:
                    result = await self.execute(task, entry, action,
                                                repeat=phase == "action" and action.get("type") in {"checks", "package", "probe"})
                except (ValueError, RuntimeError, TimeoutError, OSError) as exc:
                    if isinstance(exc, StopRun):
                        raise
                    result = {"error": str(exc)}
                    if action.get("type") in {"checks", "package", "probe"}:
                        result["execution_failed"] = True
                entry["history"].append({"action": action, "result": result})
                entry["phase"] = "review" if self.profile.passed(task, [result]) else "worker"
                if phase == "baseline" and "error" in result:
                    entry.update(phase="done", outcome="blocked", summary=result["error"])
            elif phase in {"worker", "review"}:
                if entry["rounds"] >= self.config["limits"]["rounds_per_package"]:
                    entry.update(phase="done", outcome="blocked", summary="per-task round limit reached")
                    self.state.save()
                    break
                context = {"task": task["name"], "profile": self.profile.action_docs,
                           "instructions": entry["instructions"], "history": compact_history(entry["history"])}
                snapshot = self.actions.snapshot(task)
                context["file_catalog"] = [p.relative_to(snapshot).as_posix() for p in sorted(snapshot.rglob("*"))
                                           if p.is_file()][:80]
                if phase == "review":
                    context["recommendation"] = entry.get("pending", {})
                    context["instructions"] += " Independently assess evidence and scope. Use continue for more investigation, or action for a direct bounded check. No public posting."
                response = await self.agents.call("agy" if phase == "worker" else "codex", context)
                entry["rounds"] += 1
                entry["pending"] = response
                if response["status"] == "action":
                    if not response["action_json"]:
                        raise StopRun("agent requested action without parameters")
                    entry["phase"] = "action"
                elif phase == "worker":
                    entry["phase"] = "review"
                elif response["status"] == "continue":
                    entry.update(phase="worker", instructions=response["instructions"])
                else:
                    entry["phase"] = "finalize"
            elif phase == "finalize":
                response = entry["pending"]
                outcome = response["status"]
                if outcome == "passed" and not self.profile.passed(task, [h["result"] for h in entry["history"]]):
                    outcome = "blocked"
                    response["summary"] = "Passing claim lacks successful configured-check evidence. " + response["summary"]
                if outcome == "candidate":
                    original = self.profile.confirmation(task, entry["history"], response)
                    if original is None:
                        outcome = "blocked"
                        response["summary"] = "Candidate evidence gate not satisfied. " + response["summary"]
                    else:
                        try:
                            confirmation = await self.execute(task, entry, original["action"], "-confirm", repeat=True)
                            if not self.profile.confirmed(task, original["result"], confirmation):
                                raise ValueError("fresh reproduction does not match the first failure signature")
                        except (ValueError, RuntimeError, TimeoutError, OSError) as exc:
                            if isinstance(exc, StopRun):
                                raise
                            outcome = "blocked"
                            response["summary"] = "Fresh confirmation failed: " + str(exc)
                        else:
                            entry["confirmation"] = confirmation
                            draft = self.state.root / "drafts" / (task["name"] + ".md")
                            draft.parent.mkdir(exist_ok=True)
                            draft.write_text("# " + response["issue_title"] + "\n\n" + response["issue_body"]
                                             + "\n\nLocal investigation draft only. Human validity, duplicate and current-revision review is required before posting.\n",
                                             encoding="utf-8")
                entry.update(phase="done", outcome=outcome, summary=response["summary"])
                self.state.event("task_completed", task=task["name"], outcome=outcome)
            else:
                raise StopRun("invalid saved coordinator phase")
            self.state.save()

    async def run(self):
        self.guard()
        for task in self.config["tasks"]:
            await self.task(task)
        self.state.data["stop_reason"] = "catalog completed"
        self.state.save()


def report(state, config, profile):
    lines = ["# Investigation summary", "", "No public posts, commits or pushes were requested by the coordinator.",
             "", "Stop: " + (state.data.get("stop_reason") or "interrupted"),
             "Calls reserved (including interrupted attempts): " + json.dumps(state.data["calls"]),
             "Token totals: not aggregated; raw CLI usage, when supplied, is in agent logs.", ""]
    for task in config["tasks"]:
        entry = state.data["tasks"].get(task["name"], {})
        lines += ["## " + task["name"], "Status: " + entry.get("outcome", "unfinished"),
                  entry.get("summary", "Saved phase: " + entry.get("phase", "not started")), ""]
    lines += ["## Limits", profile.scope_note,
              "Candidates are local investigation drafts, not automatic claims of new bugs.",
              "Execution policy: " + config["profile"]["execution"], ""]
    (state.root / "morning.md").write_text("\n".join(lines), encoding="utf-8")


def run_identity(config):
    profile = get_profile(config)
    return {"version": 2, "config": fingerprint(config), "tools": profile.identity(config),
            "engine": source_hash(Path(__file__).parent), "platform": sys.platform,
            "sources": {t["name"]: source_hash(t["path"]) for t in config["tasks"]}}


async def run(config, root, *, manage_signals=True, report_output=print, on_outcome=None):
    profile = get_profile(config)
    identity = run_identity(config)
    root = Path(root).resolve()
    for source in profile.lock_paths(config):
        path = Path(source)
        if root.is_relative_to(path) or path.is_relative_to(root):
            raise ValueError("run directory must not overlap project or compiler inputs")
    state = State(root, identity)
    locks = []
    restore_signals = (install_signals(asyncio.get_running_loop(), asyncio.current_task())
                       if manage_signals else lambda: None)
    outcome = {"reason": "execution_error", "exit_code": 1}
    try:
        lock_dir = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / ".cache"))) / "duet/locks"
        lock_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        for source in sorted(set(profile.lock_paths(config))):
            try:
                locks.append(FileLock(lock_dir / (fingerprint(os.path.normcase(source)) + ".lock")))
            except OSError:
                raise StopRun("another Duet run already uses a selected project/toolchain") from None
        state.data["stop_reason"] = ""
        async with asyncio.timeout(config["limits"]["run_seconds"]):
            await Coordinator(config, state, profile=profile).run()
        outcome = {"reason": "catalog_completed", "exit_code": 0}
    except (StopRun, ValueError, OSError, RuntimeError, TimeoutError, asyncio.CancelledError) as exc:
        state.data["stop_reason"] = str(exc) or type(exc).__name__
        state.save()
        reason = ("cancelled" if isinstance(exc, asyncio.CancelledError) else
                  "deadline_exceeded" if isinstance(exc, TimeoutError) else
                  getattr(exc, "reason", "execution_error"))
        outcome = {"reason": reason, "exit_code": 1}
        return 1
    finally:
        try:
            report(state, config, profile)
        finally:
            for lock in reversed(locks):
                lock.close()
            state.close()
            restore_signals()
        if report_output is not None:
            report_output(str(root / "morning.md"))
        if on_outcome is not None:
            on_outcome(outcome)
    return 0


def main():
    parser = argparse.ArgumentParser(description="Event-driven Codex + Antigravity coordinator")
    parser.add_argument("config", type=Path)
    parser.add_argument("--run-dir", type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    try:
        return asyncio.run(run(load_config(args.config), args.run_dir))
    except (ValueError, OSError, StopRun) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

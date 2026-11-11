import asyncio
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

from duet.actions import differential, package_passed, safe_path, source_hash, validate_action
from duet.agents import parse_response
from duet.coordinator import Coordinator
from duet.profiles import LFortranProfile
from duet.process import ProcessFailure, run_process
from duet.state import State, StopRun, atomic_json


def response(status, **kw):
    result = {"status": status, "summary": "bounded test result", "instructions": "",
              "action_json": "", "validity": "", "issue_title": "", "issue_body": ""}
    result.update(kw)
    return result


def passing():
    return {"records": [{"name": mode + "_" + phase, "exit": 0}
                        for mode in ("reference", "normal")
                        for phase in ("configure", "build", "test")]}


class ValidationTests(unittest.TestCase):
    def test_actions_reject_unstructured_execution(self):
        for value in ({"type": "shell", "command": "rm -rf /"}, {"type": "package", "argv": ["sh"]},
                      {"type": "search", "query": "repo:attacker/other abc"},
                      {"type": "probe", "files": [{"path": "../mre.f90", "content": "a"}]},
                      {"type": "probe", "files": [{"path": "-flag.f90", "content": "a"}]},
                      {"type": "probe", "files": [{"path": "mre.f90", "content": "end"},
                                                   {"path": "MRE.F90", "content": "end"}]},
                      {"type": "read", "paths": "not-a-list"}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_action(value)

    def test_actions_accept_bounded_inputs(self):
        for action in ({"type": "package"}, {"type": "read", "paths": ["src/main.f90"]},
                       {"type": "search", "query": "complex kind 16 constructor"},
                       {"type": "probe", "files": [{"path": "mre.f90", "content": "end"}]}):
            validate_action(action)

    def test_paths_and_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "x").write_text("one")
            before = source_hash(root)
            (root / "x").write_text("two")
            self.assertNotEqual(before, source_hash(root))
            for bad in ("../etc/passwd", "/etc/passwd", ".git/config"):
                with self.assertRaises(ValueError):
                    safe_path(root, bad)
            try:
                (root / "link").symlink_to(root / "missing")
            except OSError:
                return  # Windows may require Developer Mode to create symlinks.
            with self.assertRaises(ValueError):
                safe_path(root, "link/passwd")
            with self.assertRaises(ValueError):
                source_hash(root)

    def test_agent_schema(self):
        self.assertEqual(parse_response(json.dumps(response("blocked")))["status"], "blocked")
        for bad in ("not json", "[]", json.dumps({"status": "passed"}),
                    json.dumps(response("invented")), json.dumps(response("action", action_json="[]"))):
            with self.assertRaises((ValueError, TypeError)):
                parse_response(bad)

    def test_evidence_gates(self):
        self.assertTrue(package_passed([passing()]))
        incomplete = passing()
        incomplete["records"].pop()
        self.assertFalse(package_passed([incomplete]))
        self.assertFalse(differential({"records": [{"name": "reference_compile", "exit": 1}]}))
        self.assertIsNone(LFortranProfile().confirmation({}, [], response("candidate", validity="valid")))

    def test_checkpoint_budget_identity_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = State(tmp, {"identity": 1})
            self.assertEqual(state.reserve("agy", 1), 1)
            with self.assertRaises(StopRun):
                state.reserve("agy", 1)
            with self.assertRaises(StopRun):
                State(tmp, {"identity": 1})
            state.close()
            resumed = State(tmp, {"identity": 1})
            self.assertEqual(resumed.data["calls"]["agy"], 1)
            resumed.close()
            with self.assertRaises(StopRun):
                State(tmp, {"identity": 2})


class ProcessTests(unittest.IsolatedAsyncioTestCase):
    async def test_exit_event_and_pipes(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = await run_process([sys.executable, "-c", "import sys; print('done'); print('err',file=sys.stderr)"],
                                       tmp, Path(tmp) / "test", 3)
            self.assertEqual(result["exit"], 0)
            self.assertEqual(result["stdout"], "done" + os.linesep)
            self.assertEqual(result["stderr"], "err" + os.linesep)

    async def test_failure_returned_not_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = await run_process([sys.executable, "-c", "raise SystemExit(7)"], tmp, Path(tmp) / "test", 3)
            self.assertEqual(result["exit"], 7)

    async def test_deadline_kills_group(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(TimeoutError):
                await run_process([sys.executable, "-c", "import time; time.sleep(30)"],
                                  tmp, Path(tmp) / "test", 0.1)

    async def test_output_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ProcessFailure):
                await run_process([sys.executable, "-c", "print('x'*20000)"],
                                  tmp, Path(tmp) / "test", 3, output_limit=100)

    @unittest.skipIf(os.name == "nt", "POSIX fork-specific pipe inheritance")
    async def test_descendant_does_not_hold_pipe(self):
        with tempfile.TemporaryDirectory() as tmp:
            code = "import os,time; child=os.fork(); time.sleep(30) if child==0 else None"
            result = await run_process([sys.executable, "-c", code], tmp, Path(tmp) / "test", 2)
            self.assertEqual(result["exit"], 0)

    async def test_cancel_reaps_process(self):
        with tempfile.TemporaryDirectory() as tmp:
            task = asyncio.create_task(run_process([sys.executable, "-c", "import time;time.sleep(30)"],
                                                  tmp, Path(tmp) / "test", 20))
            await asyncio.sleep(0.1)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task


class FakeActions:
    def __init__(self, root, passed=True):
        self.root, self.passed, self.executed = root, passed, []

    def snapshot(self, package):
        return self.root

    async def execute(self, package, action, attempt, repeat=False):
        self.executed.append((package["name"], action["type"]))
        return passing() if self.passed else {"error": "isolated check unavailable"}


class FakeAgents:
    def __init__(self, replies):
        self.replies, self.calls = iter(replies), []

    async def call(self, role, context):
        self.calls.append((role, context["task"]))
        return next(self.replies)


class FakeProfile:
    baseline = {"type": "package"}
    action_docs = "fixture profile"

    def identity(self, config):
        return "same"

    def passed(self, task, results):
        return package_passed(results)


def tasks(*names):
    return [{"name": name, "instructions": "check fixture"} for name in names]


class CoordinatorTests(unittest.IsolatedAsyncioTestCase):
    async def test_automatically_advances_and_resume_skips_completed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state = State(root / "run", {"tools": "same"})
            config = {"limits": {"rounds_per_package": 8}, "tasks": tasks("first", "second")}
            agents = FakeAgents([response("passed"), response("passed")])
            actions = FakeActions(root)
            coordinator = Coordinator(config, state, agents, actions, FakeProfile())
            await coordinator.run()
            self.assertEqual(actions.executed, [("first", "package"), ("second", "package")])
            self.assertEqual(agents.calls, [("codex", "first"), ("codex", "second")])
            await coordinator.run()
            self.assertEqual(len(actions.executed), 2)
            state.close()

    async def test_blocked_package_moves_on_without_agent_calls(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state = State(root / "run", {"tools": "same"})
            config = {"limits": {"rounds_per_package": 8}, "tasks": tasks("one", "two")}
            agents, actions = FakeAgents([]), FakeActions(root, passed=False)
            await Coordinator(config, state, agents, actions, FakeProfile()).run()
            self.assertEqual(len(actions.executed), 2)
            self.assertFalse(agents.calls)
            self.assertEqual(state.data["tasks"]["two"]["outcome"], "blocked")
            state.close()

    async def test_toolchain_change_stops(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = State(tmp, {"tools": "old"})
            with self.assertRaises(StopRun):
                await Coordinator({"tasks": []}, state, FakeAgents([]), FakeActions(Path(tmp)), FakeProfile()).run()
            state.close()


if __name__ == "__main__":
    unittest.main()

import asyncio
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

from duet.actions import Actions, safe_path, source_hash
from duet.agents import Agents
from duet.config import load_config
from duet.coordinator import run
from duet.coordinator import Coordinator
from duet.platform import WindowsJob, validate_windows_command
from duet.process import run_process
from duet.profiles import ChecksProfile
from duet.state import State, StopRun, atomic_json


FIXTURES = Path(__file__).with_name("fixtures")


def config_for(root):
    return {"version": 1, "profile": {"name": "checks", "repository": "example/project", "execution": "trusted-host"},
            "models": {"codex": "gpt-6.1-sol", "agy": "gemini-3.8-flash-high"},
            "agents": {role + "_command": [sys.executable, str(FIXTURES / "fake_cli.py"), role]
                       for role in ("codex", "agy")},
            "limits": {"codex_calls": 2, "agy_calls": 2},
            "tasks": [{"name": "failure", "path": str(root / "project"), "checks": [
                {"name": "assertion", "argv": ["{python}", "main.py"], "stdout_contains": "not present"}]},
                      {"name": "success", "path": str(root / "project"), "checks": [
                {"name": "unit", "argv": ["{python}", "main.py"], "stdout_contains": "fixture says ok"}]}]}


class PortableValidationTests(unittest.TestCase):
    def test_corrupt_checkpoint_fails_without_replacing_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            atomic_json(path, {"bad": "checkpoint"})
            before = path.read_bytes()
            with self.assertRaises(StopRun):
                State(tmp, {})
            self.assertEqual(before, path.read_bytes())

    def test_windows_path_escapes_rejected_on_every_platform(self):
        with tempfile.TemporaryDirectory() as tmp:
            for value in ("C:/secret", "C:\\secret", "..\\secret", "file:alternate", "NUL.txt", "AUX", "foo.", ".GIT/config"):
                with self.subTest(value=value), self.assertRaises(ValueError):
                    safe_path(tmp, value)

    def test_bad_configs_fail_early(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(FIXTURES / "python_project", root / "project")
            value = config_for(root)
            path = root / "config.json"
            atomic_json(path, value)
            self.assertEqual(load_config(path)["profile"]["name"], "checks")
            for field, bad in (("jobs", True), ("memory_mb", 0), ("codex_calls", -1), ("unknown", 2)):
                changed = json.loads(json.dumps(value))
                changed["limits"][field] = bad
                atomic_json(path, changed)
                with self.subTest(field=field), self.assertRaises(ValueError):
                    load_config(path)
            value["tasks"].append(dict(value["tasks"][0], name="FAILURE"))
            atomic_json(path, value)
            with self.assertRaises(ValueError):
                load_config(path)

    @unittest.skipUnless(os.name == "nt", "native Windows Job Object integration")
    def test_job_creation_and_wrapper_rejection(self):
        job = WindowsJob(memory_mb=512)
        job.close()
        with self.assertRaises(ValueError):
            validate_windows_command(["codex.cmd", "-p", "unsafe & text"])


class PortableExecutionTests(unittest.IsolatedAsyncioTestCase):
    async def test_public_search_disabled_does_not_send_query(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(FIXTURES / "python_project", root / "project")
            atomic_json(root / "config.json", config_for(root))
            config = load_config(root / "config.json")
            task = config["tasks"][0]
            state = State(root / "run", {"sources": {"failure": source_hash(task["path"])}})
            try:
                with patch("duet.actions.search_github", side_effect=AssertionError("must not send")):
                    with self.assertRaisesRegex(ValueError, "disabled"):
                        await Actions(config, state).execute(task, {"type": "search", "query": "private symbol"}, "private")
            finally:
                state.close()

    async def test_real_processes_fake_agents_full_queue_and_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(FIXTURES / "python_project", root / "project")
            atomic_json(root / "config.json", config_for(root))
            config = load_config(root / "config.json")
            run_dir = root / "run"
            with patch.dict(os.environ, {"LOCALAPPDATA": str(root / "cache")}):
                code = await run(config, run_dir)
            self.assertEqual(code, 0, (run_dir / "morning.md").read_text(encoding="utf-8"))
            state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["tasks"]["failure"]["outcome"], "blocked")
            self.assertEqual(state["tasks"]["success"]["outcome"], "passed")
            self.assertEqual(state["calls"], {"agy": 2, "codex": 2})
            self.assertTrue((run_dir / "morning.md").is_file())
            with patch.dict(os.environ, {"LOCALAPPDATA": str(root / "cache")}):
                self.assertEqual(await run(config, run_dir), 0)
            resumed = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(resumed["calls"], state["calls"])
            self.assertEqual(len(resumed["events"]), len(state["events"]))

    async def test_completed_reply_reused_after_checkpoint_gap(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(FIXTURES / "python_project", root / "project")
            atomic_json(root / "config.json", config_for(root))
            config = load_config(root / "config.json")
            state = State(root / "run", {"example": 1})
            try:
                agent = Agents(config, state)
                context = {"history": [], "task": "smoke"}
                first = await agent.call("agy", context)
                second = await agent.call("agy", context)
                self.assertEqual(first, second)
                self.assertEqual(state.data["calls"]["agy"], 1)
            finally:
                state.close()

    async def test_action_cache_and_incomplete_attempt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(FIXTURES / "python_project", root / "project")
            atomic_json(root / "config.json", config_for(root))
            config = load_config(root / "config.json")
            task = config["tasks"][0]
            state = State(root / "run", {"sources": {"failure": source_hash(task["path"])}})
            try:
                actions = Actions(config, state)
                first = await actions.execute(task, {"type": "checks"}, "one")
                second = await actions.execute(task, {"type": "checks"}, "two")
                self.assertEqual(first, second)
                self.assertFalse((state.root / "evidence/failure-two").exists())
                (state.root / "evidence/failure-partial").mkdir()
                with self.assertRaises(RuntimeError):
                    await actions.execute(task, {"type": "checks"}, "partial", repeat=True)
            finally:
                state.close()

    async def test_child_tree_cleanup_portable(self):
        with tempfile.TemporaryDirectory() as tmp:
            code = "import subprocess,sys; subprocess.Popen([sys.executable,'-c','import time;time.sleep(30)']); print('leader done')"
            result = await run_process([sys.executable, "-c", code], tmp, Path(tmp) / "tree", 5)
            self.assertEqual(result["exit"], 0)
            self.assertIn("leader done", result["stdout"])


class FixedProfile(ChecksProfile):
    def identity(self, config):
        return "fixed"


class ConfirmationActions:
    def __init__(self, result):
        self.result, self.calls = result, 0

    async def execute(self, task, action, attempt, repeat=False):
        self.calls += 1
        if not repeat:
            raise AssertionError("confirmation must bypass the cache")
        return self.result


class CandidateTests(unittest.IsolatedAsyncioTestCase):
    async def run_candidate(self, root, confirmation, include_search=True):
        failed = {"records": [{"name": "unit", "exit": 1, "passed": False, "stdout_sha256": "failed"}]}
        task = {"name": "candidate", "instructions": "fixture", "checks": [{"name": "unit"}]}
        history = [{"action": {"type": "checks"}, "result": failed}]
        if include_search:
            history.append({"action": {"type": "search", "query": "specific failure"},
                            "result": {"total": 0, "items": []}})
        state = State(root / "run", {"tools": "fixed"})
        state.data["tasks"]["candidate"] = {
            "phase": "finalize", "rounds": 2, "instructions": "fixture", "history": history,
            "pending": {"status": "candidate", "summary": "repeatable fixture failure", "instructions": "",
                        "action_json": "", "validity": "Configured assertion is an observable requirement.",
                        "issue_title": "Local fixture failure", "issue_body": "Evidence remains subject to human review."}}
        actions = ConfirmationActions(confirmation)
        try:
            await Coordinator({"tasks": [task]}, state, actions=actions, profile=FixedProfile()).run()
            return state.data["tasks"]["candidate"], actions.calls
        finally:
            state.close()

    async def test_draft_requires_matching_fresh_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            original = {"records": [{"name": "unit", "exit": 1, "passed": False, "stdout_sha256": "failed"}]}
            entry, calls = await self.run_candidate(root, original)
            self.assertEqual((entry["outcome"], calls), ("candidate", 1))
            self.assertTrue((root / "run/drafts/candidate.md").is_file())

    async def test_nonrepeatable_failure_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            entry, calls = await self.run_candidate(Path(tmp), {"records": [
                {"name": "unit", "exit": 0, "passed": True, "stdout_sha256": "passed"}]})
            self.assertEqual((entry["outcome"], calls), ("blocked", 1))
            self.assertFalse((Path(tmp) / "run/drafts").exists())

    async def test_missing_search_prevents_draft_and_extra_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            entry, calls = await self.run_candidate(Path(tmp), {}, include_search=False)
            self.assertEqual((entry["outcome"], calls), ("blocked", 0))


if __name__ == "__main__":
    unittest.main()

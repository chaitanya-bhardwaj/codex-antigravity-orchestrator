import asyncio
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import tempfile
import threading
import unittest
from unittest.mock import patch

from duet.config import load_config
from duet.coordinator import run
from duet.state import State, StopRun, atomic_json
from duet.demo import create_demo
from duet.mcp_control import ControlError, MAX_REPORT, RunManager, load_registry
from test_portable import config_for, FIXTURES


class ManagedCoordinatorTests(unittest.IsolatedAsyncioTestCase):
    async def test_managed_run_has_no_stdout_or_signal_side_effects(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(FIXTURES / "python_project", root / "project")
            atomic_json(root / "config.json", config_for(root))
            config = load_config(root / "config.json")
            outcomes = []
            output = io.StringIO()
            with patch.dict(os.environ, {"LOCALAPPDATA": str(root / "cache")}), \
                    patch("duet.coordinator.install_signals") as signals, \
                    contextlib.redirect_stdout(output):
                result = await run(config, root / "run", manage_signals=False,
                                   report_output=None, on_outcome=outcomes.append)
            self.assertEqual(result, 0)
            signals.assert_not_called()
            self.assertEqual(output.getvalue(), "")
            self.assertEqual(outcomes, [{"reason": "catalog_completed", "exit_code": 0}])
            self.assertTrue((root / "run/morning.md").is_file())

    async def test_managed_cancellation_keeps_a_distinct_reason(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(FIXTURES / "python_project", root / "project")
            value = config_for(root)
            value["tasks"] = [value["tasks"][0]]
            value["tasks"][0]["checks"] = [{"name": "slow", "argv": [
                "{python}", "-c", "import time; time.sleep(30)"]}]
            atomic_json(root / "config.json", value)
            config = load_config(root / "config.json")
            outcomes = []
            with patch.dict(os.environ, {"LOCALAPPDATA": str(root / "cache")}):
                task = asyncio.create_task(run(config, root / "run", manage_signals=False,
                                               report_output=None, on_outcome=outcomes.append))
                await asyncio.sleep(0.15)
                task.cancel()
                self.assertEqual(await asyncio.wait_for(task, 5), 1)
            self.assertEqual(outcomes, [{"reason": "cancelled", "exit_code": 1}])
            saved = json.loads((root / "run/state.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["calls"], {"codex": 0, "agy": 0})
            with contextlib.closing(State(root / "run", saved["identity"])):
                pass

    def test_budget_exception_preserves_message_and_machine_reason(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.closing(State(tmp, {})) as state:
            state.reserve("codex", 1)
            with self.assertRaises(StopRun) as error:
                state.reserve("codex", 1)
            self.assertEqual(str(error.exception), "codex call budget exhausted")
            self.assertEqual(error.exception.reason, "budget_exhausted")


class ControlTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.registry = create_demo(self.root / "demo")
        self.manager = RunManager(self.registry, self.root / "storage")
        self.env = patch.dict(os.environ, {"LOCALAPPDATA": str(self.root / "cache")})
        self.env.start()

    async def asyncTearDown(self):
        await self.manager.close()
        self.env.stop()
        self.tmp.cleanup()

    async def prepared(self):
        return await self.manager.prepare("demo")

    async def start(self, prep=None, operation="operation-1"):
        prep = prep or await self.prepared()
        return await self.manager.start(prep["preparation_id"], operation, prep["digest"])

    async def settle(self):
        if self.manager._active:
            await asyncio.wait_for(asyncio.shield(self.manager._active[1]), 10)
        await asyncio.sleep(0)
        if self.manager._settlers:
            await asyncio.gather(*list(self.manager._settlers))

    def error(self, code):
        class Expected:
            def __enter__(inner):
                inner.context = self.assertRaises(ControlError)
                return inner.context.__enter__()

            def __exit__(inner, *args):
                result = inner.context.__exit__(*args)
                self.assertEqual(inner.context.exception.code, code)
                return result
        return Expected()

    async def test_prepare_is_inert_and_confirmed_demo_retains_blocked_outcomes(self):
        self.assertTrue(self.manager.list_investigations()[0]["demo"])
        prep = await self.prepared()
        self.assertEqual(prep["summary"]["efforts"], {"codex": "medium", "agy": "high"})
        self.assertFalse((self.manager.root / "runs").exists())
        with self.error("confirmation_required"):
            await self.manager.start(prep["preparation_id"], "one", "0" * 64)
        result = await self.start(prep)
        self.assertEqual(result["state"], "starting")
        self.assertIsNone(result["calls"])
        self.assertEqual((await self.manager.get_report(result["run_id"]))["availability"], "pending")
        await self.settle()
        status = self.manager.get_run(result["run_id"])
        self.assertEqual(status["state"], "finished")
        self.assertEqual(status["tasks"]["simulated-failure"]["outcome"], "blocked")
        self.assertEqual(status["tasks"]["simulated-success"]["outcome"], "passed")
        self.assertIsNone(status["tokens"])
        self.assertEqual(status["calls"], {"codex": 2, "agy": 1})
        report = await self.manager.get_report(result["run_id"])
        self.assertEqual(report["finality"], "final")
        self.assertIn("blocked", report["text"])

    async def test_operation_replay_conflict_and_busy_launch_once(self):
        release = asyncio.Event()

        async def runner(*args, **kwargs):
            await release.wait()
            kwargs["on_outcome"]({"reason": "catalog_completed", "exit_code": 0})
            return 0

        prep = await self.prepared()
        with patch("duet.mcp_control.run", runner):
            first, second = await asyncio.gather(self.start(prep), self.start(prep))
            self.assertEqual(first["run_id"], second["run_id"])
            self.assertEqual(len(self.manager.data["runs"]), 1)
            with self.error("busy"):
                await self.start(prep, "another")
            with self.error("operation_conflict"):
                await self.manager.start(prep["preparation_id"], "operation-1", "0" * 64)
            release.set()
            await self.settle()
        # Simulated lost response, including restart: same operation stays consumed.
        await self.manager.close()
        self.manager = RunManager(self.registry, self.root / "storage")
        self.assertEqual((await self.start(prep))["run_id"], first["run_id"])

    async def test_changed_source_or_config_requires_new_preparation(self):
        prep = await self.prepared()
        source = self.root / "demo/project/main.py"
        source.write_text("print('changed')\n", encoding="utf-8")
        with self.error("preparation_changed"):
            await self.start(prep)
        prep = await self.prepared()
        config = self.root / "demo/demo.local.json"
        value = json.loads(config.read_text())
        value["limits"]["codex_calls"] = 3
        atomic_json(config, value)
        with self.error("preparation_changed"):
            await self.start(prep)
        self.assertFalse(self.manager.data["operations"])

    async def test_control_request_cancel_before_persistence_consumes_nothing(self):
        prep = await self.prepared()
        entered, release, finished = threading.Event(), threading.Event(), threading.Event()
        original = self.manager._inputs
        def delayed(alias):
            entered.set()
            try:
                if not release.wait(5):
                    raise RuntimeError("Test synchronization timed out")
                return original(alias)
            finally:
                finished.set()
        with patch.object(self.manager, "_inputs", side_effect=delayed):
            request = asyncio.create_task(self.start(prep))
            try:
                self.assertTrue(await asyncio.to_thread(entered.wait, 5))
                request.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await request
                self.assertFalse(self.manager.data["operations"])
                self.assertIsNone(self.manager._active)
            finally:
                release.set()
        # Wait for the cancelled to_thread worker before deleting its fixture.
        self.assertTrue(await asyncio.to_thread(finished.wait, 5))

    async def test_control_request_cancel_after_persistence_registers_exactly_once(self):
        prep = await self.prepared()
        release = asyncio.Event()
        original = self.manager._commit
        async def runner(*args, **kwargs):
            await release.wait()
            kwargs["on_outcome"]({"reason": "catalog_completed", "exit_code": 0})
            return 0
        def consumed(value):
            original(value)
            if any(record["state"] == "starting" for record in value["runs"].values()):
                asyncio.current_task().cancel()
        with patch("duet.mcp_control.run", runner), patch.object(self.manager, "_commit", side_effect=consumed):
            request = asyncio.create_task(self.start(prep))
            with self.assertRaises(asyncio.CancelledError):
                await request
        run_id = self.manager._active[0]
        self.assertEqual((await self.start(prep))["run_id"], run_id)
        release.set()
        await self.settle()
        self.assertEqual(len(self.manager.data["runs"]), 1)

    async def test_rejects_traversal_unknown_alias_and_run_storage_overlap(self):
        for bad in ("../secret", "C:\\secret", "x" * 129, True):
            with self.error("invalid_input"):
                self.manager.get_run(bad)
        with self.error("unknown_run"):
            self.manager.get_run("unknown")
        with self.error("unknown_investigation"):
            await self.manager.prepare("unknown")
        with self.error("invalid_config"):
            RunManager(self.registry, self.root / "demo/project/runs")

    async def test_registry_strict_fields_and_duplicate_aliases(self):
        value = json.loads(self.registry.read_text())
        value["investigations"].append({**value["investigations"][0], "id": "DEMO"})
        atomic_json(self.registry, value)
        with self.error("invalid_config"):
            load_registry(self.registry)
        value["investigations"].pop()
        value["investigations"][0]["command"] = "untrusted"
        atomic_json(self.registry, value)
        with self.error("invalid_config"):
            load_registry(self.registry)

    async def test_cancel_before_execution_is_idempotent_and_releases_slot_after_settlement(self):
        prep = await self.prepared()
        with patch("duet.mcp_control.run") as runner:
            result = await self.start(prep)
            cancelled = await self.manager.cancel(result["run_id"])
            self.assertEqual(cancelled["state"], "cancelling")
            with self.error("busy"):
                await self.start(prep, "two")
            await asyncio.sleep(0)
            await asyncio.sleep(0)
            if self.manager._settlers:
                await asyncio.gather(*list(self.manager._settlers))
            self.assertEqual((await self.manager.cancel(result["run_id"]))["state"], "cancelled")
            runner.assert_not_called()
        self.assertIsNone(self.manager._active)

    async def test_cancel_completion_race_preserves_completed_catalog(self):
        async def runner(*args, **kwargs):
            kwargs["on_outcome"]({"reason": "catalog_completed", "exit_code": 0})
            return 0
        with patch("duet.mcp_control.run", runner):
            result = await self.start()
            await asyncio.sleep(0)  # Coordinator done, settlement not yet run.
            await self.manager.cancel(result["run_id"])
            await self.settle()
        self.assertEqual(self.manager.get_run(result["run_id"])["state"], "finished")

    async def test_cleanup_timeout_retains_slot_and_owner_until_task_really_ends(self):
        started, release = asyncio.Event(), asyncio.Event()

        async def stubborn(*args, **kwargs):
            started.set()
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                await release.wait()
            kwargs["on_outcome"]({"reason": "cancelled", "exit_code": 1})
            return 1

        with patch("duet.mcp_control.run", stubborn):
            result = await self.start()
            await started.wait()
            self.manager.cleanup_timeout = 0.01
            self.assertFalse(await self.manager.close())
            self.assertEqual(self.manager.get_run(result["run_id"])["reason"], "cleanup_timeout")
            with self.error("owner_conflict"):
                RunManager(self.registry, self.manager.root)
            self.assertIsNotNone(self.manager._active)
            release.set()
            await self.settle()
        self.assertEqual(self.manager.get_run(result["run_id"])["state"], "interrupted")
        other = RunManager(self.registry, self.manager.root)
        await other.close()

    async def test_recovery_preserves_consumed_operations_and_unused_preparations(self):
        prep = await self.prepared()
        async def runner(*args, **kwargs):
            kwargs["on_outcome"]({"reason": "catalog_completed", "exit_code": 0})
            return 0
        with patch("duet.mcp_control.run", runner):
            result = await self.start(prep)
            await self.settle()
        self.manager._update(result["run_id"], state="running", reason="")
        unused = await self.prepared()
        await self.manager.close()
        self.manager = RunManager(self.registry, self.manager.root)
        self.assertEqual((await self.start(prep))["reason"], "owner_lost")
        self.assertIn(unused["preparation_id"], self.manager.data["preparations"])
        self.assertIsNone(self.manager._active)

    async def test_corrupt_manifest_fails_closed_preserves_bytes_and_releases_lock(self):
        await self.manager.close()
        path = self.manager.root / "control.json"
        for raw in (b'{"broken"', b'{"schema_version": 42}'):
            path.write_bytes(raw)
            with self.error("corrupt_control_state"):
                RunManager(self.registry, self.manager.root)
            self.assertEqual(path.read_bytes(), raw)
        path.unlink()
        self.manager = RunManager(self.registry, self.manager.root)

    async def report_run(self):
        async def runner(*args, **kwargs):
            kwargs["on_outcome"]({"reason": "catalog_completed", "exit_code": 0})
            return 0
        with patch("duet.mcp_control.run", runner):
            result = await self.start()
            await self.settle()
        path = self.manager._path(result["run_id"], "morning.md")
        path.parent.mkdir(parents=True, exist_ok=True)
        return result["run_id"], path

    async def test_report_pages_are_unicode_safe_immutable_and_evicted_within_quota(self):
        run_id, path = await self.report_run()
        path.write_text("a😀ébc", encoding="utf-8")
        first = await self.manager.get_report(run_id, limit=4)
        self.assertEqual((first["text"], first["next_offset"]), ("a", 1))
        path.write_text("new report", encoding="utf-8")
        second = await self.manager.get_report(run_id, report_version=first["report_version"], offset=1, limit=4)
        self.assertEqual(second["text"], "😀")
        with self.error("invalid_input"):
            await self.manager.get_report(run_id, report_version=first["report_version"], offset=2)
        for i in range(5):
            path.write_text(str(i), encoding="utf-8")
            await self.manager.get_report(run_id)
        self.assertEqual(len(list(path.parent.joinpath("reports").iterdir())), 4)
        with self.error("stale_report"):
            await self.manager.get_report(run_id, report_version=first["report_version"])

    async def test_missing_partial_oversize_and_invalid_reports(self):
        run_id, path = await self.report_run()
        self.assertEqual((await self.manager.get_report(run_id))["availability"], "unavailable")
        self.manager._update(run_id, state="cancelled", reason="user_cancel")
        path.write_text("partial report", encoding="utf-8")
        self.assertEqual((await self.manager.get_report(run_id))["finality"], "partial")
        path.write_bytes(b"x" * (MAX_REPORT + 1))
        with self.error("report_too_large"):
            await self.manager.get_report(run_id)
        path.write_bytes(b"\xff")
        with self.error("report_encoding_error"):
            await self.manager.get_report(run_id)
        for kwargs in ({"offset": True}, {"limit": 3}, {"offset": 1}, {"limit": 32769}):
            with self.error("invalid_input"):
                await self.manager.get_report(run_id, **kwargs)

    async def test_changing_report_retries_three_times(self):
        run_id, path = await self.report_run()
        path.write_text("report", encoding="utf-8")
        real = os.fstat
        count = 0
        def unstable(fd):
            nonlocal count
            count += 1
            value = real(fd)
            from types import SimpleNamespace
            return SimpleNamespace(st_mtime_ns=count, st_size=value.st_size, st_ino=value.st_ino)
        with patch("duet.mcp_control.os.fstat", side_effect=unstable):
            with self.error("report_changing"):
                await self.manager.get_report(run_id)
        self.assertEqual(count, 6)

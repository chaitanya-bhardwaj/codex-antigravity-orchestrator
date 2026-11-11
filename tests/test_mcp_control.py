import asyncio
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from duet.config import load_config
from duet.coordinator import run
from duet.state import State, StopRun, atomic_json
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

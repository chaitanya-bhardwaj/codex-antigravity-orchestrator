"""Real stdio protocol tests using only local checks and simulated agents."""
import asyncio
from contextlib import asynccontextmanager
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

from duet.demo import create_demo
from duet.state import atomic_json


HAS_MCP = importlib.util.find_spec("mcp") is not None


@unittest.skipUnless(HAS_MCP, "Install the optional MCP extra for stdio acceptance tests")
class StdioTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.registry = create_demo(self.root / "demo")
        self.storage = self.root / "storage"

    async def asyncTearDown(self):
        self.tmp.cleanup()

    @asynccontextmanager
    async def client(self, mode="auto"):
        from mcp import Client
        from mcp.client.stdio import StdioServerParameters, stdio_client
        args = ["-B", "-m", "duet.mcp_server", "--registry", str(self.registry),
                "--run-root", str(self.storage)]
        with (self.root / "server.stderr").open("w", encoding="utf-8") as errors:
            transport = stdio_client(StdioServerParameters(command=sys.executable, args=args,
                              cwd=str(Path(__file__).resolve().parents[1]),
                              env={**os.environ, "LOCALAPPDATA": str(self.root / "cache")}), errlog=errors)
            async with Client(transport, mode=mode) as client:
                yield client

    async def call(self, client, name, **arguments):
        result = await asyncio.wait_for(client.call_tool(name, arguments), 8)
        self.assertFalse(result.is_error, str(result))
        return result.structured_content["result"]

    async def start(self, client, operation="demo-run"):
        prep = await self.call(client, "prepare_investigation", investigation_id="demo")
        arguments = {"preparation_id": prep["preparation_id"], "operation_id": operation,
                     "confirmed_digest": prep["digest"]}
        return await self.call(client, "start_investigation", **arguments), arguments

    async def terminal(self, client, run_id):
        # Test-client observation only; production handoffs never poll an agent.
        async with asyncio.timeout(10):
            while True:
                status = await self.call(client, "get_run", run_id=run_id)
                if status["state"] in {"finished", "cancelled", "failed", "interrupted"}:
                    return status
                await asyncio.sleep(0.05)

    async def test_complete_fixture_and_lost_response_replay_over_real_stdio(self):
        async with self.client() as client:
            tools = await client.list_tools()
            self.assertEqual({tool.name for tool in tools.tools}, {
                "list_investigations", "prepare_investigation", "start_investigation",
                "get_run", "get_report", "cancel_run"})
            self.assertTrue((await self.call(client, "list_investigations"))[0]["demo"])
            prep = await self.call(client, "prepare_investigation", investigation_id="demo")
            arguments = {"preparation_id": prep["preparation_id"], "operation_id": "demo-run",
                         "confirmed_digest": prep["digest"]}
            result, competing = await asyncio.gather(
                self.call(client, "start_investigation", **arguments),
                self.call(client, "start_investigation", **arguments))
            self.assertEqual(result["run_id"], competing["run_id"])
            # Discarding the first response must not mean permission to launch again.
            again = await self.call(client, "start_investigation", **arguments)
            self.assertEqual(again["run_id"], result["run_id"])
            status = await self.terminal(client, result["run_id"])
            self.assertEqual(status["state"], "finished")
            self.assertEqual(status["tasks"]["simulated-failure"]["outcome"], "blocked")
            report = await self.call(client, "get_report", run_id=result["run_id"], limit=128)
            self.assertEqual(report["finality"], "final")
            while report["next_offset"] is not None:
                report = await self.call(client, "get_report", run_id=result["run_id"],
                                         report_version=report["report_version"],
                                         offset=report["next_offset"], limit=128)
        saved = json.loads((self.storage / "control.json").read_text())
        self.assertEqual(len(saved["runs"]), 1)
        self.assertNotIn("Traceback", (self.root / "server.stderr").read_text())

    async def test_legacy_initialize_and_strict_argument_rejection(self):
        async with self.client(mode="legacy") as client:
            await self.call(client, "list_investigations")
            for tool, arguments in (
                ("get_run", {"run_id": "../secret"}),
                ("get_run", {"run_id": "unknown", "path": "secret"}),
                ("get_report", {"run_id": "unknown", "offset": True}),
                ("prepare_investigation", {"investigation_id": "not-registered"}),
            ):
                result = await client.call_tool(tool, arguments)
                self.assertTrue(result.is_error)
                self.assertIn("error", result.structured_content)
        self.assertFalse((self.storage / "runs").exists())

    def delayed_config(self):
        marker = self.root / "descendant-marker"
        ready = self.root / "ready"
        # A grandchild would write after cancellation if process-tree ownership leaked.
        child = "import time; from pathlib import Path; time.sleep(1.5); Path(" + repr(str(marker)) + ").write_text('leaked')"
        parent = ("import subprocess,sys,time; from pathlib import Path; "
                  "subprocess.Popen([sys.executable,'-c'," + repr(child) + "]); "
                  "Path(" + repr(str(ready)) + ").write_text('ready'); time.sleep(30)")
        path = self.root / "demo/demo.local.json"
        value = json.loads(path.read_text())
        value["tasks"] = [value["tasks"][0]]
        value["tasks"][0]["checks"] = [{"name": "slow", "argv": ["{python}", "-c", parent]}]
        atomic_json(path, value)
        return marker, ready

    async def wait_ready(self, path):
        async with asyncio.timeout(8):
            while not path.exists():
                await asyncio.sleep(0.02)

    async def test_status_cancel_and_busy_remain_responsive_during_execution(self):
        marker, ready = self.delayed_config()
        async with self.client() as client:
            result, arguments = await self.start(client)
            await self.wait_ready(ready)
            status = await self.call(client, "get_run", run_id=result["run_id"])
            self.assertEqual(status["state"], "running")
            self.assertEqual(status["calls"], {"codex": 0, "agy": 0})
            report = await self.call(client, "get_report", run_id=result["run_id"])
            self.assertEqual(report["availability"], "pending")
            arguments["operation_id"] = "second"
            busy = await client.call_tool("start_investigation", arguments)
            self.assertEqual(busy.structured_content["error"]["code"], "busy")
            await self.call(client, "cancel_run", run_id=result["run_id"])
            status = await self.terminal(client, result["run_id"])
            self.assertEqual((status["state"], status["reason"]), ("cancelled", "user_cancel"))
        await asyncio.sleep(1.6)
        self.assertFalse(marker.exists(), "Cancelled descendant escaped ownership")

    async def test_graceful_stdio_eof_cancels_owned_descendants(self):
        marker, ready = self.delayed_config()
        async with self.client() as client:
            result, _ = await self.start(client)
            await self.wait_ready(ready)
        saved = json.loads((self.storage / "control.json").read_text())
        record = saved["runs"][result["run_id"]]
        self.assertEqual((record["state"], record["reason"]), ("cancelled", "client_disconnect"))
        await asyncio.sleep(1.6)
        self.assertFalse(marker.exists(), "Disconnected descendant escaped ownership")

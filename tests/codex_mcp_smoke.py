"""Optional native Codex-host smoke test. No turn/start or model inference.

Run after installing .[mcp]: python -B tests/codex_mcp_smoke.py
Uses a temporary CODEX_HOME, an ephemeral thread, and simulated agents only.
"""
import asyncio
import json
import os
from pathlib import Path
import shutil
import signal
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from duet.demo import create_demo
from duet.platform import WindowsJob


async def smoke():
    executable = shutil.which("codex")
    if not executable:
        raise RuntimeError("Native Codex CLI is required for this optional smoke check")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        registry = create_demo(root / "demo")
        home = root / "codex-home"
        home.mkdir()
        args = ["-B", "-m", "duet.mcp_server", "--registry", str(registry),
                "--run-root", str(root / "storage")]
        config = ("[mcp_servers.duet]\ncommand = " + json.dumps(sys.executable)
                  + "\nargs = " + json.dumps(args) + "\ncwd = "
                  + json.dumps(str(Path(__file__).resolve().parents[1]))
                  + "\nstartup_timeout_sec = 20\n")
        (home / "config.toml").write_text(config, encoding="utf-8")
        with (root / "host.stderr").open("wb") as errors:
            job = WindowsJob() if os.name == "nt" else None
            argv = [executable, "app-server", "--listen", "stdio://"]
            if job is not None:
                # Native interpreter waits before spawning any host descendants.
                gate = "import os,subprocess,sys; os.read(0,1); raise SystemExit(subprocess.call(sys.argv[1:]))"
                argv = [getattr(sys, "_base_executable", None) or sys.executable, "-I", "-c", gate, *argv]
            process = await asyncio.create_subprocess_exec(
                *argv, cwd=root,
                env={**os.environ, "CODEX_HOME": str(home)},
                stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=errors,
                **({"start_new_session": True} if job is None else {}))
            if job is not None:
                job.assign(process.pid)
                process.stdin.write(b"\n")
                await process.stdin.drain()
            number = 0

            async def send(method, params, request_id=None):
                body = {"jsonrpc": "2.0", "method": method, "params": params}
                if request_id is not None:
                    body["id"] = request_id
                process.stdin.write((json.dumps(body) + "\n").encode())
                await process.stdin.drain()

            async def rpc(method, params):
                nonlocal number
                if method not in {"initialize", "thread/start", "mcpServerStatus/list", "mcpServer/tool/call"}:
                    raise RuntimeError("Smoke test permits no inference methods")
                number += 1
                request_id = number
                await send(method, params, request_id)
                async with asyncio.timeout(30):
                    while True:
                        line = await process.stdout.readline()
                        if not line:
                            raise RuntimeError("Codex host exited before its response")
                        message = json.loads(line)
                        if message.get("id") != request_id:
                            if "id" in message and "method" in message:
                                raise RuntimeError("Unexpected host approval/request; smoke check stops")
                            continue
                        if "error" in message:
                            raise RuntimeError(str(message["error"]))
                        return message["result"]

            try:
                initialized = await rpc("initialize", {"clientInfo": {"name": "duet-offline-smoke", "version": "0.1.0"},
                                                       "capabilities": {"experimentalApi": True}})
                await send("initialized", {})
                thread = await rpc("thread/start", {"cwd": str(root), "ephemeral": True, "approvalPolicy": "never"})
                thread_id = thread["thread"]["id"]
                inventory = await rpc("mcpServerStatus/list", {"threadId": thread_id, "serverName": "duet",
                                                               "detail": "toolsAndAuthOnly"})
                servers = inventory["data"]
                server = next(item for item in servers if item["name"] == "duet")
                if len(server["tools"]) != 6:
                    raise RuntimeError("Codex did not discover all six tools")

                async def call(tool, arguments):
                    result = await rpc("mcpServer/tool/call", {"threadId": thread_id, "server": "duet",
                                                              "tool": tool, "arguments": arguments})
                    if result.get("isError"):
                        raise RuntimeError(str(result))
                    return result["structuredContent"]["result"]

                await call("list_investigations", {})
                prep = await call("prepare_investigation", {"investigation_id": "demo"})
                # Confirmation applies only to the programmatically generated offline fixture.
                run = await call("start_investigation", {"preparation_id": prep["preparation_id"],
                                 "operation_id": "codex-offline-smoke", "confirmed_digest": prep["digest"]})
                async with asyncio.timeout(15):
                    while True:
                        status = await call("get_run", {"run_id": run["run_id"]})
                        if status["state"] in {"finished", "failed", "cancelled", "interrupted"}:
                            break
                        await asyncio.sleep(0.05)
                if status["state"] != "finished" or status["tasks"]["simulated-failure"]["outcome"] != "blocked":
                    raise RuntimeError("Simulated catalog did not preserve its expected outcomes")
                report = await call("get_report", {"run_id": run["run_id"]})
                assert report["finality"] == "final"
                await call("cancel_run", {"run_id": run["run_id"]})
                print(json.dumps({"host": initialized.get("userAgent", "Codex app-server"),
                                  "tools": 6, "catalog": "finished", "blocked_outcome_preserved": True,
                                  "live_model_requests": 0}))
            finally:
                process.stdin.close()
                try:
                    await asyncio.wait_for(process.wait(), 10)
                except TimeoutError:
                    process.kill()
                    await process.wait()
                finally:
                    if job is not None:
                        job.close()
                    else:
                        try:
                            os.killpg(process.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass


if __name__ == "__main__":
    asyncio.run(smoke())

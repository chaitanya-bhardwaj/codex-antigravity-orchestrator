"""Optional local stdio MCP server. No model calls are made by server startup."""
import argparse
import asyncio
from contextlib import asynccontextmanager
import inspect
import sys

from .mcp_control import ControlError, RunManager
from .platform import install_signals


INPUTS = {
    "list_investigations": {},
    "prepare_investigation": {"investigation_id": str},
    "start_investigation": {"preparation_id": str, "operation_id": str, "confirmed_digest": str},
    "get_run": {"run_id": str},
    "get_report": {"run_id": str, "report_version": (str, type(None)), "offset": int, "limit": int},
    "cancel_run": {"run_id": str},
}


def create_server(registry, run_root):
    try:
        import anyio
        from mcp.server import MCPServer
        from mcp.types import CallToolResult, TextContent, ToolAnnotations
    except ImportError as exc:
        raise RuntimeError("Install Duet's MCP extra: python -m pip install '.[mcp]'") from exc

    owner = {}

    def response(result=None, error=None):
        body = {"schema_version": 1}
        body.update({"error": {"code": error.code, "message": str(error)}} if error else {"result": result})
        import json
        return CallToolResult(content=[TextContent(type="text", text=json.dumps(body))],
                              structured_content=body, is_error=error is not None)

    async def strict_inputs(ctx, call_next):
        if ctx.method == "tools/call" and ctx.params:
            fields = INPUTS.get(ctx.params.get("name"))
            args = ctx.params.get("arguments", {})
            if fields is not None:
                if (not isinstance(args, dict) or set(args) - set(fields)
                        or any(type(value) not in (kind if isinstance(kind, tuple) else (kind,))
                               for key, value in args.items() for kind in (fields[key],))):
                    return response(error=ControlError("invalid_input", "Unknown arguments or incorrect JSON value types"))
        return await call_next(ctx)

    @asynccontextmanager
    async def lifespan(server):
        manager = RunManager(registry, run_root)
        owner["manager"] = manager
        try:
            yield manager
        finally:
            # MCP's anyio lifespan may be unwinding a cancelled transport scope.
            with anyio.CancelScope(shield=True):
                clean = await manager.close()
                if not clean:
                    print("Duet cleanup timed out; owned run is interrupted", file=sys.stderr)

    server = MCPServer("Duet", version="0.1.0", lifespan=lifespan, middleware=[strict_inputs],
                       instructions="Registered investigations only. Show the prepared summary and obtain explicit user consent before starting. Closing the connection stops owned work.")

    async def invoke(name, *args, **kwargs):
        try:
            manager = owner.get("manager")
            if manager is None:
                raise ControlError("shutdown_in_progress", "Server is not active")
            result = getattr(manager, name)(*args, **kwargs)
            if inspect.isawaitable(result):
                result = await result
            return response(result=result)
        except ControlError as exc:
            return response(error=exc)
        except (OSError, ValueError):
            return response(error=ControlError("execution_error", "Operation failed; inspect private run evidence"))

    read_only = ToolAnnotations(read_only_hint=True, destructive_hint=False, open_world_hint=False)
    side_effect = ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=False)

    @server.tool(annotations=read_only, structured_output=False)
    async def list_investigations() -> CallToolResult:
        """List trusted registered investigations, labelled simulated or live. No model calls."""
        return await invoke("list_investigations")

    @server.tool(annotations=side_effect, structured_output=False)
    async def prepare_investigation(investigation_id: str) -> CallToolResult:
        """Prepare exact scope, checks, models, and call limits for user review. No model calls."""
        return await invoke("prepare", investigation_id)

    @server.tool(annotations=side_effect, structured_output=False)
    async def start_investigation(preparation_id: str, operation_id: str, confirmed_digest: str) -> CallToolResult:
        """Start only after the user confirms the displayed summary. May spend registered live-agent calls. Reuse operation_id only for the same request."""
        return await invoke("start", preparation_id, operation_id, confirmed_digest)

    @server.tool(annotations=read_only, structured_output=False)
    async def get_run(run_id: str) -> CallToolResult:
        """Read recorded progress and task outcomes. Finished catalog is not whole-project correctness."""
        return await invoke("get_run", run_id)

    @server.tool(annotations=side_effect, structured_output=False)
    async def get_report(run_id: str, report_version: str | None = None,
                         offset: int = 0, limit: int = 32768) -> CallToolResult:
        """Read a bounded versioned report snapshot. Continue with its version and next_offset. No model calls."""
        return await invoke("get_report", run_id, report_version=report_version, offset=offset, limit=limit)

    @server.tool(annotations=side_effect, structured_output=False)
    async def cancel_run(run_id: str) -> CallToolResult:
        """Request owned-run cleanup. Cancelling means requested; cancelled means cleanup completed."""
        return await invoke("cancel", run_id)

    return server


async def serve(registry, run_root):
    server = create_server(registry, run_root)
    restore = install_signals(asyncio.get_running_loop(), asyncio.current_task())
    try:
        await server.run_stdio_async()
    except asyncio.CancelledError:
        pass
    finally:
        restore()


def main():
    parser = argparse.ArgumentParser(description="Duet local investigation MCP server")
    parser.add_argument("--registry", required=True)
    parser.add_argument("--run-root", required=True)
    args = parser.parse_args()
    try:
        asyncio.run(serve(args.registry, args.run_root))
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Duet server: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

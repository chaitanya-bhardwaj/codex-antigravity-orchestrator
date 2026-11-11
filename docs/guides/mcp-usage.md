# MCP Usage

Status: planned first delivery; commands are a proposed interface until implementation
and client verification pass. The current repository does not yet contain an MCP server.

## Intended Setup

Install Duet with its optional MCP dependency, create a private registry of trusted
investigations and register a local stdio server in Codex. The implemented release
will publish an exact tested installation command and client configuration. Do not
install unrelated packages based on an assumed executable name.

The proposed launch is:

```text
python -m duet.mcp_server --registry <private-registry.json> --run-root <private-dir>
```

It is shown for interface review and is not runnable yet.

## Intended Chat Journey

Ask Codex to list Duet investigations. Select the simulated demo first. Ask it to
prepare the investigation and show scope, checks, model identities and call limits.
Confirm that summary explicitly, then start. Ask for status, report or cancellation
when needed. Status/report calls do not ask another model to inspect progress.

One investigation runs at a time initially. Repeating the same start operation must
return the same run. A different start while active returns busy. Cancelling requests
cleanup; terminal cancellation is reported only after cleanup completes.

## Closing the Chat

In the bootstrap, normal disconnect requests cancellation and preserves available
progress. Independent background execution is a later feature. Abrupt process death
may leave interrupted work or no final report. Inspect saved state before any retry.

See [tool contract](../../specs/002-mcp-bootstrap/contracts/mcp-tools.md),
[specification](../../specs/002-mcp-bootstrap/spec.md) and
[verification guide](../../specs/002-mcp-bootstrap/quickstart.md).

# MCP Bootstrap Validation Guide

Proposed guide. The server module, fixture registry and MCP tests do not exist yet.
Do not treat the launch below as available until implementation passes its checks.

## Prerequisites

Native Python 3.11+, Git for tracked fixtures, optional MCP dependency and a disposable
private run directory. Deterministic fake-agent examples require no model accounts.
A real Codex client connection is a separate host smoke check after SDK tests.

## Proposed Automated Commands

From repository root after implementation:

```text
python -B -m unittest discover -s tests -p test_mcp_control.py -v
python -B -m unittest discover -s tests -p test_mcp_stdio.py -v
python -B -m unittest discover -s tests -v
```

Use the SDK client to spawn the proposed stdio launch, list tools and run the journey.
Assertions must inspect protocol framing and actual child effects, not only manager mocks.

## Journey

1. Start the server with a fixture registry outside source input and an empty run root.
2. List investigations. Verify the demo is labelled simulated.
3. Prepare demo. Verify summary shows scope, checks, fake-agent identity and limits;
   no fake or real agent process has started yet.
4. Show the summary and obtain explicit confirmation, then start with a stable operation ID.
5. While the delayed fixture runs, inspect status on the same client connection.
6. Replay start with the same operation. Verify the same run ID and unchanged launch count.
7. Start a different operation. Verify busy and no extra subprocess/model call.
8. Read report before it exists, then after completion. Verify pending/final states and
   retained blocked outcomes. Read multiple chunks and reconstruct non-ASCII text.
9. Cancel a second fixture with delayed descendants. Verify requested then terminal
   cancellation and no descendant marker after the cleanup boundary.
10. Disconnect the client during another run. Verify shutdown cleanup. Reopen a server
    and inspect retained records; verify no old operation auto-relaunches.

## Required Negative Cases

Changed configuration/source identity after prepare, unknown IDs, traversal strings,
oversize reads, malformed manifests, report missing after interruption, two concurrent
server instances, start response loss, cancel/normal-completion race and EOF during
starting. Check that coordinator report printing never appears in protocol stdout.

## Host Setup Documentation

After a valid server launch is implemented, document Codex's current local stdio
registration command using the actual installed CLI help and official docs. Avoid
inventing a runnable install command now. Confirm registered tools appear, run the
simulated example and remove the test registration if it was temporary.

## Evidence

Save platform/runtime versions, commands, protocol errors, run IDs and sanitized
outcomes in private logs. Preserve existing newline failure separately. A configured
Windows/Linux CI matrix is not proof of native success. Forced host kill remains an
interruption limitation; do not represent it as graceful cancellation evidence.

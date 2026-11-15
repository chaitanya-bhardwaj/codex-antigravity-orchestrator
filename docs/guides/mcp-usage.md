# MCP Setup and Usage

Duet exposes registered investigations to a local MCP client. This first version
runs existing checks and agent reviews. Project building, embedded planning,
parallel builders and a reconnectable service are later milestones. Native Windows
SDK and Codex host checks passed; native Windows/Linux CI also passed. See
[validation](../validation.md) for exact evidence and limitations.

Delivery target: installable package plus expanded project-building MCP controls,
with no standalone app. The checkout commands below are the current development
setup, not published-package installation instructions. A verified installed
build/review journey is still required by the [release gates](../delivery-roadmap.md).

## Install Once Per Checkout

Open a terminal in the Duet repository. Python 3.11+ is required. In PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[mcp]"
```

This creates a private Python environment and installs the checkout with the
official MCP SDK pinned to 2.3.0. On Linux, use `.venv/bin/python` instead.
Installation downloads dependencies. The original CLI needs no MCP dependency.
If an environment created by another tool has no pip, use its Python with
`-m ensurepip --upgrade` first.

## Create the Offline Demo

From the same terminal:

```powershell
.venv\Scripts\python.exe -m duet.demo --directory .duet-local\mcp-demo
```

The destination must be new; existing directories are never replaced. This creates
a tiny project, a private config and `registry.local.json`. Both agents are Python
simulations. No model accounts or paid calls are used. One check deliberately fails
so you can see a blocked result followed by another task.

## Connect Codex

From the repository root in PowerShell:

```powershell
$duetPython = (Resolve-Path .venv\Scripts\python.exe).Path
$duetRegistry = (Resolve-Path .duet-local\mcp-demo\registry.local.json).Path
$duetStorage = Join-Path (Split-Path $duetRegistry) 'storage'
codex mcp add duet -- $duetPython -B -m duet.mcp_server --registry $duetRegistry --run-root $duetStorage
codex mcp list
```

This saves a launch command in your local Codex configuration; it does not start
an investigation. Start a new Codex session after registration. The terminal UI's
`/mcp` shows server availability. Use normal chat for Duet operations. No
Duet-specific slash commands are required. See the
[official Codex MCP documentation](https://learn.chatgpt.com/docs/extend/mcp?surface=cli).

For another client, use the same absolute executable and argument list as a local
stdio server. Configure a command and arguments, not a URL or shell string:

```text
<environment-python> -B -m duet.mcp_server --registry <absolute-registry> --run-root <absolute-storage>
```

Codex app-server 0.167.0-alpha.3.2 was exercised by the automated host smoke check.
The desktop chat UI and other client applications were not separately tested.
The smoke check uses an isolated temporary Codex configuration; it makes no
permanent changes to your account.

## Try It in Chat

1. Ask: "List the investigations available through Duet."
2. Ask: "Prepare the demo and show its scope, checks, agents and call limits."
3. Read the summary. If it matches, say: "I approve this simulated investigation. Start it."
4. Ask for its status, then its report.
5. To stop active work, ask to cancel the run, then check status to confirm cleanup.

The client starts with a preparation ID, its confirmed digest and a stable operation
ID. Repeating the same operation returns the same run. Changed source, tools or
configuration require fresh preparation. The digest represents a trusted local
client's approval; it is not independent proof of human identity.

Only one investigation runs per storage root; another start returns `busy`.
`cancelling` means cleanup was requested; `cancelled` means it completed. `finished`
means catalog execution finished, which may include blocked tasks. It does not
establish whole-project correctness. Token totals are explicitly unavailable;
call reservations and task outcomes come from checkpoints. Status and report
requests make no extra agent calls.

Reports are untrusted evidence. Continuation uses the returned version and next
UTF-8 byte offset. At most four snapshots, each at most 1 MiB, are retained per run.
Larger reports return an explicit error.

## Live Investigations

Create a private registry with a reviewed existing Duet configuration:

```json
{
  "version": 1,
  "investigations": [{
    "id": "my-checks",
    "description": "Checks for my trusted local project",
    "config": "checks.local.json",
    "demo": false
  }]
}
```

Paths resolve relative to the registry. Storage must stay outside project and
toolchain inputs. Registered commands are trusted operator input. MCP tools do not
accept arbitrary commands or file paths. Live configs require the selected
agent CLIs and can spend configured call allowances after confirmation. Inspect
scope, execution policy, models, efforts and limits before agreeing. Copied sources
and agent read-only/plan settings are not an OS sandbox. Read the
[prototype quickstart](prototype-quickstart.md) before live work.

Keep registry, configuration and storage private and outside version control.
This is a local single-user server without remote hosting or multi-user auth.

## Closing, Recovery and Removal

Normal connection closure stops owned work and preserves available evidence. The
server allows ten seconds for cleanup. If the task is still running, it records
`interrupted` and retains ownership until the task ends or the process exits.
Clients may force-kill sooner. Abrupt death cannot guarantee cleanup, especially
on POSIX, or a final report.

On restart, abandoned executions become `interrupted`. Old start operations stay
consumed and never relaunch automatically. Unused preparations require fresh
identity checks. Inspect evidence before the explicit legacy CLI recovery workflow;
this MCP version has no resume tool. Independent execution after chat closure is
later work.

To remove the Codex registration:

```powershell
codex mcp remove duet
```

For startup problems, check the absolute executable, installed extra, registry and
storage scope. A second server using the same storage is rejected. Diagnostics use
stderr; stdout belongs to the protocol. See the
[tool contract](../../specs/002-mcp-bootstrap/contracts/mcp-tools.md) and
[validation guide](../../specs/002-mcp-bootstrap/quickstart.md).

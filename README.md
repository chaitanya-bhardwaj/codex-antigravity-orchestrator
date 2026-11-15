# Duet: Codex + Antigravity Coordinator

A standalone, event-driven coordinator for local project investigations. Antigravity performs
bounded investigation work; Codex reviews the evidence and decides the next step. The coordinator
runs predefined checks, saves progress and moves through a project catalog without asking for
permission at every transition. It does not use `criu-agy`.

## Status

Delivery target: an installable Python package and local MCP server for bounded
project building, with Codex planning/review and Antigravity implementation. No
standalone app or frontend is planned. Repository guides are required; a separate
docs website is optional. See the [release gates](docs/delivery-roadmap.md).
The package is configured locally but is not yet published. The MCP server currently
exposes investigations only; the actual build/review/correction loop and its MCP
controls remain unfinished. Installation alone does not establish build capability.

The documentation baseline for the general-purpose Duet product is in the
[documentation hub](docs/README.md). It includes the [PRD](docs/product/prd.md),
[architecture](docs/design/architecture.md), [roadmap](docs/delivery-roadmap.md)
and [first MCP specification](specs/002-mcp-bootstrap/spec.md). Local MCP access is
implemented for registered investigations. Follow the [MCP setup guide](docs/guides/mcp-usage.md)
to try the offline demo. A [planning prototype](specs/001-project-planning/quickstart.md)
also supports saved drafts and exact plan approvals with a simulated demonstration.
The Codex planning adapter now requires a zero-tools preflight before a confirmed
generation can spend an agent call. One Windows live-account planning trial passed;
project building remains unfinished. See the planning quickstart for scope and limits.
The existing investigation CLI is also available and is documented below.

Execution contracts now support exact-plan preparation, scoped permission decisions,
shared call accounting and uncertain-attempt reconciliation. The
[offline execution demo](specs/003-execution-contracts/quickstart.md) uses deterministic
fixtures only; it does not invoke Antigravity or build a project.

The [workspace demo](specs/004-task-workspaces/quickstart.md) now uses actual Git:
two separate task copies, an exact unreviewed candidate, evidence-based recovery and
confirmed clean-copy removal with retained history. It needs Python and Git, without
agent accounts, MCP or a runtime Spec Kit installation. These are workspace controls;
real building, review, acceptance and integration remain later work.

See the [visual guide](docs/design/visuals/README.md) for current architecture,
planned project-building flows and editable Excalidraw interaction wireframes.

The Linux prototype has passed offline tests, two supervised CLI handoff trials, real Pixi
compiler smoke checks, and a datetime-fortran package build/test with both compilers. That is
not a production reliability claim or evidence of overnight discovery performance.

Native Windows MCP and legacy verification, including the Codex host smoke check,
is recorded in [validation](docs/validation.md). The native Windows/Linux GitHub
Actions matrix also passed on Python 3.11 and 3.13. No WSL is required or intended.

## Shared Core, Project Profiles

- `duet/coordinator.py`: queue, review loop, evidence gates, resume and reporting.
- `duet/agents.py`: independent Codex and Antigravity CLI adapters.
- `duet/process.py` and `duet/platform.py`: event-driven subprocesses, cleanup and OS handling.
- `duet/profiles.py`: general checks and the current LFortran workflow.
- `profiles/`: example configuration for different use cases.

Use profiles for different projects, not permanent divergent branches. Use ordinary feature
branches for changes to the shared code. There is no arbitrary plugin loader or model-generated
shell execution. A new domain can start with the general checks profile, then add a small,
reviewed built-in profile only if its evidence rules genuinely differ.

## Prerequisites

Python 3.11+, Git for Git checkouts, and separately authenticated native Codex and Antigravity
CLIs for live investigations. The original CLI needs no third-party Python packages;
MCP access needs the optional MCP extra. The offline demo needs no agent accounts.
Existing CLI authentication is reused by
the CLI processes only. No login files or credentials belong in this repository.

The LFortran profile also needs an existing Pixi LLVM 11 build and its reference compiler.
All compiler commands go through that checkout's `pixi run -e llvm11` environment. Missing
dependencies are blockers, not permission to install global replacements.

## Start Locally

From a checkout:

```bash
python3 -B -m unittest discover -s tests -v > tests.log 2>&1
```

For our Linux LFortran workflow, set paths on your machine, then run:

```bash
export LFORTRAN_ROOT=/path/to/pinned/lfortran
export PACKAGE_ROOT=/path/to/package/checkouts
python3 -B -m duet config.example.json --run-dir /path/to/private/runs/first
```

For general project checks, copy `profiles/checks.example.json` to an ignored `*.local.json`
file. Set `PROJECT_ROOT`, the correct issue repository, and the exact check argv arrays.
Arguments are not shell scripts. `{python}`, `{source}` and `{workspace}` are supported
placeholders. Commands run in a copied source tree, not the original checkout. Check programs
must still be trusted: a copy is not an OS security boundary.

The examples default to `gpt-6.1-sol` at medium effort and `gemini-3.8-flash-high` at high effort.
Models can be changed explicitly in configuration; there is no silent fallback. The initial
two-call budget for each model is intentionally small and is not enough for a deep overnight
investigation. Raise explicit budgets in a new configuration after inspecting a supervised run.

Keep run directories outside source/toolchain inputs. Private runs, local configuration, logs
and credentials must not be committed, even when the GitHub repository is private. Nothing is
uploaded automatically. The machine must stay awake and connected; keep the terminal open or
use your normal terminal/session manager. Setup does not launch an overnight run.

## Native Windows

Run from PowerShell with a native Python installation:

```powershell
python -B -m unittest discover -s tests -v *> tests.log
$env:PROJECT_ROOT = 'C:\Projects\your-project'
python -B -m duet profiles\checks.local.json --run-dir C:\DuetRuns\first
```

Use the same general checks profile for both operating systems. For LFortran, start from
`profiles/lfortran.windows.example.json`, fill in native CLI paths, and provide a working
native Pixi compiler environment. No WSL paths or commands are supported. This profile's
CMake/Ninja and compiler layout still need validation on the target Windows installation.
Do not interpret the presence of an example as proof of Windows compatibility.

On Windows, CLI/check commands must start with an actual `.exe` or `.com`. If installation
provides only `codex.cmd`, configure the native binary, or an argv prefix such as
`["C:/Program Files/nodejs/node.exe", "C:/path/to/codex.js"]`. Batch and PowerShell wrappers
are rejected instead of interpolating prompts through a shell. Long command lines fail with
an explicit bound rather than being silently truncated.

Windows subprocesses use a stdin-gated launcher: the parent first assigns it to a Job Object,
then allows it to start the real command. Job closure terminates descendants, with active-process
and optional memory caps. POSIX uses process groups. Neither implementation polls for completion.
Windows Job Objects are process containment, **not filesystem or network isolation**.

## Handoffs And Recovery

Subprocess exits and pipe events trigger the next stage immediately through asyncio. Deadlines
are safety cutoffs, not timers that ask agents whether another task has finished. There is no
recurring automation, polling daemon, tmux dependency, or cross-chat messaging requirement.

Completed, duplicate and blocked tasks automatically advance to the next configured task.
Catalog exhaustion, authentication failure, invalid agent replies, changed tool identities,
or exhausted global budgets stop with a report. One build/agent action runs at a time.

Progress uses atomic JSON checkpoints and OS file locks. The same command resumes unchanged
inputs without repeating completed actions or validated agent replies. Calls are reserved
before launch, so crashes do not grant free retries. An interrupted action with no committed
result is blocked instead of blindly repeating expensive work. A failed/interrupted agent
attempt without a validated reply stops for inspection rather than silently spending again.
Config, engine, source, tool and platform identity changes require a fresh run directory.
An explicit model request to rerun checks, a package, or a probe performs fresh execution.
Resuming the same completed attempt still reuses its saved result. The latest relevant check
result controls passing status; an older pass cannot override a later failure.

Ctrl+C and normal supported termination signals cancel the current process tree and write a
partial report. Abrupt power loss, SIGKILL or disk failure cannot guarantee a final report,
although prior committed checkpoints may remain usable. Windows console-close/shutdown
behaviour still needs target-machine validation.

`morning.md` is the consolidated report, with raw logs and local drafts nearby. This does not
wake the original desktop chat or send a scheduled morning notification. Open the report in
the morning. No new issues are guaranteed, and passing checks do not prove absence of bugs.

## Evidence And Security Boundaries

The LFortran profile requires successful reference package tests, a real package failure,
a reduced differential probe, a language-validity explanation, a symptom-based issue/PR
search and a fresh matching reproduction before retaining a candidate draft. General checks
require a repeatable configured-check failure and review/search evidence, but produce only
local investigation drafts, not claims of a standards-conforming compiler bug.

GitHub searches are GET-only, include open and closed issues/PRs, and return up to ten matches.
Public search is enabled by default for LFortran and disabled for generic checks. Set profile
`"search": "public"` only when sending symptom queries to GitHub is appropriate for that project.
They use the public unauthenticated API and may be rate-limited. Missing matches are not proof
of newness. Human validity, duplicate and current-revision review is required before posting.

Source snapshots use Git-tracked files when available, avoiding untracked build products and
logs. Symlinks, recognized junctions, special files and unsafe portable paths are rejected.
Snapshots are limited to 20,000 files / 100 MB. Source ranges, prompts and subprocess output
are bounded. Evidence is saved separately from model summaries.
Compiler modes use separate working directories and package source copies to prevent generated
modules or source-side build artifacts from contaminating comparisons. Fresh failure confirmation
compares stderr as well as stdout and exit status. Path-dependent diagnostics can therefore
require manual follow-up rather than being accepted as an exact repeat.

Execution policies are explicit and never silently substituted:

- `bubblewrap`: Linux LFortran actions only. Networkless execution, empty home, sanitized
  environment, read-only toolchain/system mounts and writable attempt scratch. Isolation
  failure blocks the task. POSIX guest processes have CPU, address-space and file-size limits.
- `trusted-host`: native project execution on either OS with sanitized environment and copied
  sources, **without filesystem or network isolation**. Use only trusted projects and commands.
  Windows has Job Object process/memory containment; generic POSIX checks do not currently
  have an aggregate memory quota. No platform has an aggregate scratch-disk quota here.

Authenticated model CLIs still access their own login/configuration locations. Codex read-only
mode, Antigravity plan mode, and the no-tools prompt are **not a hardened OS security boundary**.
The coordinator has no posting/commit/push actions, but it cannot prove an authenticated CLI
will never disobey its prompt. Avoid malicious repositories and unrestricted publishing tools.
For adversarial or fully unattended untrusted code, use a separate constrained VM/account.

## Research

Reviewed [Codex non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode),
[orchestmux](https://github.com/layl-labs/orchestmux), and the archived
[harness](https://github.com/twaldin/harness). A
[Reddit discussion](https://www.reddit.com/r/codex/comments/1ututgb/56_sol_polls_subagents_too_quickly_and_thats/)
also described polling overhead, but is not a benchmark. This implementation uses direct
process events instead of importing a larger orchestration framework. No third-party source
was copied. Native Windows design follows Microsoft's
[Job Object documentation](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects).

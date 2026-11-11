# Current Prototype Quickstart

Available today: configured local investigations through the Python CLI. MCP and
project-building commands elsewhere in these docs are planned and cannot be run yet.

## Requirements

Python 3.11+, Git, and separately authenticated native Codex and Antigravity CLIs for
live investigations. The offline tests use simulated agents and need no live calls.
LFortran investigations additionally require the selected native compiler/Pixi setup.
Use trusted projects. Source copies are not an OS sandbox.

## Verify the Checkout

Open a terminal in the repository root and run:

```text
python -B -m unittest discover -s tests -v
```

On systems where Python is named python3, use that executable. The documented local
Windows Python 3.14 baseline has one newline assertion failure and one POSIX skip.
See [troubleshooting](troubleshooting.md). Running this offline suite does not start
a live investigation.

## Configure a Generic Investigation

Copy profiles/checks.example.json to an ignored local configuration. Set PROJECT_ROOT
to the project directory, fill the explicit repository identifier and configure exact
check argv arrays. Models and call limits must be reviewed before launch. Never paste
credentials into the configuration. Keep the run directory outside source/toolchain inputs.

PowerShell example, after filling profiles/checks.local.json:

```powershell
$env:PROJECT_ROOT = 'C:\Projects\your-project'
python -B -m duet profiles\checks.local.json --run-dir C:\DuetRuns\first
```

The terminal starts the investigation and must stay open. Closing the future bootstrap
MCP chat will similarly request run shutdown. The current CLI writes morning.md in
the run directory, with evidence and agent outputs nearby. Inspect that local report.
Do not publish it without checking private source, paths and model content.

## Resume Carefully

Repeat the same command for unchanged inputs. Saved completed results can be reused.
Changed configuration, source, engine or tool identity requires a new run directory.
Uncertain agent attempts stop for inspection rather than silently spending again.
Do not delete a checkpoint to bypass that protection.

## LFortran

Use the repository README, config.example.json and profiles/lfortran.windows.example.json
for the compiler workflow. Native environment validation is separate from the generic
checks profile. Missing compiler infrastructure is a blocker, not permission for a
silent toolchain replacement. The original code is also preserved in the separate
lfortran-issue-finder repository.

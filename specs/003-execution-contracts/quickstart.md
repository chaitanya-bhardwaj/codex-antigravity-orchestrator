# Execution Contracts Validation Guide

**Status**: Proposed validation steps. Execution commands and test modules below
will be added during implementation; they are not runnable capabilities today.
No live model allowance is needed or authorized.

## Prerequisites

Use the repository's existing Python environment and Git. No Codex/Antigravity
login, MCP installation or Spec Kit runtime is required for these scenarios.
Store all demo/evidence files in ignored private directories outside sample project
inputs. Do not point a fixture at a real project. See the
[control contract](contracts/execution-cli.md) for request format and
[data model](data-model.md) for transitions/limits.

## Implementation acceptance journey

1. Create a disposable project and use an injected planning lead to save/approve
   a plan with two independent tasks and a third dependent task. Give the session
   a small known call allowance; record planning consumption before execution.
2. preview a default execution manifest, inspect the upgrade notice and exact
   permission summary, then prepare using its displayed digest. Reopen and verify
   task IDs, approval identity and cumulative usage. No target content may change.
3. request an edit-plus-install action under basic approvals. Confirm it stays
   pending without a reservation; deny it, then verify no executor ran. Create a
   distinct action and grant its exact pending request once.
4. Through the injected fixture dispatcher, compete two eligible actions for one
   remaining call. Exactly one reserves; replay it without another reservation.
   Show a deny override cannot be bypassed by all-approved mode.
5. Interrupt after reservation. Reopen, show uncertainty without relaunch, reconcile
   matching private evidence, and preserve conflict if evidence does not match.
   Explicit retry names the old attempt, acknowledges unknown effects and consumes
   a distinct available call. Active owners cannot be retried.
6. Supply fixture-only review/check evidence: rejection increments once, reaches
   the configured threshold and asks/blocks according to mode. Simulated acceptance
   unblocks its dependent task. Independently eligible work remains visible.
7. Change plan/source/settings. Old grants and run authority must block new work;
   stale replies stay evidence and cannot overwrite newer outcomes.
8. Confirm missing required executor/isolation prevents all real dispatch. No public
   control can accept a task, start a shell command or claim a completed project.

## Planned commands after implementation

```powershell
python -B -m unittest discover -s tests -p "test_execution*.py" -v
python -B -m unittest discover -s tests -v
python -m duet.execution demo --input .duet-local/execution-demo-request.json
```

The proposed request file contains exactly:

```json
{
  "operation_id": "execution-demo-1",
  "destination": ".duet-local/execution-demo"
}
```

Run from the repository root so the relative destination resolves there. Do not
pass --session or expected_state_version to demo. It creates a fresh sample-project/
and sibling session/, bootstraps its fixture session at state_version=0, and uses
actual returned versions thereafter. It must label simulated calls and refuse an
existing destination, including one from a partially failed run. Repeating the
bootstrap is not a session replay. No arbitrary executables, imports, live account
settings or commands are accepted. These examples remain proposed until implemented
and tested; the implementation checkpoint must record the actual result.

## Required proof before completion

- Existing schema-1 planning journeys and approvals still pass; schema-2 upgrade
  preserves counters/IDs/evidence and fails safely on backup/storage errors.
- Cross-process contention includes planning versus execution and separate runs,
  not only two tasks in one test process. A second prepared run gains no allowance.
- Fault injection covers before/after reservation, acknowledgement, evidence save
  and attachment; late terminal evidence never changes accepted state.
- Native Windows/Linux CI verifies the full suite; skips and unverified real
  executors stay explicit. Build/install a wheel without optional MCP/Spec Kit and
  inspect the execution CLI help and offline demo.
- Record actual results and FR/SC coverage, update milestone architecture diagrams
  if behavior changes, and keep private run artifacts out of Git. Wireframes wait
  for relevant interaction work; final visual polish belongs to the release stage.

# Implementation Plan: Execution Contracts

**Branch**: `main` | **Date**: 2026-11-12 | **Spec**: [spec.md](spec.md)
**Status**: Implemented execution-contract design; native verification tracked in tasks.md. No real builder registered.
**Input**: spec003 execution authority, shared allowances and attempt recovery.

## Summary

Add a local execution service alongside planning, using the same authoritative
session snapshot and short transaction lock. Action approval consumption, attempt
creation and call reservation must commit together. Explicitly upgrade to schema 2
when execution is prepared; preserve planning content identities and consumed calls.

Expose preparation, inspection and permission decisions through structured local
controls. Real executors remain unavailable. Injected deterministic executors and a
built-in offline demonstration prove dispatch/recovery without agent processes or
target edits. This service can later serve MCP and independent runtime controls.

## Technical Context

**Language/Version**: Existing Python 3.11+ package.
**Primary Dependencies**: Standard library; existing FileLock, atomic_json and
canonical digest/validation helpers. Optional MCP remains unrelated.
**Storage**: Private session/state.json; schema-1 read compatibility and explicit
schema-2 upgrade. Bounded private evidence outside target inputs.
**Testing**: unittest, temporary projects, deterministic executors, separate-process
contention, injected write failures, CLI and packaging journeys.
**Target Platform**: Native Windows/Linux Python 3.11/3.13 CI; no native capability
claim until the new implementation is tested there.
**Project Type**: Local shared library/service and JSON CLI.
**Performance Goals**: No executor wait or user-input wait under session.lock; no
model polling. Correctness under contention is the gate, not throughput.
**Constraints**: No real calls, target edits, installations, publication, scheduling,
worktrees, accepted commits or operating-system isolation implementation here.
**Scale/Scope**: Multiple recorded runs in one bounded trusted-local session; one
active attempt per task. Contending requests may share budgets, without a scheduler.

## Constitution Check

Pre-research and post-design gates pass for this bounded proposal:

| Principle | Treatment |
| --- | --- |
| Shared core and roles | Shared planning/execution authority; Codex lead, Antigravity builder; no alternative lead |
| Approved scope | Exact approval/context/settings checked; execution manifest confirmation supplements plan approval |
| Explicit permissions | Deny wins, all action categories required, unsupported isolation blocks |
| Controlled integration | Real writes, worktree acceptance and Git integration remain unavailable |
| Durable recovery | Durable reservation, owner locks, evidence identity and explicit uncertainty |
| Honest usage | Session-wide counters, no reset/refund, unknown telemetry explicit |
| Verified completion | Simulation labeled; no public acceptance shortcut or completed-project claim |
| Platforms/privacy | Native matrix required; private data ignored; no runtime Spec Kit dependency |

Independent supervision, scheduling and completion remain later milestones. No
constitution exception is required.

## Project Structure

### Documentation (this feature)

```text
specs/003-execution-contracts/
  spec.md
  checklists/requirements.md
  plan.md
  research.md
  data-model.md
  contracts/execution-cli.md
  quickstart.md
```

Implementation tasks and current verification status are in [tasks.md](tasks.md).

### Source Code (proposed)

```text
duet/
  execution/
    __init__.py
    __main__.py       # JSON controls; no arbitrary executor loader
    models.py         # runs, actions, attempts, transitions
    policy.py         # complete authority decision
    service.py        # lifecycle and transaction orchestration
    fixtures.py       # bounded simulated demonstration
  session.py          # shared replay and allowance helpers
  planning/
    store.py          # common versioned session validation/upgrade
    service.py        # shared accounting/reporting integration
tests/
  test_execution.py
  test_execution_cli.py
  fixtures/execution/ # data only
```

**Structure Decision**: Retain one Store/session.lock, initially in planning/store.py.
Extract only common replay/accounting helpers; preserve legacy investigation State.

## Implementation Sequence and Validation Gates

1. Implement schema upgrade/shared accounting. Verify existing sessions, backups,
   approval digest preservation and interleaved planning/execution reservations.
2. Implement pure typed-action policy and complete-category evaluation.
3. Add run preparation, exact manifest confirmation and permission decisions.
4. Add internal fixture dispatch, ownership, evidence validation and reconciliation.
5. Add eligibility, rejection thresholds, status projection and offline CLI/demo.
6. Run targeted/full offline suites, wheel smoke and native matrix. Update evidence
   and coverage before marking tasks complete.

Review race windows, downgrade behavior, allowance conservation and the distinction
between policy eligibility and actual executability. No live experiment authorized.

## Complexity Tracking

No constitution violations. The single versioned snapshot avoids cross-file authority
transactions. Reassess storage before independent supervision or larger histories.

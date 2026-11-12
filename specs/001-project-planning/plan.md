# Implementation Plan: Project Intake and Approved Planning

**Branch**: `main` | **Date**: 2026-11-11 | **Spec**: [spec.md](spec.md)
**Input**: Clarified specification and constitution 1.0.1.
**Status**: Planning prototype complete; Windows/Linux automated checks and one Windows live-account planning trial passed.

## Summary

Add a planning-only service with a separate command entry point, private session
storage, embedded adapted planning material and a scoped Codex adapter. Users confirm
scope and call allowances before paid planning, then approve an exact plan/settings
revision. The result is an approved handoff; this feature never launches builders.

Preserve `python -m duet <config> --run-dir ...` and legacy investigation state.
Reuse atomic_json, fingerprint, FileLock, run_process and native executable resolution
where their semantics fit. New mutable planning sessions must not use the old
immutable State identity contract. Keep authoritative planning state in one locked
JSON snapshot per session. Human-readable exports are derived material.

## Technical Context

**Language/Version**: Existing Python 3.11+ baseline.
**Primary Dependencies**: Standard library, installed Git, separately authenticated Codex.
No new runtime Python package is required for the proposed first feature.
**Storage**: Private local state.json and attempt evidence outside target project inputs.
**Testing**: Existing unittest suite plus focused planning state, CLI and subprocess fixtures.
**Target Platform**: Native Windows and Linux. Verify Python 3.11/3.13 CI targets;
report local Python 3.14 separately.
**Project Type**: Local CLI/service core, later exposed through MCP.
**Performance Goals**: No invented latency target. Reopening completed work uses zero
replacement calls. Each planning attempt is bounded by configured timeout/output/context.
**Constraints**: No live model calls without planning confirmation. No target-source
changes or builder launches. Explicit local Git initialization is a separate setup
side effect after confirmation, without staging, commits, remotes or publication.
**Scale/Scope**: One private planning session per project/run setup. Multiple clients
may issue commands against it; one planning attempt may be active per session. This
slice establishes safe planning concurrency, not parallel builder execution.

## Constitution Check

| Principle | Pre-design assessment | Post-design assessment |
| --- | --- | --- |
| I Roles/shared core | Lead-only planning slice; later builder access retained | Shared planning service used by CLI now and MCP later; no separate chat state |
| II Approved plans | Requires revision-bound approval | Setup consent and build-plan approval separate; stale revision rejected |
| III Permissions | Scope/allowance consent needed before planning | Effective settings displayed, individual overrides preserved, restrictions explicit |
| IV Parallel integration | Later accepted scope | Planning calls serialized per session; shared budget-compatible reservations retained |
| V Recovery | Legacy checkpoints cannot serve mutable plans | Separate schema, atomic authoritative state, uncertain attempt policy |
| VI Usage | Count reserved calls including failure | Reservations survive retries/revisions; missing tokens remain unavailable |
| VII Completion/handoff | No builder completion claim in this feature | Export approved plan; later run engine revalidates before dispatch |
| VIII Setup/platforms | Windows/Linux and private local state | Offline sample fixtures and native checks; no GitHub prerequisite |

No constitution exception is proposed. Feature staging preserves later parallel,
MCP and completion requirements. Initial CLI is a local integration surface a coding
assistant can invoke; native MCP transport belongs to its later milestone.

## Project Structure

### Documentation (this feature)

```text
specs/001-project-planning/
  spec.md
  plan.md
  research.md
  data-model.md
  contracts/planning-cli.md
  quickstart.md
  checklists/requirements.md
```

### Source Code (proposed)

```text
duet/
  planning/
    __init__.py
    __main__.py       # separate `python -m duet.planning` entry point
    models.py         # validation, revision content and readiness rules
    store.py          # lock/reload/CAS/atomic state transitions
    service.py        # intake, settings, answers, generation, approval and export
    lead.py           # planning-specific Codex request/reply and evidence handling
    prompts/
      planning.md    # adapted Spec Kit discovery/specification/planning instructions
      provenance.md  # upstream pin and transformation record
      LICENSE        # required upstream license notice
 tests/
  test_planning.py
  fixtures/planning/ # deterministic CLI/web plans, invalid graph and stale revision cases
```

Existing source modules are reused by import. Do not route planning replies through
Agents.parse_response, which requires investigation fields. Avoid changing legacy
configuration and checkpoint schemas. Task generation may reduce file count where
cohesion allows, while retaining the service/store separation required for validation.

## Phase 0: Research Decisions

See research.md for source evidence, alternatives and limits. Decisions include
single-snapshot JSON transactions, expected-version checks, reservation-before-launch,
read-only supplied context, two approvals and pinned embedded planning material.

## Phase 1: Design and Contracts

See data-model.md for identities, state and approval validity. See
contracts/planning-cli.md for commands, errors and side effects. See quickstart.md
for proposed validation scenarios. Every mutation reloads state under lock and checks
its expected version. No transaction lock is held while waiting on a model process.
Late results are saved as evidence but cannot replace a newer plan revision.

Planning source context is copied by Duet through bounded reads, never by unrestricted
model filesystem access. Codex runs in a separate scratch location, with tools disabled
through supported capability configuration. A no-tools prompt alone is insufficient.
The adapter must verify the installed CLI supports the chosen restrictions or block
planning with a capability error. Exact launch flags are an implementation validation
item against installed help, not assumed from the old adapter invocation.

## Verification and Requirement Coverage

| Requirements | Proof to implement |
| --- | --- |
| FR-001, FR-002, FR-020 | New/existing Python CLI and small-web fixtures; unsupported label; preserved dirty files |
| FR-003, FR-005 | Stable IDs, acyclic references, missing/duplicate/unclear task rejection |
| FR-004, FR-008, FR-009 | Revision changes, idempotent approval, stale client rejection, settings-bound digest |
| FR-006, FR-007, FR-017, FR-018 | Explained checklist, overrides, merge/publish choices, actual capability errors |
| FR-010, FR-011, FR-014 | Restart snapshots, reserved calls, completed reuse, uncertain and outdated responses |
| FR-012 | Missing executable, structured known failure and unknown error evidence |
| FR-013 | Bundled prompt provenance/license; offline simulated setup without Specify CLI |
| FR-015, FR-016 | Zero builder/source-write effects and readable version-bound handoff |
| FR-019 | Generation denied before setup consent, separate plan confirmation |
| FR-021 | Explicit init confirmation, decline, repository-boundary validation, no remote/stage/commit effects |

Run meaningful deterministic tests and the unchanged legacy suite. Bootstrap 002
already corrected the CRLF assertion and established a passing native-platform
baseline. Test documentation-only changes do not establish runtime success. A live Codex
round trip, if authorized later, verifies the real adapter separately from fixtures.

## Complexity Tracking

No constitutional violation. JSON plus one exclusive mutation owner is chosen for
this bounded feature. A future multi-worker state engine may warrant transactional
storage; do not prematurely build that system or promise the planning store solves
all future scheduler requirements.

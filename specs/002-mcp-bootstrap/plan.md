# Implementation Plan: MCP Bootstrap

**Branch**: `main` | **Date**: 2026-11-11 | **Spec**: [spec.md](spec.md)
**Status**: Proposed implementation design; no MCP runtime is implemented yet.

## Summary

Expose six local tools through the official Python MCP SDK: list investigations,
prepare, start, status, report and cancel. One run manager owns an asyncio task
executing the existing coordinator. Keep investigation State/checkpoints separate
from a private MCP control manifest. An instance lock enforces one server owner per
storage root; a manager mutex serializes launch/cancel transitions.

Reuse the coordinator in-process rather than creating a second subprocess-control
protocol. Add optional signal/output/outcome integration points while preserving its
existing terminal defaults. Server lifespan owns shutdown. Normal stdio disconnect
cancels and awaits the investigation; abrupt termination is an explicit limitation.

## Technical Context

**Language/Version**: Existing Python 3.11+.
**Primary Dependencies**: Official Python MCP SDK, proposed 2.3.0 pin, verified as the
version already present in local Spec Kit tooling. Reconfirm release metadata and
Codex client compatibility before adding the optional dependency in implementation.
Use v2 APIs from current official documentation, not unverified v1 examples.
**Storage**: Private registry configuration, control.json, run directories and existing
coordinator checkpoints; no private absolute paths checked into source.
**Testing**: unittest plus the official SDK client over actual stdio and fake agents.
**Target Platform**: Native Windows/Linux; CI Python 3.11/3.13, local 3.14 separately.
**Project Type**: Local single-user stdio MCP server around a CLI investigation core.
**Performance Goals**: Status/cancel remain responsive during a delayed fixture;
no model calls for control requests; bounds on report/input/output sizes.
**Constraints**: One active run per storage root, safe stop on graceful disconnect,
no arbitrary command/path tools, existing investigation restrictions preserved.
**Scale/Scope**: Bootstrap control only. No detached supervisor, build writes,
project planner execution, parallel builders, remote HTTP or hosted authentication.

## Constitution Check

| Principle | Before design | After design |
| --- | --- | --- |
| I Shared core | Existing investigation is reused | RunManager invokes coordinator; no duplicated review engine |
| II Approval | Show exact investigation scope before starting | Preparation identity, confirmed local request and frozen input validation |
| III Permissions | Bootstrap retains investigation-only operations | Trusted registered configs; caller confirmation responsibility explicit |
| IV Parallelism | Later full-product scope | Approved bootstrap exception of one investigation; control requests concurrent |
| V Recovery | Saved progress retained | Consumed start operations durable; uncertain launch never auto-replayed |
| VI Usage | Existing reserve-before-launch | Control never spends calls; existing agent reservation preserved |
| VII Reporting | Catalog completion is not project completion | Task outcomes and partial/final report metadata exposed |
| VIII Platforms | Must verify natively | Real stdio fixture, cancellation and instance ownership on both platforms |

The bootstrap connection lifetime and concurrency restrictions are user-approved
staging choices documented in the spec, not removed full-product requirements.

## Project Structure

### Documentation

```text
specs/002-mcp-bootstrap/
  spec.md
  plan.md
  research.md
  data-model.md
  contracts/mcp-tools.md
  quickstart.md
  tasks.md
  checklists/requirements.md
  analysis.md
```

### Proposed Source

```text
duet/
  mcp_server.py      # SDK registration, lifespan, stdio entry point
  mcp_control.py     # registry, preparation, run manager and control manifest
  coordinator.py    # optional managed-run hooks, terminal defaults preserved
 tests/
  test_mcp_control.py
  test_mcp_stdio.py
  fixtures/         # extend fake_cli.py/disposable configs only as needed
 pyproject.toml      # minimal packaging and optional MCP dependency, when implemented
```

Use `python -m duet.mcp_server --registry <private-file> --run-root <private-dir>`
as the proposed native command. Avoid introducing a desktop UI or independent daemon.
Implementation may split mcp_control if it becomes hard to review; no generic plugin
framework is needed. Current terminal invocation remains supported.

## Phase 0: Research

See research.md. Current official SDK v2 supports server tools, client testing and
lifespan handling; stdio stdout is reserved for protocol. Existing coordinator.run
installs process-wide signals and prints to stdout, so these must become optional
without redirect_stdout across concurrent tasks. Existing run_process cancellation
already terminates command descendants and must be awaited before releasing ownership.

## Phase 1: Contracts and State

See data-model.md and contracts/mcp-tools.md. Acquire a storage-root instance lock at
startup. Reconcile abandoned nonterminal records as interrupted. Under manager mutex,
check idempotency before busy, revalidate inputs and persist operation/run mapping
before scheduling. Completion records terminal outcome only after task cleanup.

The core must expose structured outcome reasons, preserving legacy integer return
values for existing callers. Distinguish catalog completion, budget stop, identity
failure, cancellation and unknown operational failure without parsing human report
text. Optional observers must not bypass finally cleanup if they fail.

Preparation uses bounded off-loop identity work. Revalidation closes known config/
tool/source changes before launch, and core guard checks continue during execution.
Registered configuration directories are trusted operator inputs. Local filesystem
mutation by an adversarial same-account process is outside the bootstrap trust model;
do not present hashing as an OS access boundary.

## Requirement Coverage

| Requirements | Verification |
| --- | --- |
| FR-001, FR-013, FR-015 | Real Codex-compatible stdio client, protocol-only stdout, documented setup |
| FR-002, FR-003, FR-004 | Registry aliases, no-launch preparation, changed identity and consent rejection |
| FR-005, FR-017, FR-019 | Duplicate/lost-response starts, different-operation busy, second instance root lock |
| FR-006, FR-007, FR-009 | Event/checkpoint status, starting without checkpoint, report pending/partial/final |
| FR-008, FR-018 | User cancel and EOF shutdown, descendants cannot write delayed marker |
| FR-010, FR-014 | Legacy CLI regressions, existing evidence signatures and uncertain paid attempts preserved |
| FR-011 | Unknown IDs/path traversal/oversize inputs rejected without unrelated reads |
| FR-012, FR-016 | Explicit simulated fixture, no live fallback, native Windows/Linux journey |

## Complexity Tracking

No constitution exception beyond approved delivery staging. In-process ownership
avoids a new supervisor protocol. A single manifest and exclusive owner suffice for
the bootstrap. Later independent execution requires a new owner lifetime design,
not silently leaving these managed tasks behind on disconnect.

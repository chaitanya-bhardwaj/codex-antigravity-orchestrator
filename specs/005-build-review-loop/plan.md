# Implementation Plan: Build, Review and Correct a Task

**Branch**: `main` | **Date**: 2026-11-15 | **Spec**: [spec.md](spec.md)
**Status**: T001-T006 implemented, with partial T007 loop/effect validators;
advanced lifecycle controls and live adapters are unfinished. Release scope amended
2026-11-15: installable package plus MCP server, no app/frontend. T031 feasibility
research precedes further dependent infrastructure; see the
[current release gates](../../docs/delivery-roadmap.md).

Native startup checkpoint, 2026-11-22: Antigravity 1.5.9 echoed the selected
agent/model but reported 60 init catalog entries. Follow-up research found a
supported excludeDefaultComponents flag omitted from that check and external
reports of catalog/effective-schema differences. No zero-tools profile is proven;
no real adapter is enabled. See research.md before designing any runtime guard.
T031 remains incomplete; no further account check is approved.

## Summary

Add a serial BuildService beside the existing services. Antigravity and Codex run
as tool-free structured inference adapters; Duet brokers approved file operations,
checks and exact candidate capture. Codex reviews actual retained content and
observed evidence. Separate immutable acceptance receipts bind local results.

Do not remove FixtureExecutor's real-workspace prohibition or rewrite the
investigation adapter. Live Antigravity capability is currently unverified and
must remain unavailable until independently proven. Implementing the offline loop
does not establish live-agent support or complete 005's live integration goal.

## Technical Context

**Language/Version**: Existing Python >=3.11.
**Primary Dependencies**: Standard library and controlled Git runner; no new runtime
package. Existing optional MCP dependency remains unchanged.
**Storage**: Existing private JSON Store, new schema 4 and bounded private artifacts;
preserve schemas 1/2/3 and backups. Shared counters include all agent attempts.
**Testing**: unittest, deterministic adapters, disposable actual repositories,
native Windows/Linux Python 3.11/3.13 CI and isolated installed-wheel sample.
**Target Platform**: Native Windows/Linux; required unsupported controls fail closed.
**Project Type**: Local library/JSON CLI; no new GUI, daemon or expanded MCP tools.
**Performance Goals**: Bounded event-driven calls with no model status polling;
1 MiB context, 2 MiB response, 4 MiB process output; explicit omitted evidence.
**Constraints**: Existing Git profile/deadlines/ownership; no paid tests, global
config changes, arbitrary shell input, model fallback or OS-sandbox overclaim.
**Scale/Scope**: One independent task step per source repository at once, bounded
text changes and named checks; dependency integration and concurrent workers later.
Detailed quotas and deadlines are in [data-model.md](data-model.md).

## Constitution Check

Pre-research and post-design review use the same gates:

| Principle | Design result |
| --- | --- |
| Roles/shared core | Codex lead, Antigravity builder; one session/core; investigation retained |
| Approved plan | Exact source/plan/settings checked before calls/effects/acceptance |
| Permissions | Concrete broker effects; deny wins; explained execution consent; no prompt-only confinement |
| Controlled integration | Existing task worktrees; retained accepted commit; integration deferred explicitly |
| Durability | Intent/receipt/evidence ordering, no blind paid/write retries |
| Measured usage | Every new step joins shared counters; unknown provider details stay unknown |
| Completion/handoff | Task acceptance only; project incomplete and dependencies unavailable without code integration |
| Honest capability | Offline proof before live enablement; no native support claim without native verification |

Design gates pass as a bounded incremental feature, with **live Antigravity
enablement blocked pending proof** and required test isolation unavailable unless
actually implemented/verified. Future product commitments are retained, not silently
removed. The runtime must surface these capability outcomes. This is not approval
to spend or a statement that implementation has shipped.

## Project Structure

### Documentation (this feature)

spec.md, checklists/requirements.md, plan.md, research.md, data-model.md,
contracts/build-cli.md, contracts/agent-protocol.md, quickstart.md, tasks.md.

### Source Code (proposed, repository root)

- `duet/builds/models.py`: schema validation, records, limits and transitions.
- `duet/builds/service.py`: loop setup, stepping, gates and ownership orchestration.
- `duet/builds/adapters.py`: closed built-in registry and capability contracts.
- `duet/builds/protocol.py`: shared structured build/review output schema.
- `duet/builds/codex.py`, `duet/builds/antigravity.py`: verified tool-free adapters;
  Antigravity unavailable unless a supported launch profile passes its gate.
- `duet/builds/context.py`: exact retained source/review context and scoped reads.
- `duet/builds/broker.py`: checked proposals and durable filesystem effects.
- `duet/builds/checks.py`: named check registry, execution-policy consent/evidence.
- `duet/builds/review.py`: correction, escalation and acceptance receipts.
- `duet/builds/recovery.py`: evidence-only reconciliation.
- `duet/builds/fixtures.py`, `__main__.py`, `__init__.py`: offline sample and CLI.
- `duet/planning/store.py`, `duet/session.py`: compatible storage/accounting.
- `duet/execution/models.py`, `service.py`: explicit real/fixture projections and
  common policy/escalation reuse without opening the fixture dispatcher.
- `duet/workspaces/models.py`, `service.py`, `capture.py`, `cleanup.py`, `recovery.py`:
  shared build exclusion/receipt-kind support; retain existing mutation semantics.
- `tests/test_build_*.py`, `tests/verify_build_distribution.py`: native offline proof.

**Structure Decision**: Small adjacent service using shared store/Git/policy/process
primitives. No second coordinator implementation or broad rewrite of working code.
Extract common pure checks only when needed; preserve existing default behavior.

## Phase 0: Research conclusions

See [research.md](research.md). Two read-only planning research passes verified
source-level gaps. Main decisions: separate real evidence, complete inference
before broker effects, capability-gated tool-free adapters, truthful trusted-host
check consent, separate immutable acceptance, and no dependency launch without an
integrated base. External docs support protocol possibilities, not installed proof.

## Phase 1: Contracts and lifecycle

1. Preview binds run/task/workspace, current approval, selected models/efforts,
   permitted paths, named checks, execution-policy risks and capability identities.
   Prepare confirms that exact summary and upgrades schema once; no call.
2. A build/review/escalation step rechecks gates and atomically reserves a shared
   call with intent. The session lock is released before an adapter runs. Use an
   attempt owner, process events, deadline and immutable private result evidence.
   Cross-interface durable exclusion is registered before launch. No repository,
   root, workspace or session lock waits for a model or user.
3. Complete and attach the inference step before any broker operation. A pending
   proposal releases ownership and waits for concrete permission if needed.
   Typed proposal decisions are not proof of human identity: the local caller
   must hold actual user/run authority.
4. Apply file operations under repository/root/workspace ownership and a new
   shared journal kind. Validate every path/hash before effects; immediately
   recheck each write. Multi-file batches are not atomic. Conclusive partial
   progress is retained, never silently repaired. The trusted cooperative local
   filesystem assumption remains: no portable claim to freeze hostile external
   writers or atomically compare content hashes across arbitrary files.
5. Capture before running checks so check evidence can identify a retained exact
   revision. Successful checks must leave the full approved inventory unchanged
   and have stopped-process proof. Do not stage their byproducts automatically;
   content changes force inspection/fresh capture and invalidate old evidence.
6. Review exact candidate blobs and complete changed-path inventory with criteria,
   evidence and recorded omissions. Follow-up source is pinned to that revision;
   each additional inference consumes another call. Rejections keep concrete fixes.
7. Acceptance rechecks freshness, latest revision, exact clean workspace, required
   check/criterion coverage and no uncertainty. Append receipt, update the task
   through explicitly discriminated real provenance, and retain the existing local
   commit. Do not change immutable candidate review_status or integrate the source.
8. Reconciliation observes internally derived artifacts and exact resources only;
   it never dispatches, applies missing writes or runs checks. Lost proof remains
   uncertain. Another independent task is selectable once repository uncertainty
   permits; a pending user question alone does not retain mutation locks.

### Delivery and verification gates

A. Contracts/storage/accounting plus unsupported-capability responses.
B. Real file proposal application/capture with deterministic inference substitutes.
C. Named checks, exact review/correction/acceptance and threshold behavior.
D. Evidence recovery, CLI, actual-file demo, native tests and installed distribution.
E. Verified native adapter profiles and separately authorized live end-to-end proof.

A-D can proceed offline. E is a real completion gate, not a skipped success. If
Antigravity cannot meet controls, record the specific incompatibility and revisit
its integration design with the user rather than weakening it or substituting an
API product. Tests for unavailable profiles pass by refusing before reservation;
that does not prove the profile supports live building.

## Complexity Tracking

No constitution exceptions proposed. New schema and receipt kinds are justified
by distinct real-call/file/check/acceptance evidence, which cannot honestly fit the
existing simulated attempt or Git-capture records. Broader integration, scheduling,
UI and presentation work remain outside this bounded change.

# Research: Planning State, Consent and Lead Integration

Reviewed 2026-11-11. Decisions are proposed design choices, grounded in source review
and a separate read-only research pass. They are not implemented capabilities.

## R1. Preserve investigation state and add planning state

**Decision**: Keep legacy State and config unchanged; create a versioned planning snapshot.
**Rationale**: State validates investigation phases and requires identical configuration,
source and engine fingerprints. Revisions must change intentionally during planning.
**Alternatives**: Expand State in place (risks saved-run behaviour); rewrite everything
(unnecessary loss of verified primitives). Source: duet/state.py and coordinator.run.

## R2. Atomic snapshot plus exclusive short transactions

**Decision**: Reuse FileLock and atomic_json; reload, validate expected state version,
mutate once and atomically replace one authoritative snapshot. Fail busy rather than
silently merge stale edits. Store evidence outside snapshot but never infer approval
from those files. Future schema upgrades must be explicit.
**Rationale**: Existing primitives fit one session owner and avoid new storage dependencies.
Atomic replacement is not a transaction spanning arbitrary files. FileLock is nonblocking.
**Alternatives**: SQLite offers transactions but is unnecessary for this bounded owner
model; multiple independently writable JSON files complicate approval/accounting consistency.
Source: duet/state.py atomic_json, duet/platform.py FileLock. Atomic replacement details
must be checked against the supported Python runtime before implementation.

## R3. Distinguish state version from approved content revision

**Decision**: Use state_version for optimistic command concurrency, plan_revision for
user-visible content, and a versioned approval digest over plan plus effective settings.
Exclude consumption counters, timestamps and generated report formatting from the digest.
**Rationale**: Reserving a call must not invalidate content solely by incrementing usage.
An old client still must not overwrite newer metadata. Remaining allowance shown at
approval is audit data, not authority to replenish calls. Source changes make context
stale without changing permanent project identity.
**Alternatives**: One shared version for all concepts makes retries/approvals brittle;
mutable file paths do not identify approved contents.

## R4. Reserve before launch and reconcile after completion

**Decision**: Persist an attempt with operation ID, request fingerprint, input revision,
context digest and model/tool identity before launching. Release lock for execution.
Save evidence, then reacquire lock to validate and attach a result. Late replies for
changed input remain evidence only. Interrupted attempts keep their reserved call and
need explicit reconciliation/retry authority. Reopening a completed operation returns
its outcome without another call.
**Rationale**: This extends the prototype's paid-call reservation and uncertain-attempt
protection. Content-equivalent prompts alone must not collapse intentionally new work.
**Alternatives**: Charge only on success (overspends after failure); automatic retry of
unknown attempts (duplicates spending); hold lock over subprocess (blocks edits/status).
Source: duet/agents.py Agents.call and duet/state.py State.reserve.

## R5. Two confirmations and a distinct Git-init action

**Decision**: User confirms planning scope/allowance before generation. Plan approval
later binds the exact plan and effective build settings. Git init requires its own
explicit setup confirmation and fresh repository-boundary check. Do not stage files,
create an initial commit, change identity, attach remotes or initialize inside an
already enclosing repository. Empty-history repositories remain valid planning input.
**Rationale**: User decisions FR-019/021; setup work must not become silent execution.
**Alternatives**: Treat planning authorization as build approval (violates constitution);
require GitHub (unnecessary); automatically stage all files (may include private data).
Git documentation confirms local initialization and empty repository semantics.
[Git init](https://git-scm.com/docs/git-init)

## R6. Separate planning adapter and bounded supplied context

**Decision**: Reuse process execution primitives, but define a planning-specific Codex
reply with requirements/tasks/questions. Duet supplies bounded source excerpts from
approved scope. Run in scratch with supported tool restrictions; fail on unsupported
restrictions. Simulate responses for offline acceptance checks. Authentication checks
must not spend an unapproved model call.
**Rationale**: The current agent schema and instructions are investigation-only. A
structured response can still be missing or invalid; validate before attaching it.
**Alternatives**: Reuse investigation issue fields (wrong domain); unrestricted agent
inspection (unbounded access); prompt-only restriction (cannot establish confinement).
Official noninteractive documentation is an integration reference; installed CLI
capabilities and actual permissions still need a bounded runtime validation.
[Codex noninteractive mode](https://learn.chatgpt.com/docs/non-interactive-mode)

## R7. Embedded adapted planning, no runtime Specify CLI dependency

**Decision**: Adapt selected planning instructions/templates from Spec Kit v1.4.0
into a Duet prompt asset with recorded upstream paths, exact source hashes and MIT
notice. Generate Duet plan data matching the contract; do not shell out to Specify
or install its skills in the user's target repo. Capture exact upstream file hashes
when extracting the assets during implementation.
**Rationale**: User explicitly requested built-in adapted planning and Duet terminology.
**Alternatives**: External Specify subprocess (extra user dependency); copy entire
installer/framework (unneeded scope); remove attribution (violates license condition).
The pinned MIT license allows modification/distribution with its notices preserved.
[Spec Kit v1.4.0 license](https://github.com/github/spec-kit/blob/v1.4.0/LICENSE)

## R8. Initial public interface

**Decision**: Propose `python -m duet.planning` as a thin command adapter over the
planning service. Coding agents can invoke it with structured files and JSON results.
Later MCP calls reuse the same service/state rather than implementing planning twice.
**Rationale**: Avoid ambiguity with legacy positional config filenames and preserve
existing entry points. CLI commands make deterministic offline verification possible.
**Alternatives**: Alter legacy invocation grammar (avoidable compatibility work);
implement full MCP transport now (premature integration dependency for planning).

## Resolved Product Questions

FR-019: confirm scope/budget first, then approve plan. FR-020: initial Python CLI
and small-web examples. FR-021: explicit local Git initialization after confirmation.
No product clarification remains in this feature. Detailed builder permissions,
parallel integration and independent supervisor contracts belong to later features.

# Execution Data Model

Implemented schema 2 for execution contracts. All IDs use the existing bounded
identifier rule; all identities use canonical digest version 1. Unknown fields,
nonfinite numbers, duplicate IDs and inconsistent references fail validation.

## Session compatibility and authority

Schema 2 retains every schema-1 field and adds execution with runs, actions and attempts maps.
Planning attempts remain in their existing map. usage contains cumulative per-role
counts covering both maps; no run owns an independent balance. Each execution attempt
has role codex or agy. Planning attempts are implicitly codex. Validate that usage
is at least recorded reservations per role, with unique reservation ordinals across
both maps. Preserve higher legacy counters conservatively; never invent telemetry
for their unexplained difference. Limits cannot fall below usage.

All commands share the session-wide state_version and operations map. Plan approval
content/digest is unchanged by execution history. Schema-2 validation extends the
root field set explicitly. New planning-only sessions remain schema 1 until prepare.

First prepare validates schema 1, saves its original bytes as state.schema1.backup.json
using atomic_json-equivalent safe byte persistence, then commits schema 2 and the new
run together. Backup failure aborts before replacing state. Existing backup must match
the saved original identity on upgrade retry, or preparation fails for inspection;
never overwrite conflicting backups. Crash after backup but before main save leaves
schema 1 authoritative. Upgrade preserves IDs, approval, counters, operations and
content digest. Schema-1 backup is historical evidence, not an automatic rollback.

## ExecutionRun

Fields: id, created_at, plan_revision, approval_id, approved_digest, context_digest,
settings_digest, immutable approved_plan snapshot, immutable confirmed_manifest,
manifest_digest, tasks map, created_operation_id. The manifest contains:

- retry_threshold: integer 1..10, default 3, explicitly displayed at preparation.
- publication_scopes: zero or more kind push/deploy, target description and
  requirement_ids, all present in the approved plan. Empty by default.
- merge_preapproved: boolean, false by default, shown separately from the preset.

Runs have no autonomous call limits. Preparation records current totals for display
but evaluates settings.call_limits minus session usage on every reservation. Maximum
16 runs per session; quota failure never prunes earlier runs or evidence.

## TaskExecution

Fields: id (approved task ID), dependency_ids, requirement_ids, acceptance_criteria,
phase, action_ids, attempt_ids, rejection_count, escalation_history,
escalation_decision and reasons.
Copy graph from the approved snapshot; validate acyclic references using existing
plan validators. One active action/attempt per task, checked under session.lock.

| Phase | Meaning and allowed transition |
| --- | --- |
| pending | No active attempt; projection is ready, waiting or blocked based on dependencies/authority |
| active | Durable attempt reserved; transitions to review_pending, failed or uncertain |
| review_pending | Valid result exists; no automatic task acceptance |
| failed | Known failed attempt; distinct authorized retry may return to active |
| uncertain | Unknown effects; reconcile or explicitly authorize a new attempt after resolving active ownership |
| accepted | Matching fixture review/check evidence only in this slice; immutable accepted identity |
| cancelled | Task stopped; late evidence retained without reopening it |

Status projection adds reason codes, failed dependencies and independent eligibility.
No runnable tasks does not mean project completion. Real acceptance is unavailable;
all fixture accepted states prominently carry simulated=true.

## Action and PermissionDecision

Action fields: id, run_id, task_id, kind, role, scope, requirement_ids,
required_categories, known_effects, payload_digest, authority_digest, created_at,
decision_status and optional decision record. Scope contains canonical project root,
up to 32 relative contained paths (512 characters each), and optional publication
target matching a confirmed scope. No absolute child paths or path escapes.

Storage groups user-supplied kind/role/scope/requirements/categories/effects and
optional combined steps inside input. The top-level action stores its generated
IDs, derived required_categories, payload/authority digests, timestamp and decision.
Policy-only allowed is an additional decision_status; it never means executable.

Persist each Action at execution.actions[action_id], including its decision record;
the map key MUST equal its id. Action IDs are unique across the session. Each action
MUST reference an existing run and task and occur exactly once in that task's
action_ids. Validate references in both directions; reject dangling, cross-run or
cross-task links. Attempts MUST reference an action belonging to their same run/task.
Insert an action and its task index atomically. The session-wide 512-action limit
counts this authoritative map; never create detached permission-grant records.

Kinds read/edit/test/install/delete/commit/merge/push/deploy/lead_switch use the
existing category names. A combined kind has a nonempty list of typed steps, at
most 10, whose category union is mandatory; no nested combined actions. Extra
declared categories add checks. Unknown behavior or undeclared effects block it.
Kinds describe authority, not permission to invoke a shell command.

Decision states: pending, granted, denied, consumed, invalidated. Record decision
operation/time and exact action/authority digest. A grant covers all ask categories
listed in the displayed request, once; no grant for an explicit deny. Denial does
not change global settings; a later changed action needs a new ID/decision.
Changed policy, scope, payload or plan invalidates prior grants. For merge, an
explicit one-action grant or confirmed manifest preapproval is additionally required.

## ExecutionAttempt

Fields: id, run_id, task_id, action_id, operation_id, request_digest,
authority_digest, role, model, effort, reservation ordinal, executor_identity,
status, created_at, optional launch_ack/time, reason, retry_of, evidence_digest,
usage, completed_at. Usage is bounded nonnegative integer input/output tokens and
finite nonnegative elapsed seconds, with missing values left unknown.

Transitions: reserved -> running (launch acknowledged) -> returned -> validated or
failed. Reserved/running/returned without conclusive matching evidence become
uncertain only after owner absence is confirmed. Returned can be represented by
saved evidence before snapshot attachment. Validated means result validation,
never task acceptance. Reconciliation may establish validated/failed from uncertain
with matching evidence; no arbitrary operator-supplied outcome string suffices.
Already-terminal decisions remain unchanged by late evidence. Retry creates a new
attempt with retry_of pointing to the prior failed/uncertain attempt on that task.

One-attempt lock acquisition precedes session.lock. Under the session transaction,
recheck task-active exclusion, exact authority, capabilities, grants, budget and
expected version; consume grant and reserve/save atomically. Release session.lock,
then call the injected executor while retaining ownership. Recheck selected context
immediately before launch; mismatch after reservation keeps the count but records
no launch/stale failure. This is distinct from pre-reservation stale rejection.
Always recheck authority when attaching results. The remaining external mutation
window is a trusted-host limitation, not OS isolation.

Owner lock path is derived solely from a validated generated attempt ID. Recovery
never waits on an owned attempt or assumes an elapsed deadline proves owner loss.
No automatic retry. Explicit retry of uncertain work requires a displayed unresolved
effects digest and confirmed acknowledgement; existing active owners still block it.

show projects ownerless active attempts as uncertain without rewriting the snapshot,
and exposes unresolved_effects_digest. Explicit reconcile persists that uncertainty
or attaches matching evidence in one transaction. Failed attachment never consumes
another call. A terminal evidence conflict cannot change the saved terminal decision.

## Evidence and rejection escalation

Private execution-attempts/<id>/result.json: evidence_version, attempt/run/task/action
identities, authority_digest, executor identity, simulated marker, outcome, usage
and bounded result. Validate all identities/content before attachment. Save evidence
before attaching it; never overwrite a conflicting result. Review/check evidence
additionally binds the exact result digest, review role, verdict and concrete fixes.
Only trusted fixture code can submit simulated acceptance/rejection in this slice.
Repeated review evidence is idempotent. Count each rejected reviewed attempt once,
not infrastructure failures. At threshold, basic mode asks for input; all-approved
blocks awaiting a recorded in-scope lead decision. No implicit model call.

An escalation decision contains verdict (continue or block), rationale (nonempty,
at most 4,000 characters), actor (user or lead), rejected_result_digest,
operation_id and recorded_at, plus lead_evidence_id when actor=lead. Reject other
verdicts/actors. Append decisions to escalation_history; escalation_decision points
to the latest entry, never discards older decisions, and binds the latest rejected
result. Require that escalation is currently due; stale/duplicate decisions cannot
advance a boundary. Count history within the existing operation/snapshot quotas.

continue preserves lifetime rejection_count and sets the next escalation boundary
to current count + threshold. It clears only the escalation blocker: all other
approval, capability, dependency and budget checks still apply, and it launches
nothing. block preserves the existing boundary and leaves that task blocked;
a later distinct continue decision may resolve it against the same current result.
Neither verdict expands scope, permissions or allowance. Scope changes need reapproval.

Basic mode accepts a user decision. In all-approved mode, continue requires a lead
decision referencing matching evidence from the trusted internal fixture registry;
the public CLI cannot mint this evidence or impersonate a lead. User block is
permitted in either mode. Public all-approved continue returns capability_unavailable
until a real lead decision adapter ships; fixtures exercise the future behavior.

## Bounds and retention

Retain the 4 MiB snapshot limit, 1,024 session operations and 256 total agent attempts
across planning/execution. Each run uses the existing plan task bound; at most 512
actions session-wide, 256 KiB control input/evidence and 4,000 characters per effect
description. Stop before reservation if metadata limits cannot fit; never prune
evidence or reset counters to make space. Hash evidence bytes as well as semantic
identity. Missing or malformed required evidence preserves uncertainty.

Changing settings continues the existing conservative plan approval invalidation,
including allowance increases. An old run becomes blocked; a newly approved run
may reuse the cumulative balance but not task acceptance automatically. Replanning
does not silently migrate old run authority.

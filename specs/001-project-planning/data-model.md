# Planning Data Model

Proposed schema version 1. All storage is private local session material. Unknown
versions and malformed state return errors while preserving the original file.
Dates use UTC ISO-8601 in saved data; display may use the user's timezone.

## Authoritative Session Snapshot

| Field | Meaning and invariant |
| --- | --- |
| schema_version | Integer 1, checked before interpreting state |
| project_id/session_id | Stable generated identifiers, independent of mutable source |
| state_version | Monotonic integer incremented on each committed mutation |
| plan_revision | Monotonic integer for changes to plan content or binding settings |
| brief/project_kind | Nonempty user brief; python-cli or small-web acceptance category |
| project_root | Resolved local scope; any change requires new setup consent |
| settings | Lead/builder models, efforts, effective permissions and call limits |
| planning_consent | Confirmed planning scope/settings digest, timestamp and request ID |
| source_context | Selected files and observed content digests; omissions and dirty-state notes |
| plan | Requirements, tasks, assumptions, questions, answers and completion criteria |
| attempts | All reserved planning operations with outcomes and evidence references |
| usage | Per-agent reserved counts, available measured tokens/time and unknown markers |
| blockers | Structured reasons, affected items and required user actions |
| plan_approval | Exact approved revision/digest and audit summary, or null |
| approval_history | Prior approval records retained when current approval is invalidated |
| events | Ordered transition records with operation ID, time and state_version |

Snapshot and evidence paths must remain outside project inputs, with source-path
validation and inherited private-account access. Filesystem permissions must be
reported truthfully on both platforms. Never claim portable chmod grants Windows ACL isolation.

## Requirements and Tasks

Requirements have stable ID, description, priority and verification criteria.
Tasks have stable ID, title, requirement IDs, dependency IDs and acceptance criteria.
IDs are unique bounded strings. References must exist. Dependencies cannot include
self-edges or cycles. Removed IDs are retained as retired records; never repurpose
one for a different meaning. Proposed model IDs must be validated against prior
revisions before updates attach. New discoveries are assumptions/questions until resolved.

Questions have stable ID, text, impact, required flag, answer and resolution time.
A required unanswered question blocks approval. Settled answers carry into later
planning requests unless the user changes them. A semantic change invalidates the
related answer visibly rather than silently inheriting it.

## Settings and Confirmations

Effective permissions are explicit allow/ask/deny decisions for named capabilities.
Store preset name plus resolved controls so overrides are visible. Include read,
edit, test, install, delete, local commit, integrate/merge, push, deploy and later
lead-switch behaviour. Future build permissions are declared settings, not executed
by this feature. `all-approved` remains bounded by scope and selected capabilities.

User confirms planning scope, lead/model/effort and per-agent call limits before
any generation. Changing those planning-authority fields invalidates planning consent.
Other build-only setting changes invalidate plan approval but do not authorize new
planning scope. A confirmation binds a deterministic versioned digest, never a filename.
Increasing a call allowance retains all previous reservations.

Plan approval includes approval_id, operation_id, plan_revision, digest version,
plan/settings/context digest, approved_at and displayed remaining allowance.
Canonicalization version 1 uses validated JSON-compatible values, sorted object keys,
UTF-8 and fixed separators, preserving array order. Exclude volatile counters, events,
formatting and timestamps. Never silently change canonicalization for existing approvals.

The runtime must recheck current context and effective authority before starting
future builds; the planning handoff itself never starts them.

## Attempt Lifecycle

Attempt fields include operation_id, attempt_id, request_digest, input_plan_revision,
planning_consent_digest, context_digest, pinned prompt identity, model/tool identity,
reservation number, status, timestamps, evidence reference and optional measured usage.

Transitions are reserved -> running -> completed or failed. A restarted session with
reserved/running work and no durable validated completion exposes an uncertain attempt.
A late valid result whose input changed is completed-stale: retained for inspection,
never installed as the current plan. User-authorized retry uses a new operation and
reservation, while preserving the old uncertain attempt. Status reads never retry.

Reserve and persist before launch. A same-operation replay returns an already saved
outcome. Reusing an operation ID with different request content returns a conflict.
A validated evidence file written before a checkpoint gap may be reconciled only
when its identity matches the reserved attempt exactly. Missing evidence is not a
successful empty result. Refusal, invalid output, timeout and provider failure remain
distinct recorded outcomes, with unknown errors classified explicitly as unknown.

## Transaction Protocol

1. Acquire FileLock; return retryable busy if held. Reload and validate snapshot.
2. Compare expected_state_version for a mutating user command.
3. Validate the operation's current state, idempotency key and authority.
4. Apply one state transition and persist one authoritative atomic snapshot.
5. Release lock. Model calls and any other long-running work run outside the lock.
6. Completion reacquires lock, reloads and compares attempt/input identities before
   attaching its result to the current plan. It never writes an old cached snapshot.

Only one active planning generation per session is supported in this feature.
Edits during generation remain possible, making its result stale when necessary.
Source inspection is read-only. Fresh selected-source comparison before approval
identifies changes; the later execution gate must repeat that comparison at dispatch.

## User-Facing Status

Derive status from authoritative records in this order: actionable blocker or uncertain
attempt -> blocked; active generation -> planning; required unanswered questions ->
awaiting_answer; current approval -> approved; complete valid draft -> awaiting_approval;
otherwise draft. A changed revision invalidates current approval while retaining the
historical approval record. Reports distinguish an approved plan from a completed build.

## Local Git Initialization

A separate explicit setup confirmation authorizes creation of local metadata only.
Recheck root and enclosing repository immediately before invoking Git. Do not initialize
inside an existing enclosing repository, stage files, commit, configure user identity,
create a remote or push. A crash during Git init may leave metadata; inspect before
repeating and report uncertain setup. Git init is not part of the atomic JSON transaction.
Zero-commit repositories can be planned. Dirty work is preserved. The workspace
milestone owns the eventual accepted initial baseline.

# Execution Service and CLI Contract

Implemented execution-contract interface. No command launches a real
builder. Interfaces operate on the same private session as duet.planning.

## Common format

`python -m duet.execution <command> --session <directory> --input <request.json>`

show takes no input. Session controls otherwise require operation_id and expected_state_version.
demo is a separate bootstrap exception, described below; it takes no existing session
or expected version and refuses an existing output directory.
Reject extra fields, invalid IDs, oversized input and unknown action kinds. Replay
identical operations before checking the current version; changed content with the
same ID is operation_conflict. A pending response returns attempt_uncertain, never
relaunch authority. Command identity participates in the request digest.

preview is observational: it validates the requested current version and recomputes
the display without saving an operation or advancing state. Mutation replay rules
apply to prepare, action/decision controls and reconciliation. show is also read-only.

Responses: schema_version (interface version 1), session_id, state_version,
run_id where relevant, result and limitations. State storage schema 2 is separate
from interface version. Errors reuse planning's structured code/message/retryable/
affected_items/current_state_version envelope and exit codes 0/2/3/4/5/6.

## Public controls

| Command | Additional request fields | Effect |
| --- | --- | --- |
| preview | manifest | Displays exact proposed run summary and preparation_digest; no model call or upgrade |
| prepare | manifest, confirmed_digest | Rechecks approved plan/source/settings and preview digest; upgrades schema if needed and records run/tasks; no dispatch |
| show | none | Current approval validity, per-run tasks/reasons, pending decisions, attempts and shared usage |
| request-action | run_id, task_id, action | Validates typed scope/effects and records allowed/pending/denied/unsupported policy decision; no reservation |
| decide | run_id, action_id, action_digest, decision (allow/deny) | Records specific decision for pending ask categories; cannot override deny or missing capability |
| reconcile | attempt_id | Reads only internally located matching evidence after acquiring owner lock; attaches known outcome or preserves uncertainty; no new call |
| resolve-escalation | run_id, task_id, rejected_result_digest, decision (continue/block), rationale | Records user decision in basic mode; all-approved permits user block but continue requires internal lead evidence; no call or acceptance |
| demo | operation_id, destination only; no --session | Bootstraps a fresh simulated scenario; rejects expected_state_version and existing output; no real agent processes |

preview digest binds current plan approval/context/settings, manifest, scope and
schema-upgrade notice. It does not bind mutable remaining-call display; dispatch
always reads the current ledger. prepare requires exact approval; a preview is not
an approval. The manifest defaults and fields are in [data-model.md](../data-model.md).

request-action reports policy_status and separately dispatchable=false with
real_executor_unavailable in production. Permission decisions may be collected
without a real executor but never reserve calls or imply work is safe to launch.
The local client must show concrete known effects and obtain actual user consent;
an AI-authored JSON allow decision is not proof of user identity.

Public escalate resolution is a record of a trusted local actor's choice, not a
multi-user identity system. The future lead adapter must supply provenance before
automatic resolutions; this slice tests that boundary with fixtures only. No CLI
accept, mark-complete, arbitrary result import or dynamic executor loading exists.

resolve-escalation infers actor=user for public controls; actor/lead_evidence_id are
not public input fields. Rationale is nonempty and bounded to 4,000 characters.
continue clears only a due escalation blocker and advances the boundary once;
block leaves the task blocked without advancing it. Neither launches a retry or
changes authority. Stale result digests fail stale_state. In all-approved mode,
public continue returns capability_unavailable; internal fixture resolution must
reference registered matching lead evidence. See data-model.md for history retention.

## Demo bootstrap exception

`python -m duet.execution demo --input <request.json>` accepts exactly operation_id
and destination, with no --session. Reject --session, expected_state_version,
executor settings, model settings and arbitrary commands. Validate input and output
parent before creating anything. Atomically create the destination with exist_ok=false
so concurrent/existing destinations cannot be overwritten. Construct only known
children: sample-project/, session/ and report.json. The session and target project
are siblings, never overlapping inputs. Use internal fixed fixture planning to create
a new schema-1 session at state_version=0, then consume the actual returned versions
through confirmation/approval/preview/prepare and the simulated execution journey.

Label the bootstrap response and all reports simulated=true; include the resulting
session path for inspection. operation_id identifies this bootstrap in its report,
not a pre-existing session operation. The no-overwrite rule takes precedence over
ordinary session replay: repeating demo for the same destination fails
operation_conflict, never resumes or repeats it. Partial output after failure remains
for inspection; another demo needs a fresh destination. No automatic cleanup/retry.

## Internal dispatch boundary

`ExecutionService.dispatch(request, *, executor)` is an internal injected boundary
for trusted deterministic tests/demo only in spec003. No production executor is
registered. A caller-provided class name, module path or shell snippet is not input.

Request adds action_id and optional retry_of/confirmed_uncertain_effects_digest.
Executor supplies immutable identity, supported kinds, capability identity and a
simulated-only flag verified by the demo's fixed registry. Steps:

1. Acquire attempt ownership, then session.lock; check replay/version, task exclusion,
   approved run freshness, dependencies, exact action and all capability/permission
   requirements. Denied, stale, unsupported and budget-exhausted requests launch
   nothing and reserve nothing.
2. Atomically consume any one-action grant, create attempt/operation, increment the
   correct session counter and save. No save means no launch. A reservation save
   with unknown result stops dispatch and needs inspection.
3. Release session.lock; final source check. Invoke fixture executor once if fresh.
   Save launch acknowledgement where observable; missing acknowledgement proves
   nothing after interruption. Final-check failure after reservation preserves usage.
4. Validate/store bounded evidence, then attach under session.lock with terminal,
   authority and stale-result guards. Never accept the task from its own reply.
5. Release owner lock. On failure/cancellation preserve reservations and evidence.

Executor request includes selected model/effort, immutable task/action scope and
attempt identities. Executors return data and usage, not commands or policy changes.
No lock waits for a model/user. State races return version/conflict errors. Bounded
source inspection may use existing timed Git reads under the transaction; this
latency limitation is distinct from executor waits.

## Error and inspection semantics

- Authority/readiness (exit 3): stale_state, stale_context, stale_approval,
  plan_approval_required, permission_required, permission_denied, dependency_waiting,
  capability_unavailable, budget_exhausted, escalation_required.
- Conflicts (exit 4): session_busy, task_busy, operation_conflict.
- Uncertain/external (exit 5): attempt_uncertain, evidence_unavailable,
  evidence_conflict, executor_failed. Never infer authentication from natural text.
- Input (exit 2): invalid_input, scope_unavailable, quota_exceeded.
- Storage (exit 6): invalid_state, unsupported_schema, upgrade_conflict.

Only busy errors are marked retryable control requests. retryable never grants
another model call. Known provider/authentication failures remain typed reasons
when evidence supplies them; otherwise unknown_agent_error.

show is observational: no dispatch, automatic retry or evidence attachment. Report
active owner status separately; explicit reconcile records abandonment/uncertainty
when owner absence is proven. Tokens/time aggregate across planning and execution
only where measurements cover all counted invocations; otherwise unknown plus
available per-attempt records. Always report project_execution_complete=false in
this feature and label all fixture outcomes simulated.

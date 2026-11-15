# Data Model: Build, Review and Correct a Task

Storage schema-4 migration, prepared loops and effect intents are implemented.
Steps, proposals, checks, reviews and acceptances still reject nonempty maps until
their strict lifecycle validators exist. No public build CLI or real dispatcher
exists yet. The lifecycle sections below describe the remaining target contract.
All maps reject unknown fields, duplicate/cross-task identities and dangling refs.
Use UUID hex for internal records, existing bounded identifiers for operations/tasks,
SHA-256 for content identities and repository-format-aware full Git object IDs.

## Migration and ownership

Continue reading schemas 1/2/3. Schema 4 includes existing execution/workspace maps
unchanged plus `build_state = {loops, steps, proposals, effects, checks, reviews,
acceptances}`. A schema-3 backup is saved before the single upgraded state save;
older sessions pass through existing upgrades. Conflicting backups fail unchanged.
Ordinary planning/configuration/workspace operations preserve schema 4 rather than
downgrading it. Existing fixture records retain their meaning.

New maps and their maximum counts: loops 32; steps 256; proposals 128; effects 256;
checks 256; reviews 128; acceptances 32. Shared agent attempts across planning,
fixture execution and build steps remain at most 256; session state remains 4 MiB.
No migration or quota reset clears counters/history.

## Loop

Fields: id, run_id, task_id, workspace_id, created_operation_id, created_at,
approval_id, approved_digest, settings_digest, source_context_digest,
confirmed_settings, workspace_policy_digest,
policy, policy_digest, stage, latest_builder_step_id, proposal_id, revision,
check_ids, review_ids, acceptance_id, acceptance_intent, inventory_artifact_id,
inventory_digest, blockers.

The current exact `policy` has required read_paths, checks and execution_policy;
optional context_limit (default/max 1 MiB), agent_seconds (default 90, max 900)
and check_seconds (default 60, max 120) are normalized before confirmation.
Read paths are at most 32 unique portable paths; checks select only registered IDs.
The confirmation separately binds approved writable policy, all required criterion
IDs/text, selected models/efforts, current permissions and truthful check risks.
confirmed_settings preserves the exact approved selection; workspace_policy_digest
binds the existing writable policy. Scope is intersected with run/workspace permissions,
never widened. Credentials/executable override paths are not policy fields.

Stages: ready, building, proposal_pending, effects_pending, candidate_pending,
checks_pending, review_pending, reviewing, changes_requested, waiting_input,
blocked, uncertain, accepted. These are loop projections, not proof of active
processes. One loop per run/task; at most one process/effect active per source
repository in this serial slice. Waiting loops release execution ownership.

Revision: `{kind: candidate|base, candidate_id: UUID|null, commit, tree,
content_digest}`. For base, use exact retained current parent with no new changes;
for candidate, verify existing immutable record. `source_context_digest` always
refers to original approved source, independently of the mutable task result.

## Agent step and accounting

Fields: id, loop_id, role (agy|codex), mode (real|fixture), purpose
(build|review|escalate), operation_id, reservation, model, effort,
adapter_identity, capability_digest, authority_digest, context_digest,
started_at, status, response_digest, evidence_id, usage, failure_code,
process_evidence_id. Nullable fields are explicit; no fabricated zero usage.

Each step also binds inventory_artifact_id/inventory_digest and its immutable
serialized context artifact. Save observed inventory before context assembly and
recheck before launch; do not refer to an unstored implied inventory. Evidence IDs
derive private paths internally and hash exact saved bytes.

Status: reserved -> running -> returned -> validated, or failed/uncertain/abandoned.
`validated` means protocol validated, not task accepted. Before any broker effect,
step must be terminal with conclusive stopped-process proof (fixtures explicitly
have no process). Missing output/cleanup after possible launch means uncertain.

One ordinal reservation per step in `duet/session.py` alongside existing attempts.
Validate role/counter uniqueness, total attempt quota and no double collection.
Usage: reported input/output tokens or null, observed elapsed seconds or null,
source (adapter|fixture|unavailable), availability reason, optional separately
reported thinking/cache totals. Do not add incompatible token categories together.

## Proposal and permissions

Fields: id, loop_id, builder_step_id, authority_digest, base_revision,
inventory_digest, operations, proposal_digest, required_categories,
decision (allowed|pending|denied|consumed), decision_operation_id,
created_at. No caller-selected actor or fabricated lead grants.

Operations: at most 16 per proposal, unique portable paths; each is
`{kind: write|delete, path, expected_sha256: hash|null, content: text|null}`.
Null old hash means absent new path; delete requires an existing allowed path and
null content. UTF-8 content: at most 256 KiB/file and 1 MiB total per proposal.
No NUL text, executable-mode change, link, directory replacement or binary edit.
Every path must intersect the fixed 004 edit/new/delete policy; do not broaden it.
Expected bytes/hashes are broker-observed, not supplied as authoritative by agents.

Validate complete batch, old content and inventory before the first effect and
again before each conditional write. Exact proposal consent grants only listed
effects once. Any denial wins; changed proposal requires a new decision.

## Effect journal and repository receipt

Current fields: operation_id, loop_id, run_id, task_id, workspace_id, kind
(inference|apply|check), request_digest, authority_digest, policy_digest, payload,
started_at, intent_digest, repository_token, status, phase, process_state,
process_evidence, result_digest, reason, completed_at. The immutable intent is
the first eleven fields through started_at; its digest and private artifact must
match the shared receipt. Payloads are exact:

- inference: step_id, role, purpose, context_digest, capability_digest;
- apply: proposal_digest, paths, before_inventory, after_inventory;
- check: check_id, definition_digest, revision_digest.

Inference/apply currently support pending intents and proven not-launched failure
only. Their executors remain disabled. The internal check journal can attach
trusted native process/cleanup evidence; it does not execute a check itself.
File-byte/path-effect artifacts and inference lifecycle records are later work.

Add receipt kind `inference` for repository-visible agent-step exclusion. It binds
step ID, authority/context/capability identity and trusted cleanup evidence, with
session intent then repository receipt before launch. Release short native locks
during inference; other interfaces observe the pending receipt and refuse launch
or mutation. Only its matching owner can finalize it after result/cleanup attachment.

New kinds are explicit extensions of the shared receipt validator, not disguised
create/capture/remove receipts. Pending/uncertain build effects participate in
every existing repository-wide mutation scan. Sequence: durable session intent,
repository receipt, effect, proven evidence, terminal session attachment, terminal
receipt. Locks retain repository -> root -> workspace -> short session order.

The common repository header is version 2 with a bounded receipt_tokens index
(at most 1,024 SHA-256 tokens, header at most 128 KiB). Register the token durably
before creating its receipt. A missing or unregistered receipt blocks every
session/work root. Legacy version-1 headers are read and upgraded on the next
registered operation, retaining all existing verified receipt history. This
detects subsequent loss; it cannot reconstruct receipts lost before that upgrade.

For file writes save original/new raw bytes privately and per-path observed
before/after evidence. Under cooperative ownership locks verify native file identity
and old hash, immediately recheck before atomic replacement, and create absent paths
exclusively. Preserve supported original file metadata. Atomic rename is not atomic
compare-hash-and-swap: a hostile external writer can race the last observation.
Stronger requested isolation is unavailable rather than claimed.
Do not infer atomic multi-file application. Incomplete/conflicting batches remain
uncertain; read-only reconciliation never executes remaining writes or rolls back.
Check processes use existing trusted runner cleanup evidence. Timeout/owner loss
alone is not cleanup proof. Missing repository receipts fail closed.

## Checks and review

Check definition: id, argv_profile, required_criterion_ids, execution_policy
(static|trusted-host|required-isolation), deadline_seconds, output_limit,
definition_digest. Concrete executables/environment come from a built-in trusted
registry; request JSON cannot supply argv/env/plugin paths. Initial profiles:
`python-syntax-v1` (parse scoped Python source without importing it),
`python-unittest-v1` (fixed candidate test discovery), `web-static-v1`
(bounded local markup/asset checks, no JavaScript execution). Functional web checks
requiring a browser/runtime remain unavailable unless a reviewed profile is added.

Registry commands use the pinned current Python executable and no shell.
python-unittest-v1 uses `-I -S -B -m unittest discover -s tests -t . -v` with cwd
derived as the owned task worktree, clean minimal environment and closed stdin.
It executes candidate code and requires trusted-host consent. Static profiles use
a packaged trusted check worker by absolute path under `-I -S -B`, bounded JSON
stdin for validated file lists, and never import project modules. These Python
flags do not provide an OS sandbox. All profiles use recorded deadline/output bounds.

Existing acceptance criteria are ordered strings. Derive criterion ID from task_id,
zero-based index and SHA-256 of the approved criterion UTF-8 text, joined by ':'. All task
criteria are required in 005. IDs bind the approved plan digest and cannot be
supplied/redefined by model or caller. Policy selects mandatory checks and evidence
relevance, but syntax success cannot automatically prove arbitrary functional
behavior. Codex separately assesses semantic criteria against exact source/evidence.

Check evidence: id, loop_id, revision, definition_digest, before/after inventories,
observed argv/executable identity/environment policy, exit, duration, output
hashes/artifact IDs, process cleanup proof, status, satisfied_criterion_ids.
Check definitions describe observations, not automatic functional verification.
Model text cannot waive required checks. Content-changing or incomplete-cleanup checks cannot satisfy
acceptance; preserve artifacts, expose the conflict, and require fresh capture.

Review context: exact revision, complete changed-path inventory, bounded raw
old/new text (not user-defined diff drivers), requirements/criteria, observed
checks, previous fixes, included/excluded paths, context_digest. At most 1 MiB
serialized context. Full mandatory changed text must fit or review is unavailable.
Follow-up reads: at most 16 paths, 256 KiB/file, within confirmed read policy and
candidate tree, never arbitrary host paths. Every subsequent invocation is charged.

Review record: id, step_id, loop_id, revision, context_digest, check_set_digest,
verdict (accepted|changes-requested|blocked), criterion_results, fixes,
limitations. Criterion result names
approved criterion ID, outcome (verified|failed|unverified), evidence IDs and reason.
At most 64 criterion results, 32 fixes/limitations, 4,000 chars per explanation.
Only validated matching changes-requested increments rejection count once.

Escalation is a separate validated response, not another review application. It
binds latest rejected review digest, decision (continue|block) and rationale. It
cannot accept work or increment rejection count. Existing task escalation history
retains its provenance; caller-authored data cannot impersonate lead evidence.

## Explicit inference retry

Only a tool-free inference step may be explicitly abandoned/retried. The trusted
user confirms an uncertainty digest binding original step/reservation/context,
unknown provider outcome and proven stopped-process evidence. First prove no live
descendants and no broker/file/check effect was part of that step. Save abandonment
and terminal failed inference receipt, retaining original usage and unknown outcome.
A later reply cannot attach to that abandoned step. A new step then needs a new
operation ID/reservation and rechecked authority/capability/budget. No preset
auto-confirms duplicate-spending uncertainty. Partial file/check effects cannot use
this path; missing cleanup or unresolved broker effects remain blocked.
Known failed terminal steps may be retried through a new ordinary authorized
invocation, never by replaying the original operation.

## Acceptance

Fields: id, loop_id, task_id, workspace_id, approval_id, authority_digest,
revision, builder_step_id, review_id, check_ids, evidence_digest,
created_operation_id, accepted_at. Immutable; one per loop.

At attachment verify current approval/source/settings, stopped owned processes,
no uncertain receipts, live workspace matching exact clean retained revision,
latest eligible candidate, matching checks/context and all required criteria
verified. The candidate remains unreviewed in its original record; this separate
receipt proves acceptance. The retained commit is the accepted local code result.
Extend task validation with mutually exclusive fixture-review or build-acceptance
provenance; projections mark real acceptance as simulated=false.

Accepted task metadata does not supply dependency code: real loops with any
dependency_ids remain blocked as dependency_base_unavailable until a future feature
materializes accepted bases. Project completion stays false; no integration claim.

Acceptance has no Git/file mutation. Before final attachment, save an immutable
acceptance_intent on the loop with preallocated acceptance ID, review/revision/
check identities and operation ID, then save private hashed receipt evidence.
Under repository/root/workspace ownership and a short session transaction,
revalidate freshness and attach acceptance/task/result atomically. show exposes
pending acceptance ID. reconcile(target_kind=acceptance) may attach matching saved
intent/evidence only after the same current validation, never launch a reviewer.
Stale authority or changed revision blocks attachment; missing evidence stays pending.
An already attached receipt replays without a second task update.

## Limits and failures

Agent response at most 2 MiB; process output at most 4 MiB; capability probe at most
40 seconds; agent deadline 1..900 seconds; check deadline 1..120 seconds. Lower
configured limits win. Reject the next effect before exceeding storage/artifact
quotas; do not truncate evidence. Per session, build artifacts total at most 128 MiB
and 2,048 files, with operation-private directories and size checks before creation.
Retain existing operation limit of 1,024 and workspace quotas. Raw artifacts are
never accepted by a public import endpoint. State/artifact hash mismatch blocks.

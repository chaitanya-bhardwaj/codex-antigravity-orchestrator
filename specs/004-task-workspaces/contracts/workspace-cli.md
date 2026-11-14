# Workspace Service and CLI Contract

show, preview-create, create, inspect, preview-capture, capture, reconcile, preview-remove and remove are implemented.
The fixed fresh-destination demo is also implemented. No command starts a builder,
accepts work, integrates a branch or publishes to a remote.

## Common rules

`python -m duet.workspaces <command> --session <directory> --input <request.json>`

All mutations require operation_id and expected_state_version, strict bounded
input and domain-qualified request digests (workspace.create, workspace.capture,
workspace.remove, workspace.reconcile). Replay the identical completed operation
before current-version checks. Reuse with different content is operation_conflict.
Pending/uncertain operations return workspace_uncertain, never repeat Git mutation.

Read-only commands take no operation_id: show takes no input, inspect takes only
workspace_id, and preview commands take the relevant proposed action fields plus
expected_state_version. Previews return current version, concrete resource effects,
required categories, blockers and confirmation_digest without saving authority or
creating repository coordination files. Confirmation does not independently prove
human identity: the trusted calling client must have actual user/session authority.

Interface schema_version stays 1, distinct from storage schema 3. Success includes
session_id, state_version, result and limitations. Errors retain the existing
code/message/retryable/affected_items/current_state_version envelope and exit-code
families 0/2/3/4/5/6. Private file contents/config values never appear in generic errors.

## Controls

| Command | Additional fields | Effect |
| --- | --- | --- |
| show | none | Saved workspaces, candidates, journal blockers and unchanged agent allowances; no Git mutation |
| inspect | workspace_id | Bounded live ownership/status/changes, candidates and inspection completeness |
| preview-create | run_id, task_id, workspace_id, policy | Verify ordinary repository/base/scope and display derived path/ref, copy/metadata effects and candidate-consent policy |
| create | run_id, task_id, workspace_id, policy, confirmed_digest | Recheck authority and consent, upgrade schema 2 if needed, save intent and create/materialize the owned worktree |
| preview-capture | workspace_id | Display exact parent, changed/included paths, content identity, required permissions and candidate attribution |
| capture | workspace_id, confirmed_digest | Record exact intent, create unreviewed commit and CAS only the task ref; no change creates no candidate |
| preview-remove | workspace_id | Inspect exact owned resources, cleanliness, retained history and current delete policy |
| remove | workspace_id, confirmed_digest | Confirmed clean inactive worktree removal; keep task ref/candidates/tombstone |
| reconcile | mutation_operation_id | Observe actual resources/evidence under ownership; attach proven outcome or retain uncertainty; no external retry/repair |
| demo | separate bootstrap request below | Disposable actual-file fixture journey, zero agents and no existing project target |

workspace_id is a client-generated UUID hex value chosen once for preview-create
and reused at create; it is not authority. Paths/refs are always derived from policy
and IDs. Invalid or previously occupied identifiers fail; no user-supplied Git ref
or arbitrary path is a mutation target. The full policy/types are defined in
[data-model.md](../data-model.md).

Read-only preview binds the observed root state (empty or root_id/header digest)
and repository identity. Expose root_id and repository_token in relevant results;
never accept them as caller authority. Full proof and receipt ordering are in
[ownership-protocol.md](ownership-protocol.md); command/config forms are fixed in
[git-profile.md](git-profile.md), including approval inspection's Git queries.

## Authority and permission semantics

Create/capture require ExecutionService's exact current run approval/source/settings
checks, eligible task status, no active/uncertain overlapping agent/workspace work,
and matching repository/base/profile. Control categories:

- create: read/edit, with the explained scoped branch/worktree metadata effects.
- capture: read/edit/commit, plus delete for captured path removals and the workspace's
  candidate_commits policy. Explicit denial always wins over any confirmation.
- remove: read/delete and exact owned-resource confirmation even in all-approved mode.

Ask categories require actual explicit consent for that concrete operation. Allow
categories remain subject to all other checks. Trusted clients may submit creation/
capture confirmations covered by already explained run setup/preapproval; the API
does not mandate a new human prompt for every internal request. It cannot fabricate
user consent from model text or widen scope to an undisplayed base/path. Cleanup
always binds the current concrete resources and retained revisions.

Inspection/reconciliation must remain possible for a stale run. Clean removal may
use current effective delete authority and exact teardown confirmation instead of
the old plan approval. It cannot accept work, retarget a workspace, remove dirty
content or renew execution authority. Original source edits remain untouched.

## Bounded Git effects and lifecycle

1. Read-only preflight resolves canonical repository/common metadata, object format,
   clean committed base, approved source bytes and supported checkout configuration.
   Refuse source/session/work_root overlap and unsupported automation.
2. Validate confirmation and current version before allocating new coordination
   metadata. Acquire repository -> root -> workspace -> session ownership; recheck all
   preconditions. Save exact pending intent/exclusion in the shared snapshot.
3. Release session.lock, durably persist the common-directory mutation receipt, then
   perform only the allowlisted bounded Git phase and write
   private evidence. Retain repository/workspace ownership across mutation.
4. Attach verified effects under session.lock by immutable operation/resource
   identity. Unrelated state-version advances do not discard valid evidence; stale
   approval blocks future use without erasing what Git actually did.
5. Finalize the repository receipt only after matching durable session result and
   verified process cleanup. Release owners. Unknown outcomes/timeouts retain
   cross-session evidence and mutation exclusion even when the native lock is free.
   Neither repeat requests nor a missing process result grant another execution.

Create uses a new task ref at the pinned full base, locked no-checkout worktree,
verified ownership record and controlled materialization. No -B/--force/fetch.
Capture reads stored allowed bytes into a private index, writes raw blobs/tree and
one-parent commit, journals its expected identity, CAS-updates the owned task ref,
then conditionally syncs only that task's index. Never git add -A or source-index use.
Removal verifies ignored as well as tracked/untracked content, unlocks only its own
registration and uses ordinary Git removal; never force-remove or prune branches.

No persistent general launch token is returned. FileLock coordinates Duet clients;
it cannot freeze an external editor or arbitrary Git process. The native filesystem,
Git executable/toolchain and trusted caller remain part of the trusted host.

## Inspection and errors

Inspection returns recorded/current base and tip, branch/path/registration identities,
owner status, changed paths since current_parent and original_base, candidate list,
authority_current, blockers and inspection_complete. Binary/oversized/unsupported
data must be labeled explicitly. An incomplete inventory never means clean.

Additional typed codes:

- exit 2: invalid_input, scope_unavailable, quota_exceeded, path_unsupported.
- exit 3: stale_state/context/approval, plan_approval_required, permission_required/
  denied, dependency_waiting, workspace_dirty, workspace_staged, unsupported_repository,
  capability_unavailable, ownership_mismatch, task_terminal.
- exit 4: session_busy, repository_busy, root_busy, workspace_busy, operation_conflict,
  resource_conflict, workspace_exists.
- exit 5: workspace_uncertain, repository_uncertain, git_failed, deadline_exceeded, evidence_conflict.
- exit 6: invalid_state, unsupported_schema, upgrade_conflict.

Only busy control failures are retryable. This never authorizes repeating an
uncertain Git phase. All responses report real_builder_available=false and
project_execution_complete=false; a saved candidate always has review_status=unreviewed.

reconcile returns reconciled and classification plus structured blockers. A successful
CLI response may report reconciled=false: it saved a conservative inspection outcome,
without clearing uncertainty. Missing receipts/process proof, partial registrations,
unexpected refs, changed content and incomplete index synchronization remain blocked.
Known unpublished capture objects can be retained with a failed operation, without
changing the ref or claiming loose-object durability. A complete matching candidate
is attached once; an older operation cannot reset a newer candidate.

Reconciliation has its own replayable operation ID. It can finish a matching terminal
session/pending-repository save gap with proven resources and cleanup evidence. It
does not repair files, retry Git or renew stale execution authority. A further save
failure can leave the repository marker pending; use show and a new reconciliation
request, not blind replay of the original Git action. Saved replay is a historical
result, not a live guarantee that repository exclusion has since cleared.

repository_uncertain identifies the blocking repository token/session/operation and
process-proof availability without reading arbitrary foreign source/config contents.
Only reconciliation through the originating verified session can finalize its
receipt. A missing session is a blocker, not permission for another session to clear
it. There is no take-over/force-clear command. Read-only show/inspect report the blocker
without claiming that an unowned or partially initialized root is safe to reuse.

## Demo bootstrap exception

`python -m duet.workspaces demo --input <request.json>` takes exactly operation_id
and destination, with no --session or expected version. Require an existing parent
and a fresh destination; reject unknown commands/settings/executables and existing
or partially failed outputs. Create only owned source/, session/, work-root/ and
report.json siblings. Initialize/commit the disposable fixture only, bootstrap an
approved deterministic plan/run and then exercise actual worktree/candidate operations.

Record simulated_lead=true, actual_git=true, agent_calls=0, source/index/starting-ref
preservation, exact candidates and retained cleanup history. No simulated reviewer
acceptance is necessary. Repeating the bootstrap refuses existing output; it never
resumes, overwrites or recursively deletes an old demo.

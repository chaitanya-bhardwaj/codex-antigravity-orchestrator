# Workspace Data Model

Normative detail contracts: [ownership/recovery](contracts/ownership-protocol.md)
and [controlled Git profile](contracts/git-profile.md). These supplement the records
below; a native lock without the durable repository receipts is insufficient.

Storage schema 3 supports creation, unreviewed candidates and evidence-based recovery;
removal remains an implementation contract. Duet digests use
canonical digest version 1. Git object IDs are separate typed values: object_format
sha1/sha256 plus a full 40/64-character lowercase hexadecimal ID, verified as the
expected commit/tree/blob type. Never validate a Git ID using execution.models.sha.

## Session extension and upgrade

Schema 3 retains every schema-2 field and adds workspace_state with records,
candidates and mutations maps. Session operations/state_version remain shared.
The agent attempt maps and cumulative usage are unchanged. Workspace elapsed time
is not agent usage. Read schemas 1/2 unchanged; workspace creation requires an
approved execution run, so it upgrades only schema 2 to 3 on confirmed creation.
Preserve original schema-2 bytes in state.schema2.backup.json before the main save;
backup mismatch/failure blocks replacement. Keep the earlier schema-1 backup.

Store validation must explicitly support schemas 1/2/3 and preserve all namespaces.
ExecutionService.prepare and Store.upgrade must treat schema 3 as already upgraded,
not reset it to schema 2. Planning content digests exclude the new history. Upgrade
and creation intent commit together, before external Git mutation.

## RepositoryIdentity and controlled Git profile

Fields: canonical project_root, common_git_dir, original_git_dir, starting_ref,
base_commit, object_format, git_executable_identity, profile_version and
configuration_digest, plus the immutable repository_id when initialized. Compare canonical locations and actual registration on every
mutation; pathname equality alone is not ownership. Starting project must be the
main repository top level, with a normal .git directory and an attached local branch.

Initial unsupported cases: unborn/detached/shallow/partial repositories, alternates,
submodules/gitlinks, sparse checkout, custom worktree configuration, tracked symlinks,
reparse-point paths, attributes/filter drivers or incompatible checkout conversions.
Reject unrecognized repository extensions and unsupported object formats. Global
settings are ignored for these operations; required capabilities are probed rather
than inferred solely from Git's version string. No implicit fetch/tool installation.

The runner has a fixed argv allowlist, no shell or user command aliases, bounded
stdin/stdout/stderr and deadlines. Drop inherited GIT_* variables; select empty
global/system configuration, an owned empty hooks directory and explicit overrides
for fsmonitor, line-ending conversion, signing, external diffs and auto-maintenance.
Use no-lazy-fetch and protocol denial. Read effective configuration names/includes
and bounded tree inventory to reject unsupported automation; hash needed private
configuration evidence without logging secret-bearing raw config values.

Checkout uses raw committed bytes under this profile. Approved selected-file hashes
must match their committed blobs before creation; a clean converted checkout that
cannot reproduce those bytes is blocked, not rewritten. Existing executable modes
may be preserved; executable-mode changes, new executable files and symlinks are
unsupported initially. New candidate files use regular mode 100644.

## WorkspacePolicy and WorkspaceRecord

Policy: work_root (explicit canonical unsynced local directory), edit_paths,
new_paths and delete_paths (unique literal relative paths), plus candidate_commits
(ask/allow/deny, default ask). This consent can restrict but never override the
session commit permission; ask requires exact one-operation consent. edit_paths
must exist in the base, new_paths must not, and delete_paths must be a subset of
edit_paths. Up to 32 unique paths in the combined union, each at most 512 UTF-8 bytes.
No wildcard/directory-wide edit permission. Paths must be portable UTF-8, contained,
non-secret/excluded names, with no traversal, control characters, reserved Windows
components or case-fold collisions. No symlink/junction ancestors. Entire committed
base checkout is explained separately from the narrower candidate-write allowlist.

Reuse a deterministic private-path name guard: any component starting with .env,
or equal case-insensitively to credentials, secrets, id_rsa, id_ed25519, .git,
.duet-local, .codex, .claude, .agents or .specify cannot be an edit/new/delete path.
This is an exclusion rule, not a claim to detect secrets in arbitrary file content.

Record fields: id (generated UUID hex), session_id, run_id, task_id, repository,
policy, policy_digest, authority_digest, base_commit (immutable), current_parent,
task_ref, work_root, path, worktree_git_dir, registration_digest, ownership_digest,
created_operation_id, created_at, lifecycle, candidate_ids, active_mutation_id,
last_known_index_digest and blockers. At most one nonremoved workspace per run/task.
Each work_root is a dedicated empty or previously validated Duet-owned root.

Persist root_id, root_header_digest and root_directory_identity in each workspace
record, and root/repository identity in its external slot proof. The versioned
.duet-root.json, namespace rules, cross-repository root lock, exclusive initialization
and copied-header rejection are defined in ownership-protocol.md. Root metadata alone
never authorizes adopting a task worktree or deleting content.

Paths/refs are derived, never arbitrary mutation targets: work_root/w-<workspace_id>
and refs/heads/duet/<session_id>/<workspace_id>. Existing destination/ref is a conflict,
never adopted. Ownership includes an external root-side record under
.duet-ownership/<workspace_id>.json, the generated Git lock reason
duet:<session_id>:<workspace_id>, exact registration/git-dir association and journal.
Ownership files never live in task source or candidate trees.

Source project, session and work_root must be mutually nonoverlapping. Validate
canonical paths again at action time and block missing/moved/ambiguous roots.
Do not recursively delete a supplied path. Git common metadata effects are explained
in confirmation; unrelated refs/indexes and starting source files are not targets.

Lifecycle: creating -> ready -> capturing -> ready; ready -> removing -> removed.
Any incomplete external mutation may become uncertain/blocked. Inspection projects
stale approval as blocked without rewriting recorded identities. Removed is terminal;
candidate/ref history remains. A candidate never changes task.phase or dependencies.

## CandidateRecord and captured manifest

Candidate fields: id, workspace_id, run_id, task_id, original_base, parent_commit,
commit_id, tree_id, content_digest, changed_paths, operation_id, created_at,
review_status=unreviewed. Candidate records are immutable. Parent is the current
recorded candidate tip, initially base_commit; it is not reset to the original base.
No-change requests record a no_change operation without creating a candidate.

Before capture, require the owned branch/HEAD/current_parent relationship and a
workspace index matching that parent. User-staged changes in a task workspace are
reported as an unsupported staged state, never silently unstaged or overwritten.
Every changed/new/deleted path must be within policy; unknown/private/ignored paths
block capture rather than being silently partially included. Unchanged excluded
base content is not staged as a new edit. Include delete permission for deletions.

Captured manifest: ordered path, change kind, mode, raw byte count, SHA-256 and Git
blob ID or explicit deletion. Save bounded private captured bytes for only these
paths. Recheck file identity/content and parent/index before changing a ref.
Create a private index seeded from parent, insert raw blobs or deletions, write the
tree and create one-parent commit. Never use the starting index or git add -A.

Commit author/committer identity and timestamp/message are fixed in the intent;
default attribution is a displayed generic Duet checkpoint identity, not inferred
personal global config. No signing or hooks. Journal the expected commit before
updating only task_ref with expected-old current_parent. Synchronize only the task
index afterward, conditioned on its saved index identity; never overwrite an external
staged edit. An interrupted post-ref index sync remains an explicit recovery phase.

Raw file changes after capture never change the saved candidate. Observed concurrent
changes during mutation block attachment or retain uncertainty; outside writers cannot
be frozen by these locks. Do not advertise an atomic filesystem snapshot.

## WorkspaceMutation journal and ownership

Fields: operation_id, request_digest, kind (create/capture/remove), workspace_id,
run_id, task_id, authority_digest, policy_digest, permission_categories,
resource_preconditions, confirmed_digest, status, phase, started_at, evidence_ids,
optional expected_tree/commit, result_digest, completed_at and reason. Shared session
operations points to this record and its final response. Pending responses never
authorize replaying Git commands. Reconciliation is a new explicit control request.

Also bind repository_token, repository_id, root_id and process_evidence. Before Git
effects, create the matching durable common-directory mutation receipt. Every session
checks all nonterminal receipts, including foreign sessions/different work roots;
lost native ownership does not release this logical exclusion. Terminal session
attachment precedes terminal repository receipt finalization. Reconciliation must
verify both metadata stores and stopped-process evidence, not merely acquire a lock.

Statuses: pending/running/completed/no_change/failed/uncertain. Failed means a verified
known outcome, not an assumption from process exit status. Track phases before and
after registration, materialization, object creation, ref CAS, index synchronization,
unlock and removal. Large artifacts live privately under workspace-operations/<id>/;
store only bounded identities/summaries in the session. No raw credentials/config logs.

Lock order: verified common_git_dir/duet-workspaces.lock -> work_root/.duet-root.lock
-> per-workspace owner lock outside task sources -> session.lock. Confirm authority before creating a new
coordination namespace; then recheck under locks. Internal coordination files are
not a promise of zero filesystem writes on failed races; no project file/ref mutation
may occur after failed authority. Never hold session.lock across a mutating Git process.

Save intent and task/workspace exclusion under session.lock. Existing execution
dispatch must reject an active/uncertain workspace mutation. Conversely create/capture
reject active/uncertain agent attempts and ineligible tasks. Cleanup also rejects an
active owner but may remove a terminal task's clean retained workspace. Unrelated
session version advances do not defeat matching result attachment; identities and
authority determine whether the resulting resource can be used for new work.

## Reconciliation and clean teardown

Reconcile acquires the same ownership locks, observes Git and validates immutable
intent/resource/evidence identities. It launches no agent and does not retry external
Git mutations. Fully matching completed effects attach once. Conflicts retain
uncertainty and files. A created branch without sufficient worktree ownership proof
is a partial resource, not a workspace to adopt or force-delete.

Its own bounded coordination metadata may be finalized only with matching journal,
repository receipt, actual resources and conclusive process cleanup evidence. A
missing session/unknown child process leaves repository_uncertain for every session.
No force-clear marker or missing-PID assumption is allowed.

For capture, the owned ref at the expected new commit establishes publication;
verify parent/tree and index-sync phase before ready. If the ref stayed at the old
parent, report an unpublished result/retained objects without a new candidate tip.
Loose objects may exist; do not claim there were no effects or that external garbage
collection cannot remove unpublished objects. Unexpected ref values remain blocked.

For removal, require exact resource confirmation, current delete permission,
no active/uncertain overlapping work, stable ownership/expected tip, a clean index,
and zero untracked or ignored content. Unlock only the recorded owned Git lock, then
use normal worktree removal without force. Retain task ref, candidate history and
the ownership tombstone. Missing directory/registration after interruption counts as
removed only when the full intent and retained ref identity match. Partial unlock
or registration loss stays blocked for inspection; no automatic repair/prune.

Inspection/reconciliation work even after the old plan becomes stale. New creation
and capture require current _approved authority. Clean teardown is narrowly confirmed
under current delete settings and exact owned resources, not a renewal of the old
plan; it cannot delete dirty content, retarget work or enable an agent.

## Explicit bounds and limitations

Retain 4 MiB exact serialized session size and 1,024 global control operations.
Allow at most 32 workspace records, 256 candidates and 256 mutation records per
session, including retained history. No pruning/reset to gain space or call allowance.
Preflight inventory: 5,000 tracked files, 8 MiB per file, 128 MiB total; reject larger
repositories rather than partially checking them. At most 32 changed paths and
128 MiB captured bytes per operation. Inventory output <=4 MiB; blob output <=8 MiB;
generic diagnostics <=64 KiB. Each Git process <=30 seconds; a mutation has a
120-second total deadline. Timeouts preserve potential effects, never imply rollback.

Additional shared-control bounds: 1,024 repository receipts of at most 16 KiB each;
work-root header <=4 KiB, at most 1,024 root slots of <=8 KiB each. Retain terminal
records; refuse quota exhaustion without pruning/reset. These limits do not increase
the 4 MiB session snapshot quota or confer additional agent allowance.

Use local native filesystems and one trusted local user. Duet locks coordinate
cooperating controls; they do not exclude arbitrary external editors/Git processes,
prevent OS/network access, enforce disk quotas or guarantee power-loss durability.
Unexpected external interference blocks operations where observed. Native tests
must distinguish those limits from tested permission and ownership checks.

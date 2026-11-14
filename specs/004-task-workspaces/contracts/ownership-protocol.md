# Repository and Work-Root Ownership Protocol

Proposed implementation contract, version 1. This closes the cross-session crash
gap; OS locks alone are not durable evidence of completed Git work.

## Repository-wide records

Keep the existing common_git_dir/duet-workspaces.lock as the native repository lock.
Under common_git_dir/duet-workspaces/, persist:

- repository.json: version=1, kind=duet-repository, repository_id (UUID hex), canonical
  common_git_dir, object_format, created_at. Immutable after initialization.
  Include created_by_session and created_by_operation for initialization provenance.
- mutations/<token>.json: version=1, repository_id, token, session_id, session_root,
  workspace_id, operation_id, request_digest, intent_digest, kind, phase, status,
  expected_resources, process_state, process_evidence, result_digest, updated_at.

token is canonical SHA-256 of session_id, operation_id and request_digest; filenames
are derived, not caller-supplied. Each receipt is <=16 KiB; at most 1,024 receipts
per repository, including terminal history. Parse the bounded directory inventory
under the repository lock. Unknown entries, malformed receipts, duplicate identities,
wrong repository headers or quota exhaustion block mutation; never overwrite/adopt
an unrelated control directory or prune history automatically.

status is pending/running/uncertain/completed/no_change/failed. The last three are
terminal only after the stated outcome has been verified. Terminal receipts retain
result identity and are immutable. Receipts contain private paths/identities, not
source bytes, credentials or complete command output; Git metadata is not published.

Before any new workspace Git mutation, EVERY session scans these receipts. Any
nonterminal receipt, from any session or work_root, blocks new repository mutations
with repository_uncertain. A new session cannot ignore a foreign journal merely
because it can acquire the now-free native lock. No force-clear/takeover command.
Read-only inspection remains available and identifies the blocking operation.

## Intent and effect ordering

After ordinary preflight/permission checks, use repository -> root -> workspace ->
session lock order. No operation may acquire a second repository lock while holding
a root/workspace lock. Under the short session transaction, save the pending intent,
request replay slot and task/workspace exclusion. Release session.lock; durably create
the matching pending repository receipt BEFORE starting any mutating Git subprocess.
Both stores must agree on token and intent_digest. Failure of either save prevents
Git launch. An orphan session intent before receipt creation is not launch authority.

Before each mutating subprocess, persist process_state=may_run and its phase. Record
the observed native process ownership identity after launch where possible. A verified
runner cleanup/exit receipt can establish stopped; missing acknowledgement is unknown.
PID absence, timeout, elapsed time, disappearance of the Python parent, or acquiring
FileLock alone is NOT sufficient proof that all owned Git processes stopped.

process_state is not_started/may_run/running/stopped/unknown. process_evidence is a
trusted runner record containing command_id, runner/profile identity, executable
digest, owner nonce, available native process/job/group identity and cleanup receipt
digest. It is never caller-authored JSON. The native adapter must establish stopped
for all owned subprocesses; a bare PID/liveness check does not satisfy it. If a
platform cannot establish that proof after owner loss, reconciliation remains blocked.

After Git effects finish, verify resources and process cleanup, durably attach the
result in session state, THEN mark the repository receipt terminal with the matching
result_digest. A crash before that final marker leaves the whole repository blocked,
even if session state already records completion. It does not permit another mutation.
The marker preserves this exclusion when the original session is temporarily absent.

Reconciliation may read the verified originating session/evidence and update Duet's
own metadata under the same locks. It never reruns Git mutations. A matching completed
session outcome plus resource proof and conclusive stopped-process evidence can
finalize its repository receipt once. Conversely, a terminal receipt can support
reattaching a matching session result; conflicts never overwrite either history.
If the session or process proof is unavailable, retain repository_uncertain and
report manual attention. Independent supervision/forceful recovery is not added here.

No external Git effect is atomic with these two metadata saves. A partial save is
handled by conservative exclusion and reconciliation, not an exactly-once claim.

## Immutable work-root identity

work_root must already exist as a native directory. Before first use it must be
empty. After explicit creation confirmation, atomically create .duet-root.json with
exclusive-create semantics and persist it before allocating task resources:

version=1, kind=duet-work-root, root_id (new UUID hex), canonical_root,
directory_identity (device/inode or validated native file ID), created_by_session,
created_by_operation, creator_repository_id, creator_common_git_dir, creation_token,
created_at. This header is immutable and <=4 KiB. Missing,
partial or conflicting headers in a nonempty root are ownership_mismatch; no repair
or adoption by filename. A preview for an empty root cannot authorize reuse of a
different root/header created concurrently by another operation.

After a valid header exists, .duet-root.lock coordinates namespace allocation/removal
across repositories sharing that root. Header creation itself uses exclusive creation
so two repositories cannot initialize it differently. Each operation rechecks root
identity after acquiring the root lock. A partially initialized root remains blocked;
control locks do not authorize overwriting it.

For first-root initialization, persist the intended root_id and empty-root precondition
in session intent and the repository receipt BEFORE writing its header. This may take
a short repository -> session transaction before root/workspace locks exist; release
session.lock completely before acquiring those outer locks. Then create the root
header exclusively, acquire root/workspace ownership and recheck/update the original
intent. No outer lock is ever acquired while holding session.lock. No Git mutation
starts until the full lock chain and both durable intent records are established.

Reused roots must also match their creator repository header and a terminal creation
receipt containing the same root/header/directory identity proof. A verified failed
workspace creation may still retain a successfully claimed root; the receipt must
say so explicitly. Pending/missing/conflicting creator proof blocks cross-repository
root reuse. Read only fixed bounded coordinator records, never arbitrary foreign
source/config files; do not acquire another repository lock during namespace checks.
Unknown creator state is ownership uncertainty, not a reason to initialize over it.

Permitted root entries are .duet-root.json, .duet-root.lock, .duet-ownership/, and
w-<UUID> directories with corresponding owned slot records. Reject symlinks/junctions,
unknown entries, missing/malformed slot records, path mismatches and replaced directory
identities; never delete unexpected entries to make a root reusable. Validate namespace
structure without acquiring another repository's lock. Cap root slots at 1,024 and
each slot record at 8 KiB; no automatic pruning.

Originating-session reconciliation may inspect its own pending creator receipt only
after matching the immutable intent and conclusive cleanup evidence. This permits
read-only proof of already established resources; it never grants root reuse, a new
Git write or a repair. New create/capture operations still require terminal creator
proof. Missing or conflicting evidence retains the repository-wide exclusion.

## Workspace slot proof

.duet-ownership/<workspace_id>.json contains version=1, root_id, header_digest,
workspace_id, session_id, run_id, task_id, repository_id, canonical common_git_dir,
derived task_ref/path, creation_token and nonce. All IDs/paths match the immutable
session record, root header and original creation journal. A root header grants only
namespace identity, not project, task, cleanup or agent authority.

Before mutating an existing workspace, additionally verify its actual .git pointer,
registered worktree git-dir/path, owned task ref/tip, and expected Git lock reason.
Copied headers/slot files alone cannot establish that proof. Removed worktrees keep
their slot tombstone and candidate history; an absent directory is valid only with
a verified removed record, not silent reclamation of an occupied identifier.

During proven removal recovery, exact path/registration/git-dir absence and the
retained expected ref may be checked against the original untombstoned slot. Only
matching stopped-process evidence permits final metadata attachment and the removed
tombstone. Ordinary root reuse still rejects an absent untombstoned working copy.
Partial unlock never authorizes relocking, force removal or a retry implicitly.

Creation preview binds canonical root, observed directory identity and either
empty-root state or existing root_id/header_digest. Capture/removal previews bind
the same root identity plus exact slot, repository and current resource preconditions.
At every stage session/project/root must remain nonoverlapping. These are trusted-local
ownership checks, not protection against malicious modification by the same OS user.

## Required failure proofs

Test parent loss while a Git child may still be alive, pending receipt with missing
session, session-terminal/receipt-pending save loss, conflicting terminal receipts,
two sessions with different roots, and a third session trying to mutate the repository.
All must block until the exact proof is available. Test root-init contention across
two repositories, copied/wrong-version headers, orphan slots, unknown files and
replaced roots without modifying unrelated paths or starting branches.

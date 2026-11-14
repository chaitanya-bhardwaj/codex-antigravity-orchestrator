# Task Workspace Validation Guide

**Status**: All workspace lifecycle controls and the fixed actual-Git offline demo are implemented.
Final native-matrix verification is recorded in docs/validation.md.
No live agent or remote repository access is needed or authorized by these controls.

## Foundation checkpoint

Schema-3 storage/upgrade, approval/exclusion checks, bounded ownership records,
controlled inspection and durable two-store mutation helpers have native tests.
Worktree registration/materialization use the journal and native cleanup proof.
Creation saves exact session/run/task, root, branch, base and slot identities;
readiness does not accept a task or start an agent. Full command/capability coverage,
real integrated building remains a later feature.

## Prerequisites

Use a native local unsynced filesystem, Git with the required capability checks,
and the project's Python environment. Initial repositories need a committed base,
clean tracked starting files and supported checkout configuration. Do not apply
these fixture instructions to an existing user project. MCP and Spec Kit are not
runtime requirements. See the [contract](contracts/workspace-cli.md) and
[data model](data-model.md) for precise authority, retention and scope rules.

## Current creation controls

Use an already approved execution run from the planning/execution CLI. Inspect that
run to choose an eligible task. The work root must already exist, be empty or
provably Duet-owned, and be separate from both source and session storage.

The commands below are Windows examples. Replace the example absolute paths and
run/task IDs with your own. Linux uses native absolute paths instead.

```powershell
python -m duet.workspaces show --session C:/duet-runs/session
python -m duet.workspaces preview-create --session C:/duet-runs/session --input preview.json
python -m duet.workspaces create --session C:/duet-runs/session --input create.json
```

Example preview input shape:

```json
{
  "expected_state_version": 12,
  "run_id": "existing-approved-run-id",
  "task_id": "T1",
  "workspace_id": "0123456789abcdef0123456789abcdef",
  "policy": {
    "work_root": "C:/duet-workspaces/task-root",
    "edit_paths": ["main.py"],
    "new_paths": [],
    "delete_paths": [],
    "candidate_commits": "ask"
  }
}
```

Choose a fresh UUID hex workspace_id once, and reuse it for confirmation. Use the
current state_version from show. Preview copies no project files and creates no
repository coordination records. It displays the exact base, path/ref, whole-base
copy, permissions and local metadata effects, plus result.confirmation_digest.

For create.json, copy the same input and add a fresh operation_id plus
confirmed_digest equal to that displayed digest. The trusted client must have
actual permission for the displayed operation; a digest does not prove human identity.
Explicit denies win. If state/scope changes, inspect and preview again.

Successful creation returns the workspace_id/path/ref/base and saves a ready record
under storage schema 3. The interface stays schema 1. show reads saved progress,
usage and blockers; it is not a live diff inspection. Identical completed create
requests replay their original response before version checks. An uncertain request
cannot be retried as new Git work. Preserve partial folders, branches and metadata;
use explicit reconciliation to establish known outcomes before considering clean teardown.

## Inspect and save a candidate

Use the returned workspace_id to inspect the actual task files. inspect.json contains
only workspace_id. Inspection reports changes since the latest candidate and original
base, binary markers, ownership and authority_current. An incomplete inspection
returns inspection_complete=false and blockers; it never reports an empty clean diff.

```powershell
python -m duet.workspaces inspect --session C:/duet-runs/session --input inspect.json
python -m duet.workspaces preview-capture --session C:/duet-runs/session --input preview-capture.json
python -m duet.workspaces capture --session C:/duet-runs/session --input capture.json
```

preview-capture.json contains workspace_id and the current expected_state_version.
It displays exact changes, parent, content/index identities, required categories
and the fixed Duet checkpoint attribution. For capture.json add a fresh operation_id
and confirmed_digest equal to result.confirmation_digest. Confirmation must be
covered by actual session authority. Changes after preview require a new preview.

Capture saves allowed raw bytes through a private index, creates a one-parent commit
and moves only the task branch. The original source/index/branch remain untouched.
New files must be explicitly listed in policy; unknown, private, ignored, oversized,
unsupported or staged content blocks capture. Deletions require both path scope and
delete permission. Current explicit denies override confirmation.

The returned candidate is unreviewed. A later capture uses it as parent, preserving
earlier candidates. An unchanged capture records no_change without another commit.
Exact completed requests replay without running Git again. An interruption retains
uncertainty and files; use the reconciliation control described below.

No builder, candidate acceptance, merge, push, deployment or OS sandbox is provided.

## Reconcile an interruption

Read show's mutation history and repository blockers. The recovery projection reports
saved phase and cleanup availability; it does not itself prove that an effect finished.
Create reconcile.json with a fresh operation_id, the current expected_state_version,
and mutation_operation_id identifying the original interrupted operation.

```powershell
python -m duet.workspaces reconcile --session C:/duet-runs/session --input reconcile.json
```

Check result.reconciled and result.classification. Proven creation/capture completion
is attached without Git writes. Unpublished objects may be retained with a known
failed capture. Partial or conflicting files, missing process proof and incomplete
index synchronization remain blocked. Nothing is force-cleaned or retried. Read-only
recovery is allowed with stale plan/source authority when current read permission and
the controlled Git/ownership checks still hold. It never authorizes another build.

Identical reconciliation requests replay the saved result. To inspect changed evidence
later, use a new operation ID and current version. A terminal session outcome can be
proven while the repository marker still needs finalization after a save failure;
show remains the place to check current repository blockers.

## Remove a clean owned copy

preview-remove.json takes workspace_id and the current expected_state_version. It
shows the exact folder/registration to remove and branch/candidate history retained.
For remove.json, add a fresh operation_id and the returned confirmed_digest.

```powershell
python -m duet.workspaces preview-remove --session C:/duet-runs/session --input preview-remove.json
python -m duet.workspaces remove --session C:/duet-runs/session --input remove.json
```

Both presets require concrete-resource confirmation. Current read/delete permission
is checked independently of old build approval. This permits clean teardown of stale
or terminal tasks without authorizing another build. Dirty/staged/untracked/ignored,
active, uncertain or unowned copies are refused. Removal never forces, prunes, deletes
branches or discards unknown files. The root, ref, candidates and tombstone remain.

An interruption after unlock stays blocked without relocking or retrying. Proven
complete removal can be reconciled from matching absence and stopped-process evidence.
inspect on a removed record verifies retained history/absence and returns
live_working_copy=false with no live file diff; it does not invent a clean working tree.

## Run the offline workspace demo

```powershell
python -m duet.workspaces demo --input .duet-local/workspace-demo-request.json
```

The file contains exactly operation_id and destination. Choose a fresh absolute
destination on local temporary/dedicated storage; the parent must already exist.
Do not pass --session or an expected version to this bootstrap. Its fixture creates
a disposable committed source repository, sibling session and work-root. Existing
output is refused, including partial output from a failed run.

Example request file (the parent C:/DuetDemos must already exist, and first must not):

```json
{
  "operation_id": "workspace-demo-first",
  "destination": "C:/DuetDemos/first"
}
```

On Linux, choose a fresh native absolute destination such as /tmp/duet-workspace-first.
The same module command accepts the request. Keep request and output files private.

The report shows actual_git=true, simulated_lead=true and agent_calls=0. It includes
exact candidate base/task/parent/tree/content identity, preserved source/index/starting
refs, two independent copies, retained refs and clean-copy removal. Simulated planning
reservations are displayed separately; no ledger is reset and no model service is
invoked. This demonstrates workspace mechanics, not a real builder or accepted project.

## Acceptance journey

1. Create a disposable ordinary repository with an existing committed regular-file
   base. Add unrelated untracked/ignored sentinel files to the starting folder.
   Record all user file bytes, starting index bytes, branch head and agent usage.
2. Create/approve a deterministic plan/run containing two independent tasks. Preview
   explicit workspace policies and create two distinct owned worktrees/branches.
   Replay one completed creation and verify no extra path/ref or call reservation.
3. Edit an allowed file only in the first task workspace. Verify the second and the
   starting folder remain unchanged, including sentinels/index/starting user refs.
4. Preview the exact scoped candidate, confirm commit permission and capture it.
   Compare its raw committed bytes and parent with the preview. Assert unreviewed,
   zero task acceptance and no integration. Replay capture without a second commit.
5. Edit again: previous candidate identity stays fixed and new changes appear
   separately. No-change capture creates no revision. Unknown/new/private/ignored
   files and staged or out-of-scope changes block candidate capture.
6. Interrupt create/materialization, commit-object creation, CAS, index sync and
   removal at meaningful boundaries. Reopen; show uncertainty without replay.
   Reconcile matching effects once. Ref/ownership/evidence conflicts remain blocked
   and preserve all observed resources; no forced repair or broad cleanup.
7. Test dirty/untracked/ignored/actively owned removal refusal. Confirm removal only
   of a clean inactive owned worktree. Verify retained task branch/candidate history,
   ownership tombstone and unchanged original files. Repeat cleanup as operation replay.
8. Change starting inputs/settings/approval: creation/capture stay blocked, inspection
   still works, and narrowly confirmed clean teardown uses current delete authority.
   Never reuse old workspace identity as a new plan/task's authority.

## Required failure and compatibility evidence

- Schema 1/2 read compatibility, explicit 2->3 backup/upgrade, unknown/corrupt state
  preservation, and planning/execution mutations preserving schema 3 and usage.
- Agent dispatch versus workspace mutation exclusion, and two distinct sessions
  contending on the same repository despite different work roots. At most one owns
  the shared mutation boundary; rejected requests change no source files/task refs.
- Cross-session owner loss: retain a common-directory nonterminal receipt, simulate
  missing process cleanup evidence or a missing originating session, then attempt
  mutation from a third session/different root. The free OS lock must NOT permit it.
  Test session-terminal/receipt-pending failure and only proof-backed finalization.
- Root ownership: race two repositories initializing one root; reject copied or
  replaced headers, nonterminal/missing creator receipts, mismatched slot records
  and unknown root entries. Headers alone never authorize workspace adoption.
- Starting-root/subdirectory ambiguity, moved sessions, symlinks/junctions, replaced
  paths, case collisions, reserved filenames, missing tools, oversized inventories,
  partial/shallow/sparse/submodule/filter repositories and incompatible conversions.
- Malicious post-checkout/reference-transaction hooks, configured filter/fsmonitor/
  signing helpers and network traps never run under the supported Git profile.
  Reject unsupported configuration instead of silently installing/fetching/repairing.
  Use the exact [Git profile](contracts/git-profile.md), including source approval
  queries; instrument the old Git helper to fail if WorkspaceService calls it.
- Lost stdout/state writes after actual Git effects, external ref/index edits,
  expired owners, byte mismatches, terminal late replies and conflicting old operations.
  Verify the [two-store ownership protocol](contracts/ownership-protocol.md) at
  every save ordering boundary, not only during a happy-path native lock test.
- Native Windows/Linux Python 3.11/3.13 full suites, installed wheel without optional
  MCP/Spec Kit, unchanged investigation behavior and honest skips/limitations.

## Planned verification commands

```powershell
python -B -m unittest discover -s tests -p "test_workspace*.py" -v
python -B -m unittest discover -s tests -v
```

No tests above have run for a workspace implementation yet. Record actual FR/SC
evidence before completion. Worktrees do not establish OS isolation or eliminate
external-editor races. Update architecture diagrams at the implemented milestone;
revisit wireframes only before their interaction work and polish all visuals at
the final documentation stage.

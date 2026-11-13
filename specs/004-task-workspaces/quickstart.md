# Task Workspace Validation Guide

**Status**: Proposed commands and tests, not implemented. The separate Windows Git
research probe is recorded in [research.md](research.md); it is not this service.
No live agent or remote repository access is needed or authorized.

## Foundation checkpoint

Schema-3 storage/upgrade, approval/exclusion checks, bounded ownership records,
controlled inspection and durable two-store mutation helpers have native tests.
Internal worktree registration/materialization now use the journal and native cleanup
proof. No workspace CLI is enabled yet. Full command/capability coverage and public
create/capture/reconcile/remove controls remain pending; the internal fixture is not
a user-facing project-building command.

## Prerequisites

Use a native local unsynced filesystem, Git with the required capability checks,
and the project's Python environment. Initial repositories need a committed base,
clean tracked starting files and supported checkout configuration. Do not apply
these fixture instructions to an existing user project. MCP and Spec Kit are not
runtime requirements. See the [contract](contracts/workspace-cli.md) and
[data model](data-model.md) for precise authority, retention and scope rules.

## Planned offline demo after implementation

```powershell
python -m duet.workspaces demo --input .duet-local/workspace-demo-request.json
```

The file contains exactly operation_id and destination. Choose a fresh absolute
destination on local temporary/dedicated storage; the parent must already exist.
Do not pass --session or an expected version to this bootstrap. Its fixture creates
a disposable committed source repository, sibling session and work-root. Existing
output is refused, including partial output from a failed run.

The report must show actual_git=true, simulated_lead=true and agent_calls=0. This
is a workspace/candidate demonstration, not a real builder or accepted project.
Publish concrete tested request examples at implementation time, not untested
copy-and-paste commands masquerading as a working feature.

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

# Implementation Plan: Isolated Task Workspaces

**Branch**: `main` | **Date**: 2026-11-13 | **Spec**: [spec.md](spec.md)
**Status**: Implementation in progress; creation/capture/recovery/removal controls implemented; final proof pending.

## Summary

Add WorkspaceService beside ExecutionService. It manages real local Git resources,
but never starts a real builder, reserves an agent call or accepts a task. Each
workspace has one approved run/task, a pinned base, an owned branch and a separate
working directory. Unreviewed candidate commits identify the exact captured content.

Extend the shared session to schema 3 with a workspace namespace. Save a bounded
operation intent before Git mutation and verify actual resources before attaching
its result. Durable repository-wide mutation receipts preserve exclusion after owner
loss; all sessions inspect them before mutation. Coordinate through repository,
work-root, workspace and then short session locks. No Git mutation waits under
session.lock. Existing agent dispatch must respect active/uncertain workspace operations.

Use controlled Git plumbing and a private candidate index. Read exact allowed file
bytes, create blobs/tree/commit, journal the expected commit, compare-and-swap only
the owned task ref, and synchronize only the owned worktree index. Never stage or
commit starting-folder files. Retain task refs/candidates after confirmed clean removal.

## Technical Context

**Language/Version**: Existing Python 3.11+ package.
**Dependencies**: Standard library and native Git; reuse FileLock, atomic_json,
bounded process management, authority/digest helpers. No new Python runtime package.
**Storage**: One schema-3 session snapshot plus bounded private operation artifacts;
Git retains actual candidate objects/refs. Local unsynced filesystems, single trusted
local user. No multi-host/synced-storage guarantee.
**Testing**: unittest, disposable Git repositories, actual deterministic file edits,
fault injection, separate-process contention, installed-wheel demo and native CI.
**Target Platforms**: Windows/Linux, Python 3.11/3.13 native matrix. Git capability
checks required; installed research version was 2.50.1.windows.1, not a minimum-version claim.
**Project Type**: Shared local service with a structured CLI, reusable by future MCP.
**Performance Goals**: Bounded subprocesses and inventories; no agent polling or
Git mutation under the session lock. No throughput claim before measurement.
**Scope**: Ordinary committed repositories, clean tracked starting state, supported
portable regular paths, no external checkout automation. Specialized configurations
are blocked explicitly; no fetch/install/repair to make them work automatically.
**Constraints**: No real agents, acceptance/integration, starting-branch changes,
force removal, global prune, branch deletion, supervisor, scheduler or expanded MCP.

## Constitution Check

Pre-research and post-design gates pass for this bounded proposal:

| Principle | Design evidence |
| --- | --- |
| Shared core and roles | Schema-3 extension preserves planning/execution; no role/model changes or real executor registration |
| Approved scope | Creation/capture require exact current run authority and confirmed scoped workspace policy |
| Effective permissions | Read/edit/commit/delete categories checked independently; no worktree-as-sandbox claim |
| Separate worktrees | Owned task branches/worktrees, immutable base, exact candidate identity |
| Durable recovery | Intent before external effects, repository-wide ownership, explicit reconciliation and retained partial resources |
| Usage honesty | Git operations have separate elapsed-time evidence; agent counters are unchanged |
| Verified completion | Candidates remain unreviewed; later real review must supply acceptance and accepted-work commits |
| Privacy/platform proof | Private evidence ignored; native tests required; no runtime Spec Kit dependency |

Cleanup of stale runs is a narrow teardown action under current delete permission,
exact resource confirmation and proven ownership. It cannot renew build authority.
No constitution amendment or exception is required.

## Project Structure

### Feature documents

```text
specs/004-task-workspaces/
  spec.md
  checklists/requirements.md
  plan.md
  research.md
  data-model.md
  contracts/workspace-cli.md
  contracts/git-profile.md
  contracts/ownership-protocol.md
  quickstart.md
```

Implementation progress and remaining verification are tracked in tasks.md.

### Proposed source

```text
duet/workspaces/
  __init__.py
  __main__.py        # structured controls; no arbitrary Git command input
  models.py         # policy, ownership, journal and candidate validators
  git.py            # bounded controlled Git profile and repository inventory
  service.py        # authority, intent, mutations and reconciliation
  capture.py        # live inspection, exact capture consent and candidate attachment
  recovery.py       # evidence-based metadata reconciliation, never Git writes
  cleanup.py        # confirmed clean-copy removal and retained-history proof
  fixtures.py       # disposable actual-file demonstration, no model calls
duet/planning/store.py  # schema 1/2/3 validation and upgrade preservation
duet/execution/service.py # reject conflicting workspace ownership during dispatch
duet/execution/models.py  # shared pure approval checks
duet/planning/service.py  # reusable raw-file reader, preserving existing defaults
tests/test_workspaces.py
tests/test_workspace_cli.py
tests/fixtures/workspaces/ # data and fixed contention workers only
```

**Structure Decision**: Preserve existing APIs and the legacy investigation State.
Keep workspace operations out of the agent-attempt maps and reservation helpers.

## Delivery and Verification Sequence

1. Test schema evolution and workspace/agent mutual exclusion. Preserve schema-1/2
   state and cumulative usage, including later execution.prepare on schema 3.
   Add immutable work-root identity and durable repository receipts before relying
   on native lock release as a concurrency signal.
2. Implement the controlled Git runner/read-only capability inventory; reject unsafe
   or unsupported configurations before creation. Use its profile even for source
   approval inspection; never delegate workspace queries to the old Git helper.
   Test hooks/filters/network traps. Exact forms are in contracts/git-profile.md.
3. Add workspace preview/create, repository-wide locking and preparation recovery.
4. Add bounded inspection, exact candidate preview/capture and post-CAS recovery.
5. Add conservative clean removal, stale-run teardown and registration recovery.
6. Deliver the actual-file offline demo, packaging/native suites and FR/SC evidence.
   Update architecture at the implemented milestone; wireframes wait for interaction work.

Use smaller coherent verified commits: schema/ownership foundation, controlled Git
and creation, candidate capture, recovery/removal, then integrated evidence. Each
slice must carry its relevant tests/docs; do not commit each tiny task.

## Complexity Tracking

No constitution violations. Two authorities necessarily exist: local session state
and Git's object/ref/worktree database. A durable intent and reconciliation model
acknowledge that gap instead of pretending a session lock makes Git transactional.
Do not replace this with an exactly-once or full filesystem-isolation claim.

The exact root-header/slot schema and durable shared-receipt ordering are defined
in [ownership-protocol.md](contracts/ownership-protocol.md). A lock disappearing or
a process timeout cannot authorize clearing a receipt. Missing conclusive proof
blocks the repository for manual attention instead of launching replacement work.

# Architecture and Lifecycle

Proposed architecture, 2026-11-11. Current source evidence is documented in
[the prototype audit](../prototype-audit.md). This page describes delivery boundaries
and candidate implementation choices, not implemented services.

Scope amendment, 2026-11-15: deliver a package and local MCP server, with no
standalone app/frontend. The first working release uses serial execution;
parallel workers are backlog; detached runtime and Claude lead were removed
2026-11-19. The older target lifecycle and
diagram below include that broader vision, not release requirements. Follow the
[current gates](../delivery-roadmap.md). Do not redesign visuals during implementation.

For the implemented MCP bootstrap, see the
[current-system diagrams](visuals/current-system.md). The
[visual guide](visuals/README.md) separately maps the planned product and user flows.

## Layers

```mermaid
flowchart TD
    Chat[Codex chat, later Claude Code] --> MCP[Local MCP adapter]
    CLI[Local command interface] --> Core[Shared control service]
    MCP --> Core
    Core --> State[Authoritative private run state]
    Core --> Lead[Lead planning and review adapter]
    Core --> Builder[Antigravity execution adapter]
    Core --> Work[Isolated task worktrees]
    Work --> Evidence[Checks and integration evidence]
    Evidence --> Lead
    State --> Report[Readable progress and handoff]
```

The bootstrap implements only investigation access. Its adapter owns one managed
asynchronous coordinator task, which owns its command subprocesses. Full planning, writable worktrees and independent runtime
are later layers. Interfaces call the same control core rather than owning separate
copies of workflow state.

## State Ownership

Planning and execution contracts now share one session.lock and versioned state.json.
Confirmed execution preparation upgrades schema 1 to 2 with a private original-byte
backup. Planning and execution attempts consume the same cumulative per-agent
allowances. Permission-grant consumption and reservation commit in one snapshot.
Only deterministic execution fixtures are registered; real workspaces and builder
adapters remain future work. See [execution contracts](../../specs/003-execution-contracts/plan.md)
and [current diagrams D11/D12](visuals/current-system.md).

One authoritative owner serializes transitions and reserves call allowances before
launching work. Store project identity separately from mutable plans, policy versions,
source revisions and attempts. Clients use revision checks; stale commands cannot
replace newer state. Evidence and readable documents are referenced artifacts and
cannot themselves grant approval.

For planning 001, a locked atomic JSON snapshot is implemented. The later parallel
engine may use the same owner model with different transactional persistence after
its requirements are specified. Do not add concurrent writers to the current State.

## Bootstrap Lifecycle

Local stdio connection owns server lifetime. One active investigation per storage
root. A prepare request captures effective configured inputs and produces a reviewable
summary. Start binds an operation ID to a run and reserves the active slot durably.
Status/report use saved records. Explicit cancellation requests cooperative shutdown,
then enforces the documented cleanup deadline. Normal disconnect follows the same
shutdown path. Abrupt host termination is recorded as uncertain/interrupted on next
inspection unless a durable terminal result proves otherwise.

## Full Build Lifecycle

Brief -> planning consent -> plan generation/clarification -> plan approval -> ready
task selection -> isolated implementation -> batch review -> integration verification
-> accepted local commit -> remaining tasks -> whole-project checks -> handoff.

Permission requests, provider limits, rejected changes and requirement edits branch
into saved waiting/blocked states. Independent work can proceed only if its assumptions
remain valid. Chat disconnection eventually affects clients, not the full worker's
ownership. That independent lifetime is deliberately absent in the bootstrap.

## Trust and Authority

User confirmation binds scope, effective settings, budget and current content. Source
files, test output and model responses are untrusted inputs. The lead may propose
work but cannot grant itself more authority. Configured operations must be checked
at dispatch. Runtime enforcement needs exact supported harness capabilities; a broad
mode label is not permission to read unrelated folders or exceed selected limits.

## Integration and Recovery

A reviewed diff is bound to its base and candidate revision. If either changes,
integration must revalidate the review and relevant checks. A task can pass alone
and fail alongside another task. Accepted commit identity is a recovery boundary,
not a promise that deployments or other external effects can be undone by Git.

Future undo must preserve user changes. Future resumptions reconcile uncertain
attempts before another model call or external effect. Retain old investigation
checkpoint semantics until an explicit migration specification changes them.

## Implemented Task Workspaces and Candidates

WorkspaceService exposes preview-create, create, show, inspect, preview-capture, capture and reconcile through python -m
duet.workspaces. Previews bind current approval/settings, clean committed base,
controlled Git profile, canonical root identity, scope and derived task path/ref.
They allocate no repository control records. Confirmed creation upgrades the shared
session to schema 3 and persists intent/receipt before Git mutation.

Creation uses repository -> root -> workspace -> short session ownership, with the
documented intent-before-first-root initialization exception. Owned slot metadata and
creating/ready records bind the actual Git registration and index. Terminal session
attachment precedes the terminal repository receipt while mutation owners remain held.
Repeated completed requests replay saved outcomes; uncertain operations retain their
files, refs and evidence and cannot relaunch Git. Native filesystem identity and the
worktree's common-directory pointer are checked before materialization.

Capture inventories raw task bytes and the unchanged parent index, binds exact
scope/content/ownership in confirmation, and saves allowed bytes privately. Typed
Git plumbing builds a parent-seeded private index and exact one-parent commit with
fixed Duet attribution. Its expected identity is saved before commit creation and
expected-old publication to the task ref. An exclusive index.lock guards conditional
task-index replacement, preserving external staging. Terminal attachment appends an
unreviewed candidate and advances only the task's current_parent. No-change requests
create no commit; simulated execution refuses real workspace tasks.

The starting working folder, index and branch are retained. Task copies separate
files and revision identities; they do not provide OS isolation.
Real builders, accepted commits, integration and expanded
MCP remain later work. The investigation MCP still exposes investigations only.
See [workspace controls](../../specs/004-task-workspaces/quickstart.md) and the
[current workflow diagram](visuals/current-system.md#d13-confirmed-task-workspace-creation).

Reconciliation owns the same repository/root/workspace resources and observes Git
through the controlled read-only profile, including exact commit headers and raw
changed blobs. It verifies the immutable private intent, originating session and
matching stopped-process artifact before finalizing metadata. Complete effects attach
once; a terminal session/pending-receipt gap can finish bookkeeping without another
Git write. Unpublished objects remain retained with a known failed capture; missing
proof, partial files, unexpected tips and incomplete index sync remain excluded.
Reconciliation has separate replayable history, preserves newer candidates and
permits stale-plan inspection without renewing execution authority. Saved status
lists shared pending receipt identities and cleanup availability.

Clean removal requires current read/delete permission and exact resource confirmation,
even when the old build plan is stale or its task is terminal. It rechecks the owned
registration, parent index and all working files before unlocking and normal no-force
Git removal. Task refs and candidates remain, with a root-side tombstone. Complete
matching absence can be reconciled; partial unlock/removal stays uncertain without
repair or retry. Removed inspection reports retained history and verified absence,
with live_working_copy=false rather than claiming a clean live folder. External
writers are not frozen by Duet locks; supported operation requires a trusted local host.

## Dependency Policy

Keep the existing Python 3.11+ baseline. Bootstrap uses the official Python MCP SDK
2.3.0 rather than implementing protocol framing manually; native fixture/client
verification is recorded in [validation](../validation.md). Keep SDK dependencies
optional so the investigation CLI remains usable without MCP packages. The planning
slice proposes standard-library storage and no runtime Specify CLI dependency.

See [MCP design](../../specs/002-mcp-bootstrap/plan.md) and
[planning design](../../specs/001-project-planning/plan.md) for detailed boundaries.

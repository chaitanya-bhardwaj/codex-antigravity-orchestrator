# Current System: Investigation, Planning and Execution Contracts

Implemented behavior, reviewed 2026-11-11. Native Windows SDK and Codex host results
and native Windows/Linux CI are in [validation](../../validation.md). This server
controls investigations; it cannot yet build projects. The offline demo follows
the same coordinator path with Python simulations replacing the live agent CLIs.

## D01: What Connects to What

```mermaid
flowchart TD
    U[User in coding chat] --> C[Codex MCP client]
    C -->|Local stdio tool requests| M[Duet MCP server]
    R[Trusted private registry] --> M
    M --> O[Run manager: one active investigation]
    O --> CORE[Existing investigation coordinator]
    CLI[Existing terminal CLI] --> CORE
    CORE --> CHECKS[Configured checks in copied sources]
    CORE --> AGY[Antigravity investigator]
    CORE --> LEAD[Codex evidence reviewer]
    CHECKS --> E[Saved evidence and task outcomes]
    AGY --> E
    E --> LEAD
    LEAD --> CORE
    CORE --> S[Private checkpoint and report]
    S --> O
    O -->|Status and bounded report| M
    M --> C
```

The hosting Codex client and reviewer CLI are distinct roles. Listing, preparing,
status and reports do not call the reviewer. Only a confirmed live start may spend
registered agent calls. Copied sources and agent plan/read-only settings do not
provide OS isolation. This bootstrap assumes trusted local configurations.
Source: `duet/mcp_server.py`, `duet/mcp_control.py`, `duet/coordinator.py`.

## D02: Prepare, Confirm and Start Once

```mermaid
sequenceDiagram
    actor U as User
    participant C as Coding client
    participant M as Duet MCP
    participant S as Private control manifest
    participant R as Investigation runner
    C->>M: list_investigations
    M-->>C: Registered aliases and demo/live labels
    C->>M: prepare_investigation(alias)
    M->>M: Compute effective input identity
    M->>S: Save preparation
    M-->>C: Summary, preparation ID and digest
    C-->>U: Show scope, checks, models and call limits
    U->>C: Confirm this preparation
    C->>M: start(preparation, operation ID, confirmed digest)
    M->>M: Validate identity, consent and active slot
    M->>S: Persist consumed operation and starting run
    M->>R: Register owned asynchronous task
    M-->>C: Stable run ID
    R->>R: Execute checks and bounded agent handoffs
    C->>M: Repeat same start after lost response
    M-->>C: Same run ID, no new execution
    C->>M: get_run or get_report
    M-->>C: Saved progress or versioned report
```

No await separates durable consumption from task registration. A cancelled control
request is not a request to cancel the investigation. A process crash can leave a
consumed interrupted operation, which is never automatically replayed. The digest
represents a trusted client's confirmation, not independent human authentication.

## D03: Owned Run Lifecycle

```mermaid
stateDiagram-v2
    [*] --> starting: Confirmed new operation
    starting --> running: Managed task enters
    starting --> cancelling: Cancel or normal disconnect
    running --> cancelling: Cancel or normal disconnect
    running --> finished: Catalog finishes and cleanup ends
    running --> failed: Execution fails and cleanup ends
    cancelling --> cancelled: Requested cleanup ends
    cancelling --> finished: Actual completion wins race
    cancelling --> failed: Actual failure wins race
    cancelling --> interrupted: Cleanup deadline expires
    starting --> interrupted: Owner lost
    running --> interrupted: Owner lost
    cancelling --> interrupted: Owner lost
    finished --> [*]
    failed --> [*]
    cancelled --> [*]
    interrupted --> [*]
```

`finished` may include blocked tasks. `interrupted` is an uncertain outcome. If
cleanup times out while the owned task is alive, its slot remains reserved; the
interrupted label does not permit another start. Normal EOF cancels owned work.
Abrupt host death has weaker cleanup guarantees.

## D04: Data, Ownership and Reports

```mermaid
flowchart TD
    REG[Private registry: alias to trusted config] --> PREP[Preparation: summary and input digest]
    PREP --> OP[Operation ID: one consumed start]
    OP --> RUN[Run ID and lifecycle record]
    LOCK[Exclusive server lock] --> MAN[Atomic control.json manifest]
    PREP --> MAN
    OP --> MAN
    RUN --> MAN
    RUN --> CP[Coordinator state.json: calls, tasks and events]
    RUN --> RAW[Evidence and agent logs]
    RUN --> REP[morning.md report]
    REP --> SNAP[Immutable report snapshots]
    SNAP --> PAGE[UTF-8 pages: version and next byte offset]
    CP --> STATUS[Read-only status summary]
```

MCP reads checkpoints without creating a new coordinator State owner. Artifact
paths derive from known run IDs, never tool-supplied paths. Report bounds: 1 MiB
per snapshot, four retained versions, 4..32768 bytes per page. Token totals are
unavailable. Run storage must not overlap project or toolchain inputs.

## D11: Planning and Execution Share One Session

Implemented execution-contract checkpoint, 2026-11-12. Native proof is recorded in
[validation](../../validation.md); no real builder is registered here.

```mermaid
flowchart TD
    PC[Planning CLI] --> PS[Planning service]
    PS --> COD[Codex planner with zero-tools preflight]
    COD --> PLAN[Validated plan and exact user approval]
    EC[Execution CLI] --> ES[Execution metadata service]
    PLAN --> ES
    PS --> LOCK[Shared session lock]
    ES --> LOCK
    LOCK --> SNAP[One versioned session snapshot]
    SNAP --> LEDGER[Cumulative planning and execution calls]
    SNAP --> TASKS[Runs, actions, decisions and attempts]
    ES --> POLICY[Scope, permissions, dependencies and capabilities]
    POLICY --> BLOCK[Real executor unavailable]
    POLICY --> FIX[Internal deterministic fixtures only]
    FIX --> EVID[Private matching result and review evidence]
    EVID --> ES
```

The investigation MCP still exposes investigations only. It does not expose these
planning/execution controls. Fixture acceptance is simulated; it creates no code or
accepted Git commit. Desired permissions and selected-file freshness are not OS isolation.

## D12: A Reservation Survives Interruption

```mermaid
stateDiagram-v2
    [*] --> checked: Exact authority and capabilities verified
    checked --> reserved: Save grant consumption and call reservation together
    reserved --> running: Fixture invocation acknowledged
    running --> evidence: Save bounded matching result
    evidence --> validated: Attach current result
    reserved --> failed: Known prelaunch failure after reservation
    running --> failed: Known invalid result
    reserved --> uncertain: Owner lost
    running --> uncertain: Cancellation or unknown outcome
    evidence --> uncertain: Attachment interrupted
    uncertain --> validated: Explicit reconciliation with matching evidence
    uncertain --> uncertain: Missing or conflicting evidence
    validated --> review: Matching simulated lead check
    review --> accepted: Simulated acceptance only
    review --> rejected: Specific correction evidence
```

Every post-reservation outcome retains its call count. A distinct authorized retry
creates another attempt; it does not reset this state. Late results cannot overwrite
newer or terminal decisions. No automatic retry or real project completion is shown.

## D13: Confirmed Task Workspace Creation

Implemented creation checkpoint, 2026-11-14. Capture, reconciliation, removal and
real agents remain unavailable here; see [validation](../../validation.md).

```mermaid
flowchart TD
    CLI["Workspace CLI: preview-create"] --> CHECK["Check approval, base, policy and root identity"]
    CHECK --> DISPLAY["Display exact path, ref, copy effects and confirmation digest"]
    DISPLAY --> CONFIRM["Create request confirms the same scope and current version"]
    CONFIRM --> REPO["Own repository and check shared uncertainty receipts"]
    REPO --> ROOT{"Root already initialized?"}
    ROOT -->|Yes| OWN["Own root and workspace; recheck identity"]
    OWN --> INTENT["Save session intent, then repository receipt"]
    ROOT -->|No| BOOT["Save both intents before creating the root header"]
    BOOT --> NEWOWN["Claim root exclusively, then own root and workspace"]
    NEWOWN --> SLOT["Save owned slot and creating workspace record"]
    INTENT --> SLOT
    SLOT --> GIT["Register locked task branch and worktree at pinned base"]
    GIT --> COPY["Materialize committed bytes into the separate working copy"]
    COPY --> READY["Verify registration and index; attach ready result"]
    READY --> RECEIPT["Finalize repository receipt, then release owners"]
    GIT -->|Unknown result| KEEP["Retain files, refs and evidence; block new mutations"]
    COPY -->|Interrupted| KEEP
    KEEP --> SHOW["Saved progress and blockers through show"]
    RECEIPT --> SHOW
    SHOW -.-> LIMIT["No builder, acceptance, integration or OS sandbox"]
```

Git subprocesses run outside session.lock. Native cleanup evidence must match its
saved artifact before another effect or completion. Starting source files, index
and branch are preserved; untracked/ignored starting files are not imported.
Saved status does not perform a live diff inspection. An identical completed create
request replays its original response; an uncertain request cannot blindly retry.

## D14: Exact Unreviewed Candidate Capture

Implemented capture checkpoint, 2026-11-14. Recovery and cleanup controls remain
planned. This flow never accepts a task or changes the starting branch.

```mermaid
flowchart TD
    READ["Inspect owned files, parent, index and scoped changes"] --> CONFIRM["Confirm exact content, permissions and Duet attribution"]
    CONFIRM --> OWN["Own repository, root and task; recheck confirmation"]
    OWN --> INTENT["Save session intent, then repository receipt"]
    INTENT --> EMPTY{"Any changes?"}
    EMPTY -->|No| NOCHANGE["Save no_change; create no commit"]
    EMPTY -->|Yes| BYTES["Save exact allowed bytes privately"]
    BYTES --> TREE["Build parent-seeded private index and tree"]
    TREE --> EXPECTED["Save expected commit identity before commit-tree"]
    EXPECTED --> CHECK["Recheck source authority, ownership, files and index"]
    CHECK --> CAS["Compare-and-swap only the owned task ref"]
    CAS --> INDEX["Exclusively lock task index; replace only if unchanged"]
    INDEX --> ATTACH["Append unreviewed candidate and advance current_parent"]
    ATTACH --> FINISH["Finalize repository receipt; release owners"]
    NOCHANGE --> FINISH
    TREE -->|Interrupted| KEEP["Retain objects, files and evidence; block blind replay"]
    CAS -->|Unknown or conflicting result| KEEP
    INDEX -->|External staging or interruption| KEEP
```

The task index lock coordinates cooperative Git writers. These checks do not freeze
an arbitrary outside process or promise an atomic filesystem snapshot. An identical
completed request replays saved metadata; uncertainty never authorizes another write.

## D15: Reconcile Proven Effects Without Repeating Them

Implemented recovery checkpoint, 2026-11-14. No cleanup or real-agent retry is shown.

```mermaid
flowchart TD
    REQUEST["New reconciliation ID names the original mutation"] --> OWN["Own repository, root and workspace"]
    OWN --> INTENT["Match immutable intent and originating session receipt"]
    INTENT --> PROOF{"Matching stopped-process proof?"}
    PROOF -->|Missing or conflicting| KEEP["Retain files, history and repository exclusion"]
    PROOF -->|Yes| OBSERVE["Read actual owned registration, ref, index and candidate bytes"]
    OBSERVE --> RESULT{"Known outcome?"}
    RESULT -->|Complete creation or synchronized candidate| ATTACH["Attach exact result once"]
    RESULT -->|Old ref and unchanged parent index| UNPUBLISHED["Record failed unpublished capture; retain objects and edits"]
    RESULT -->|Partial, changed or unsynchronized| KEEP
    RESULT -->|Session already terminal| PRESERVE["Preserve original result and newer candidate history"]
    ATTACH --> SAVE["Save session result before terminal repository receipt"]
    UNPUBLISHED --> SAVE
    PRESERVE --> SAVE
    SAVE --> REPLAY["Replay the saved reconciliation result on identical requests"]
    KEEP --> REPLAY
```

No-change capture needs no process proof when both stores establish that no process
started. A second metadata-save failure may retain a pending repository marker;
saved replay is historical, so use show and a new reconciliation to check it again.
Missing PID or released OS locks never establish cleanup. No Git write is retried.

[Next: target project-building system](target-system.md) |
[Interaction wireframes](wireframes.md) | [Visual guide](README.md)

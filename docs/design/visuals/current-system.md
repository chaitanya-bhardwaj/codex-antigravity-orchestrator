# Current System: MCP Bootstrap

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

[Next: target project-building system](target-system.md) |
[Interaction wireframes](wireframes.md) | [Visual guide](README.md)

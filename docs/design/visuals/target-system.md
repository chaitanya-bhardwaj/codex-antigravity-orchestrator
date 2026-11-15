# Target System: Project Building

Historical broad target: parallel/detached portions are backlog under the
2026-11-15 package/MCP scope. No app/frontend is planned. Diagrams are retained
without redrawing; the [current gates](../../delivery-roadmap.md) govern release.

Planned concepts based on accepted requirements. These diagrams are not claims that
Duet currently builds projects, runs independent of chat, or supports parallel
builders. Detailed scheduler, permission and recovery contracts still need their
own specifications. See the [delivery roadmap](../../delivery-roadmap.md).

## D05: One Core, Multiple Entry Points

```mermaid
flowchart TD
    USER[User and local project] --> CHAT[Coding chat: Codex initially]
    CHAT --> MCP[Expanded MCP interface]
    TERMINAL[Local command interface] --> CORE[Shared orchestration core]
    MCP --> CORE
    CORE --> PLAN[Embedded Duet planning]
    CORE --> POLICY[Approved scope, permissions and budgets]
    CORE --> STATE[Durable project, task and attempt state]
    CORE --> SCHED[Dependency-aware scheduler]
    SCHED --> LEAD[Lead: Codex initially, Claude Code later]
    SCHED --> BUILD[Antigravity builders]
    BUILD --> WORK[Separate local Git worktrees and task branches]
    WORK --> EVIDENCE[Diffs, checks and integration evidence]
    EVIDENCE --> LEAD
    LEAD --> ACCEPT[Accepted local commits]
    ACCEPT --> VERIFY[Integrated requirement verification]
    VERIFY --> HANDOFF[Code, instructions, evidence and gaps]
    POLICY --> SCHED
    STATE --> SCHED
```

MCP is the access layer. The shared core owns work. A standalone desktop dashboard
is not required. Claude Code will be an alternative lead, not an Antigravity
replacement. Embedded planning adapts Spec Kit material while retaining its notices.

## D06: From Idea to Approved Plan

```mermaid
flowchart TD
    BRIEF[Describe a project or existing-code change] --> SETUP[Check repository, agents and execution constraints]
    SETUP --> SETTINGS[Explain planning scope, permissions and call limits]
    SETTINGS --> CONSENT{Approve paid planning scope?}
    CONSENT -->|No| DRAFT[Keep editable draft; do not call planning agent]
    CONSENT -->|Yes| REQUIRE[Clarify requirements and acceptance criteria]
    REQUIRE --> PLAN[Create task plan and dependencies]
    PLAN --> REVIEW[Show plan, completion criteria and execution settings]
    REVIEW --> APPROVE{User approves current plan?}
    APPROVE -->|Revise| REQUIRE
    APPROVE -->|Yes| BUILD[Begin authorized building]
    BUILD --> CHANGE{Requirements change?}
    CHANGE -->|Yes| SAFE[Finish or safely stop affected action]
    SAFE --> REQUIRE
```

Both permission presets require plan approval. Planning-call consent and build-plan
approval are separate. Exact revision/approval storage is covered by
[planning specification 001](../../../specs/001-project-planning/spec.md).

## D07: Build and Review Actual Changes

```mermaid
sequenceDiagram
    participant D as Duet core
    participant L as Lead reviewer
    participant B as Antigravity builder
    participant W as Task worktree
    participant E as Checks and evidence
    D->>L: Approved task and relevant context
    L->>D: Assignment and completion criteria
    D->>B: Scoped task within permissions and limits
    B->>W: Implement changes
    B->>E: Run relevant checks
    W-->>L: Actual diff and source access
    E-->>L: Test results and execution evidence
    alt Review needs corrections
        L->>B: Specific findings and requested fixes
        B->>W: Apply bounded corrections
        B->>E: Recheck
    else Reviewed work accepted
        L->>D: Accept reviewed change identity
        D->>W: Create accepted local commit
    end
    D->>E: Check integrated project against requirements
```

The lead can review related tasks in batches. Acceptance must bind to the actual
reviewed change. A passing unit check alone does not establish project completion.
The retry threshold, budgets and permission mode bound correction attempts.

## D08: Keep Independent Work Moving

```mermaid
flowchart TD
    PLAN[Approved dependency graph] --> A[Task A: shared foundation]
    A --> B[Task B: worker worktree]
    A --> C[Task C: independent worker worktree]
    B --> ASK[Task B awaits user input]
    ASK --> BLOCK[D depends on B: wait]
    C --> REVIEW[Lead reviews C evidence]
    REVIEW --> COMMIT[Accept C and commit locally]
    ANSWER[User answers B] --> RETRY[Resume or revise B within current approval]
    RETRY --> BLOCK
    COMMIT --> INTEGRATE[Integrate accepted work and check combined behavior]
    BLOCK -->|When dependency is accepted| INTEGRATE
```

The lead chooses useful concurrency based on dependencies, conflicting files,
resources, provider limits and shared budgets. More workers is not automatically
faster. Local worktrees and branches work without GitHub. Required blocked work
keeps the project incomplete even if independent work finishes.

## D09: Limits, Pause and Recovery

```mermaid
flowchart TD
    RUN[Authorized project run] --> EVENT{What happened?}
    EVENT -->|Budget or provider limit| SAVE[Save evidence and attempt status]
    SAVE --> STOP[Stop new calls affected by the limit]
    STOP --> CHOICE[Ask to extend allowance or hand off partial results]
    EVENT -->|Task needs input| WAIT[Block affected task and dependents]
    WAIT --> OTHER[Continue eligible independent work within limits]
    EVENT -->|User requests pause| BOUNDARY[Reach defined safe action boundary]
    BOUNDARY --> CHECKPOINT[Save recoverable checkpoint]
    EVENT -->|Chat closes| CONTINUE[Future independent runtime keeps approved work running]
    CHECKPOINT --> RECONCILE[Reconcile uncertain attempts before resume]
    RECONCILE --> RUN
```

This chat-close behavior is future work. Today's MCP bootstrap stops on disconnect.
Exact safe pause and undo boundaries are unresolved; accepted commits do not undo
external effects or justify overwriting user changes. Missing token measurements
remain explicit rather than estimated as zero.

## D10: Implementation Order

```mermaid
flowchart TD
    MCP[000: Investigation MCP bootstrap] --> P[001: Project planning]
    P --> C[002: Execution and permission contracts]
    C --> W[003: Writable isolated workspaces]
    W --> B[004: Build and batch review]
    C --> R[005: Independent runtime and recovery]
    B --> S[006: Parallel scheduling and integration]
    R --> S
    S --> X[007: Expanded MCP controls]
    X --> V[008: Completion and handoff]
    V --> DIST[009: Distribution and evaluation]
    DIST --> DOCS[Final-stage documentation website]
    C -.-> CLAUDE[Later: Claude Code lead adapter]
```

This simplified order shows the main delivery path. The
[roadmap](../../delivery-roadmap.md) retains the complete dependencies and release
proof. The current server is milestone 000, not the entire product pictured here.

[Current implemented system](current-system.md) |
[Interaction wireframes](wireframes.md) | [Visual guide](README.md)

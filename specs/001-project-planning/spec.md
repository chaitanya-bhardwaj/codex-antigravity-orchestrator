# Feature Specification: Project Intake and Approved Planning

**Feature Branch**: `main`
**Created**: 2026-11-11
**Status**: Planning prototype complete; native Windows/Linux automated checks and one Windows live-account planning trial passed. Project building is a later feature.
**Input**: Agreed Duet workflow in docs/product-decisions.md and constitution 1.0.1.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Describe a Project and Obtain a Reviewable Plan (Priority: P1)

A developer gives Duet a brief and a local project location. Duet inspects relevant
existing material, asks about consequential gaps and creates a plan with requirements,
tasks, dependencies and observable completion checks. The developer can edit it.

**Why this priority**: Every builder needs an agreed description of the work.

**Independent Test**: Use a fixture project and a simulated lead to create and revise
an inspectable plan without invoking a real builder or modifying project sources.

**Acceptance Scenarios**:

1. **Given** an existing project and a brief, **When** planning begins, **Then** the
   plan identifies existing behaviour to preserve and the changes requested.
2. **Given** a new project brief, **When** planning succeeds, **Then** each proposed
   task references requirements and has a completion check and explicit dependencies.
3. **Given** an ambiguous requirement, **When** different interpretations materially
   change scope, **Then** Duet requests a decision and records the answer in the plan.
4. **Given** a plan with an unresolved required decision, **When** approval is requested,
   **Then** Duet identifies the unresolved item and cannot mark the plan ready.
5. **Given** changed requirements, **When** a plan is revised, **Then** the user can see
   what changed and the revision requires a new approval before affected execution.

### User Story 2 - Understand and Confirm Run Settings (Priority: P1)

The developer reviews a setup checklist explaining the agents, working scope,
permissions, call limits, automatic local commits and parallel execution behaviour.

**Why this priority**: Planning and execution must have an understandable authorization boundary.

**Independent Test**: Complete setup with simulated availability checks, inspect the
confirmation summary and verify that no build starts before explicit plan approval.

**Acceptance Scenarios**:

1. **Given** basic mode, **When** its permissions are displayed, **Then** scoped reads,
   edits and tests are allowed and installations, deletions, pushes and deployments
   are identified as requiring additional approval.
2. **Given** all-approved mode, **When** setup is confirmed, **Then** the summary names
   permitted actions, scope and budgets, plus any restrictions of the selected harness.
3. **Given** either preset, **When** an individual permission is changed, **Then** the
   confirmation summary reflects the actual resulting policy, including merge authority.
4. **Given** initial release setup, **When** agents are checked, **Then** Codex is the
   supported lead and Antigravity the builder; unavailable future alternatives are
   identified without silently substituting another model or agent.
5. **Given** repeated or parallel attempts, **When** budgeting is explained, **Then**
   users are told every attempt consumes the applicable shared per-agent call allowance.

### User Story 3 - Save, Resume and Approve the Exact Plan (Priority: P2)

The developer can leave planning, return to the same saved draft and approve the
current plan together with its execution settings.

**Why this priority**: Approval must remain meaningful across edits and interruptions.

**Independent Test**: Save a draft, reopen it, approve it, edit a relevant setting and
verify that the earlier approval cannot authorize the revised work.

**Acceptance Scenarios**:

1. **Given** saved answers and a draft, **When** the user reconnects, **Then** Duet
   restores the same revision and does not ask settled questions again.
2. **Given** a current plan and settings summary, **When** the user approves them,
   **Then** Duet records the approved revision and time and reports it as ready.
3. **Given** an approved revision, **When** its scope, requirements, permissions or
   call limits change, **Then** the prior confirmation cannot authorize the changed
   content and Duet requests confirmation of the new revision.
4. **Given** two sessions editing the same draft, **When** a stale session approves,
   **Then** Duet reports the newer revision and requires review of it.

### Edge Cases

- Missing, inaccessible or unsuitable project location produces a specific setup blocker.
- Existing uncommitted user changes are identified and preserved during planning.
- Planning must not overwrite an existing project document merely because its name matches.
- A missing agent, expired authentication or provider limit preserves the draft and answers.
- A planning call consumes a reserved allowance even if its reply is lost or invalid.
- Cyclic dependencies, duplicate task identifiers and references to missing tasks block readiness.
- Planning output that proposes forbidden execution is treated as a proposal, not permission.
- A partial checklist or a default-selected option alone does not constitute user confirmation.
- Denying a basic-mode request is saved so resuming does not silently approve it.
- Existing source instructions may supply project context but cannot expand run permissions.
- A project without Git can be initialized locally after explicit setup confirmation.
  A repository without an initial commit can be planned; its first build baseline is
  handled by the later workspace feature.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Accept a project brief and local project location for a new or existing project.
- **FR-002**: Inspect relevant existing material within the selected scope and separate
  observed behaviour, requested changes, assumptions and unresolved questions in the plan.
- **FR-003**: Create stable requirement and task identifiers, dependency relationships
  and observable completion criteria. Editing descriptions must preserve identifier meaning.
- **FR-004**: Support review and editing of the plan before execution. A change must
  create an identifiable revision so its approval can be checked later.
- **FR-005**: Validate missing references, cycles, duplicate identifiers and required
  unanswered questions before offering the plan as ready for execution.
- **FR-006**: Present an explained setup checklist covering scope, supported agents,
  permissions, per-agent call budgets, automatic commits and lead-chosen concurrency.
- **FR-007**: Offer both permission presets and individual controls, showing effective
  permissions, including integration/merge, push and deployment choices.
- **FR-008**: Require explicit approval of the current plan and settings in both modes.
  Repeated approval of an unchanged revision must not start duplicate execution.
- **FR-009**: Record plan approval against its revision and settings. Relevant changes
  invalidate that approval for the changed work. Reject stale-session confirmation.
- **FR-010**: Save draft plans, answers, settings, approval status and planning usage so
  interrupted planning can resume without repeating completed calls blindly.
- **FR-011**: Respect selected per-agent call allowances during planning, and show
  planning usage and the remaining allowance before build authorization.
- **FR-012**: Identify missing tools, unavailable accounts and provider limits explicitly;
  preserve work and avoid silently changing chosen agents, models or effort settings.
- **FR-013**: Expose planning through Duet terminology and bundled capabilities without
  requiring a separate Spec Kit installation by Duet users.
- **FR-014**: Make the same saved draft accessible after reconnecting and present clear
  statuses for draft, awaiting answer, blocked, awaiting approval and approved.
- **FR-015**: The planning feature must never start builder execution or modify target
  sources as a side effect of creating, opening or reviewing a draft.
- **FR-016**: Provide a readable approved-plan handoff including requirements, tasks,
  settings, outstanding limitations and evidence of confirmation for the later run engine.
- **FR-017**: Setup and permission explanations must be available in the coding-chat
  workflow without requiring a dashboard.
- **FR-018**: Setup must state that permissions remain subject to actual harness and
  operating-system restrictions. Unsupported requested capabilities block readiness
  or require the user to confirm a supported revised plan.
- **FR-019**: Require confirmation of planning scope and per-agent call allowances
  before any paid planning call. Separately require approval of the resulting plan
  and execution settings before building. Planning confirmation alone cannot start a build.
- **FR-020**: Initial supported acceptance examples cover Python command-line tools
  and small web applications, for new projects and bounded changes in existing repos.
  Other project types must be labelled outside initial validated support rather than
  presented as verified capabilities. Concrete fixtures and checks belong in the plan.
- **FR-021**: When the project has no Git repository, offer local Git initialization
  after explaining it and obtaining explicit setup confirmation. Declining must
  preserve the draft and must not silently initialize or modify existing Git metadata.
  Initialization must not create a remote repository or publish anything.

### Key Entities *(include if feature involves data)*

- **Project brief**: Requested outcome, local location and known constraints.
- **Requirement**: Stable identifier, expected behaviour, priority and verification criteria.
- **Task**: Stable identifier, requirement references, dependencies and acceptance criteria.
- **Plan revision**: A version of requirements, tasks, assumptions and unresolved questions.
- **Run settings**: Agent selections, permitted scope, permissions and call allowances.
- **Approval**: User confirmation associated with an exact plan revision and settings.
- **Planning attempt**: Lead call reservation, outcome, available usage and saved evidence.
- **Setup blocker**: An unmet prerequisite or user decision preventing readiness.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In each new-project and existing-project acceptance example, users can
  obtain, inspect and revise a plan and identify the work it would authorize.
- **SC-002**: Every ready plan has unique identifiers, valid acyclic dependencies and
  a completion criterion for every task. Invalid examples remain unapproved.
- **SC-003**: Every permission preset and individual override is reflected accurately
  in the confirmation summary. All prohibited-action examples remain unauthorized.
- **SC-004**: Every revision/approval acceptance case rejects stale approvals and
  prevents build authorization for changed work until the user reconfirms.
- **SC-005**: Reopening a saved completed planning attempt issues zero replacement
  agent calls and preserves settled answers and the current revision.
- **SC-006**: Planning uses no more than the configured lead-call allowance, including
  interrupted reservations, and shows the remaining allowance before build approval.
- **SC-007**: The simulated planning journey succeeds on both Windows and Linux with
  no target-source modifications and no builder calls.

## Assumptions

- This is the first bounded delivery slice. Builder execution, parallel scheduling,
  worktree integration, MCP transport, deployment and full-project verification have
  later specifications. This boundary does not remove them from accepted product scope.
- Codex is the initial lead; Claude Code and lead fallback are later capabilities.
- Planning data is private local run material unless the user explicitly shares it.
- Users confirm scope and call allowances before planning, then approve the resulting
  build plan separately. This product policy does not authorize live calls during development.
- Simulated agents verify this feature without live account spending. Real adapter
  verification will need a separately authorized bounded integration check.
- No performance target is invented before a baseline is measured.

## Clarifications

### Session 2026-11-11

- User approved scope and call-limit confirmation before paid planning, followed by
  separate approval of the resulting build plan.
- User selected Python command-line tools and small web apps as initial support examples.
- User approved offering local Git initialization after explicit setup confirmation.

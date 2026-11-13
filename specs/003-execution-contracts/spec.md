# Feature Specification: Execution Contracts

**Feature Branch**: `main`
**Created**: 2026-11-12
**Status**: Execution contracts implemented with deterministic fixtures; native Windows/Linux fixture CI passed; evidence in tasks.md and docs/validation.md. Real project building remains unavailable.
**Input**: Start spec003 after approved project planning: turn an approved plan into tracked tasks, enforce permissions and call allowances, and preserve interrupted attempts.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Prepare work from the approved plan (Priority: P1)

A user wants Duet to work on the plan they approved, with the settings they saw,
without a stale plan or an extra click silently starting different work.

**Why this priority**: Every later builder action needs a trustworthy starting point.

**Independent Test**: Prepare a run from an approved sample plan, inspect its tasks,
and attempt stale and duplicate requests using simulated actions only.

**Acceptance Scenarios**:

1. **Given** a current approved plan, **When** the user prepares execution, **Then** the run records that exact plan, project scope, effective permissions, models, efforts and call allowances, and shows any execution capabilities still unavailable; preparing launches no agent.
2. **Given** an unapproved plan or changed selected source/settings, **When** execution is prepared or an affected action is requested, **Then** Duet refuses that action and explains what must be reconfirmed.
3. **Given** the same preparation request twice, **When** it is repeated, **Then** it returns the same run without creating duplicate tasks or reservations.
4. **Given** a task with unfinished dependencies, **When** it is considered for work, **Then** it remains waiting and shows those dependencies.

### User Story 2 - Apply the permissions the user selected (Priority: P1)

A user chooses basic approvals or all approved and can see why an action is allowed,
needs an answer, is denied, or cannot be supported by the installed tools.

**Why this priority**: Permission labels are useful only if each action respects them.

**Independent Test**: Request simulated actions covering every permission category,
including an action combining edits and installation, under both presets and overrides.

**Acceptance Scenarios**:

1. **Given** basic approvals, **When** scoped reads, edits or tests are requested, **Then** they may proceed only when all other execution conditions and actual execution restrictions are satisfied; installation, deletion, push and deployment request specific approval.
2. **Given** an explicit deny override, **When** either preset would otherwise allow the action, **Then** it stays denied and cannot proceed through an ordinary one-action approval.
3. **Given** an action requiring several permissions, **When** any required permission is absent or unknown, **Then** the whole action stays blocked without partial dispatch.
4. **Given** a pending permission request, **When** the user approves it, **Then** the approval covers only the described action and its current run, task, settings and scope; a changed action needs another decision.
5. **Given** all approved, **When** an action exceeds scope, requires a new plan, or lacks required isolation, **Then** Duet blocks it rather than treating the preset as unlimited authority.

### User Story 3 - Keep call limits accurate (Priority: P1)

A user can trust the remaining call count even if two requests arrive together or
an agent fails to return a useful answer.

**Why this priority**: Later parallel work must not spend beyond the confirmed allowance.

**Independent Test**: With one call remaining, submit two competing simulated dispatch
requests, then repeat the winning request and inspect the saved allowance.

**Acceptance Scenarios**:

1. **Given** one remaining call for an agent, **When** two eligible attempts compete, **Then** at most one receives a reservation and the other reports exhausted allowance without launch.
2. **Given** a reserved attempt, **When** launch fails, the response is invalid, or the process is interrupted, **Then** the reservation remains counted and the outcome is visible.
3. **Given** an exhausted allowance, **When** the user confirms a higher total, **Then** consumed reservations remain counted and only the additional balance becomes available.
4. **Given** an already completed request, **When** it is repeated, **Then** it returns saved evidence without another agent call.

### User Story 4 - Inspect and reconcile unfinished work (Priority: P2)

A user can reopen the run and understand what finished, what is waiting, and what
cannot safely be retried yet. A blocked task does not hide independent eligible work.

**Why this priority**: Saved state must be useful when real execution arrives later.

**Independent Test**: Simulate interruption after reservation, reopen the run, inspect
the uncertainty, reconcile matching evidence, and request a distinct authorized retry.

**Acceptance Scenarios**:

1. **Given** a saved reservation without a conclusive result, **When** the run reopens, **Then** the attempt remains uncertain and is not automatically repeated or accepted.
2. **Given** verified evidence matching the interrupted attempt, **When** reconciliation succeeds, **Then** it records the established outcome without another call; conflicting or incomplete evidence preserves the blocker.
3. **Given** an uncertain attempt, **When** a distinct retry is authorized, **Then** it creates a new counted attempt, preserves the original evidence, and reports unresolved previous effects.
4. **Given** one blocked task and an independent eligible task, **When** run status is inspected, **Then** the independent task stays eligible and dependents of the blocked task stay waiting; this feature does not start a scheduler.
5. **Given** a late reply from an old attempt or plan, **When** it arrives, **Then** it is retained as evidence but cannot overwrite newer state or establish acceptance of different work.

### Edge Cases

- Missing, malformed, unsupported-version or partially saved state must stop mutation with an actionable error; never replace it with an empty run.
- Two clients mutate the same run, or the same request identity is reused with different content: reject the conflict without extra work.
- Settings or selected inputs change between initial inspection and dispatch: recheck before reserving and before handing authority to an executor.
- An approved plan changes while an action runs: record its result against its original scope; block affected new work pending renewed approval. Retaining independent eligibility requires proving it remains valid, otherwise block conservatively.
- An action called a test performs installation, deletion or network effects: its name cannot grant permission; an unsupported enforcement boundary blocks execution.
- A provider fails, rate limits, or withholds token usage: distinguish known causes from unknown failures; keep the reservation and show missing measurements as unknown.
- A completion write fails after an external action may have run: preserve uncertainty and do not silently replay.
- All tasks have no runnable work, but required tasks remain blocked or unverified: report incomplete, never completed.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Duet MUST prepare a saved execution run only from a current approved planning revision, binding its task identities, dependencies, acceptance criteria, selected source identity, project scope and effective settings. Preparation MUST NOT launch agents or edit the target project. Covered by Story 1 scenarios 1-3.
- **FR-002**: Duet MUST revalidate approval, scope, current selected inputs, settings, dependency satisfaction and required execution capabilities before granting action authority. Stale or unsupported authority MUST cause no dispatch. Covered by Story 1 scenarios 2/4 and the changed-input edge case.
- **FR-003**: Duet MUST distinguish ready, waiting, active, blocked and terminal task outcomes, with reasons and related attempts. Successful generation or a builder's self-report MUST NOT alone mark a task accepted. Covered by Stories 1/4 and the incomplete-project edge case.
- **FR-004**: Effective permissions MUST reuse the explained basic/all-approved presets and individual overrides from planning. Explicit denial MUST prevail; changing it requires confirmed settings, not a one-action approval. Unknown action categories MUST fail closed. Covered by Story 2 scenarios 1-3.
- **FR-005**: Every action MUST declare its scope and all required permission categories before authorization. Combined actions MUST satisfy all of them. Push/deploy additionally require approved plan scope; merge into the starting branch needs explicit preapproval or a current specific approval. Covered by Story 2 scenarios 3/5.
- **FR-006**: Pending approval MUST show the concrete action, affected scope, reason, requested permissions and known external effects. Approval MUST bind those details to the current run/task/settings and be consumed once; denial MUST leave that action unexecuted. Covered by Story 2 scenario 4 and changed-action checks.
- **FR-007**: Duet MUST record actual capability restrictions separately from desired permissions. User consent or an all-approved preset MUST NOT be represented as operating-system isolation. A missing required boundary MUST block dispatch with its reason. Covered by Story 2 scenario 5 and the misleading-test edge case.
- **FR-008**: Each agent invocation MUST reserve one call durably before launch, using confirmed per-agent totals shared across planning and execution for the project session. Reopening a session or preparing another run MUST NOT reset or multiply its allowance. Competing reservations MUST NOT overspend. Covered by Story 3 scenarios 1-3 and repeated-preparation checks.
- **FR-009**: Repeated identical requests MUST return the saved operation outcome; reusing their identity for different content or submitting stale state MUST fail without side effects. A retry MUST be a distinct, authorized request, consume another available call, and retain the earlier attempt. Covered by Story 3 scenario 4, Story 4 scenario 3 and conflicting-client checks.
- **FR-010**: Attempt records MUST distinguish reservation, launch acknowledgement, returned evidence, validated outcome and uncertainty. Failures, cancellations and invalid replies MUST NOT refund reservations automatically. Covered by Story 3 scenario 2 and Story 4 scenarios 1-3.
- **FR-011**: Recovery MUST reconcile evidence against the exact attempt, plan and action before changing an uncertain outcome. Missing evidence MUST NOT mean the action did not run. Late evidence MUST NOT overwrite newer or terminal decisions. Covered by Story 4 scenarios 1/2/5.
- **FR-012**: Users MUST be able to inspect saved approval identity, task status, dependency blockers, permission requests, attempt histories, per-agent reserved/remaining calls and available token/time measurements. Unreported measurements MUST remain unknown; provider limits MUST remain distinct from Duet allowances. Covered by Stories 3/4 and the provider-failure edge case.
- **FR-013**: Changed requirements/settings MUST invalidate affected execution authority. Already active work MUST retain its original identity and stop or finish only under its existing bounded authority. Results MUST NOT silently become accepted under a replacement plan. Covered by Story 4 scenario 5 and the changed-plan edge case.
- **FR-014**: Blocked or uncertain work MUST prevent dependent task eligibility without unnecessarily blocking provably independent authorized tasks. Eligibility alone MUST NOT launch work. Covered by Story 4 scenario 4.
- **FR-015**: Task rejection tracking MUST support the accepted default of three reviewed rejected attempts per task and a recorded configurable threshold. At the threshold, basic mode MUST request input; all-approved mode MUST expose the need for an in-scope lead decision and block if unresolved. This feature MUST NOT invent a model response or spend a call to resolve it automatically. Verify both modes at, below and above the threshold.
- **FR-016**: No task acceptance MUST be recorded without identified matching review/check evidence; accepting a task MUST NOT imply whole-project completion. Before the later build/review feature supplies such evidence, task acceptance MUST remain unavailable except through explicit deterministic test fixtures. Covered by Story 4 reconciliation and incomplete-project checks.
- **FR-017**: State changes MUST be durable and reject conflicting writers without discarding prior evidence. Corrupt or unsupported saved state MUST produce explicit errors without destructive repair. Verify reopening, interrupted writes and competing clients.
- **FR-018**: The feature MUST provide a deterministic end-to-end demonstration of preparation, permission decisions, dispatch authorization, reservation, simulated outcomes and reconciliation, without real model calls, target source edits, publishing or changes to existing investigation behavior. Verify the demonstration and existing regression suite separately on supported native Windows/Linux environments.

### Key Entities *(include if feature involves data)*

- **Execution run**: A saved execution instance tied to an approved plan and project session; owns task progress but cannot create extra session allowances.
- **Task execution**: One approved task's status, dependencies, acceptance criteria and attempt history.
- **Action request**: A concrete scoped operation with required permissions and execution capabilities; distinct from a free-text model suggestion.
- **Permission decision**: A user's allow/deny response bound to the displayed pending action and current authority.
- **Attempt**: A uniquely identified reservation and any launch, evidence, validation or uncertain outcome for one agent invocation.
- **Allowance ledger**: Confirmed per-agent totals and consumed reservations shared across planning and execution.
- **Evidence/reconciliation record**: Provenance linking observed outcomes to the exact run, task, action and attempt, including unresolved effects.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Every unauthorized, stale, denied or unsupported action rejected at the pre-reservation authority check results in zero executor launches and zero new call reservations. If inputs change after a durable reservation, Duet MUST prevent launch at its final freshness check and retain the reservation under FR-010; a race after that observation remains an explicit trusted-host limitation for future real executors.
- **SC-002**: With one remaining call and at least two competing valid requests, exactly one can reserve it; replaying that request never spends another call. Saved planning usage remains counted after preparing and reopening execution.
- **SC-003**: In every interruption scenario tested, reopening preserves spent allowance and prior evidence, and starts zero automatic retries.
- **SC-004**: A user can inspect one saved run and identify the exact approved revision, every blocked task's reason, pending decisions and remaining allowance for both agents, without reading raw agent logs.
- **SC-005**: A deterministic journey demonstrates basic-mode approval, all-approved authorization, explicit denial, combined permissions, uncertain recovery and independent task eligibility, with zero real model calls and zero target source changes.
- **SC-006**: The same acceptance journeys pass on native Windows and Linux, with unsupported capabilities, skipped checks and unverified live behaviors reported separately.

## Assumptions

- Spec001 supplies validated plans, exact approval and confirmed settings. Spec002's investigation controls remain unchanged. This feature is spec003, corresponding to roadmap milestone 002; the numbering systems are distinct.
- This is an execution foundation, not a functioning project builder. It exposes authorization and state outcomes through local controls and deterministic executor fixtures. Technical command names and state formats belong in the following plan.
- Writable workspaces, real builder/reviewer adapters, accepted commits, integration, parallel scheduling, independent background supervision, pause/undo mechanics, expanded MCP, Claude lead and the app remain subsequent features. Their future hooks must not be presented as working capabilities here.
- Initial execution settings retain Codex as lead and Antigravity as builder, with the user's selected models/efforts unchanged. No automatic fallback exists in this feature.
- A call means one agent CLI invocation, matching current planning accounting. Hidden provider requests are not separately measured. Unobserved descendant agent calls cannot be allowed to bypass the ledger; adapters unable to enforce the required boundary are not eligible for dispatch.
- Planning approval does not itself grant execution permission beyond its confirmed settings. Preparing a run is read-only with respect to the target project; later real adapters require separately verified capabilities and the corresponding authorization.
- Persistent state and control requests are trusted local inputs, not a hardened multi-user authorization service. Private logs, run evidence and personal configuration stay outside version control. Prompts and filesystem workspaces alone are not security boundaries.

# Feature Specification: MCP Access to Existing Investigations

**Feature Branch**: `main`
**Created**: 2026-11-11
**Status**: Clarified; approved delivery staging; technical design pending review
**Input**: User approved MCP-first delivery around the existing investigation coordinator.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Discover and Start a Configured Investigation (Priority: P1)

A developer connects Duet to Codex, sees available configured investigations and
starts one after reviewing its scope, selected models, checks and maximum agent calls.
A bundled simulated-agent example can be tried without paid calls.

**Why this priority**: Demonstrates a useful MCP path using existing working behaviour.
**Independent Test**: Connect a real MCP test client to Duet with a deterministic
fake-agent configuration, prepare/start it and observe a run handle before it finishes.

**Acceptance Scenarios**:

1. **Given** a registered example, **When** the client lists available investigations,
   **Then** it sees a readable description and whether real model calls are required.
2. **Given** a selected configuration, **When** the user prepares a run, **Then** Duet
   presents project scope, execution policy, models/efforts, checks, call limits and
   explicit investigation-only capabilities before starting any model process.
3. **Given** a confirmed prepared run, **When** it starts, **Then** the client receives
   a stable run identifier promptly and can make other requests while it executes.
4. **Given** the same start operation repeated after a lost response, **When** retried,
   **Then** Duet returns the same run rather than launching another investigation.
5. **Given** arbitrary shell text, a changed config or an unregistered project path,
   **When** submitted as a start request, **Then** it cannot silently expand the
   previously confirmed investigation scope.

### User Story 2 - Inspect Progress and Obtain Evidence (Priority: P1)

The developer asks what the investigation is doing and reads its final local report
through the coding chat. Status accurately distinguishes investigation outcomes from
verified project completion.

**Why this priority**: Users need clear evidence that the background work is progressing.
**Independent Test**: Inspect a running fake-agent investigation, then retrieve its
report and verify the task outcomes agree with its saved evidence.

**Acceptance Scenarios**:

1. **Given** an active run, **When** status is requested, **Then** Duet returns its
   lifecycle status, current task/phase, available call counts and latest recorded
   event without asking an agent for a progress update.
2. **Given** a completed catalog with a blocked task, **When** the report is read,
   **Then** it shows that task as blocked and does not call the project complete.
3. **Given** no final report yet, **When** report is requested, **Then** Duet identifies
   the report as pending and provides available status instead of claiming success.
4. **Given** another local run or an arbitrary filesystem path, **When** requested
   through an unknown identifier, **Then** Duet rejects it rather than exposing files.

### User Story 3 - Cancel and Handle Disconnection Predictably (Priority: P2)

The developer can explicitly cancel work and knows what closing the chat does.

**Why this priority**: Process ownership must be clear before MCP starts paid work.
**Independent Test**: Cancel a harmless fixture with a delayed descendant marker and
verify the run's state and owned process-tree cleanup. Separately disconnect the MCP
client and verify the selected lifecycle policy.

**Acceptance Scenarios**:

1. **Given** active work, **When** cancellation is requested, **Then** Duet reports
   cancellation requested before reporting terminal cancellation after cleanup.
2. **Given** completed or already cancelled work, **When** cancellation repeats,
   **Then** it does not rerun work, corrupt outcomes or consume model calls.
3. **Given** process failure or forced shutdown, **When** records are inspected,
   **Then** interrupted/uncertain state is distinguished from normal completion.
4. **Given** client disconnection, **When** it occurs, **Then** behaviour matches
   the explicitly documented and tested disconnect policy.

### Edge Cases

- Missing authentication, invalid configuration and unavailable tools fail explicitly.
- No available paid-call allowance prevents launch; earlier reservations remain counted.
- Source or tool identity changes after preparation invalidate that prepared launch.
- A fake-agent example cannot silently switch to live models.
- Process output containing prompt-like instructions remains untrusted evidence.
- Coordinator report output must not corrupt the MCP protocol stream.
- A source lock already held by another investigation produces a conflict outcome.
- A cancelled/failed child may have no final report; report retrieval must remain honest.
- Errors and arbitrary artifact names must not permit path traversal into unrelated files.
- Retrying a control request does not imply permission to retry an uncertain model call.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Provide local MCP access from Codex to the existing investigation core.
- **FR-002**: List explicitly registered configurations by opaque identifiers and
  readable descriptions, distinguishing deterministic demos from live-model workflows.
- **FR-003**: Prepare a run without starting model work; return effective scope,
  policy, models/efforts, configured checks and bounded call allowances for review.
- **FR-004**: Start only a confirmed prepared configuration whose recorded inputs
  remain current. The local caller must present settings and obtain user consent;
  agent-generated text alone cannot expand consent.
- **FR-005**: Return a stable run identifier without blocking the control connection
  until investigation completion. Repeated same-operation start returns the same run.
- **FR-006**: Obtain progress from saved coordinator/process events and available
  checkpoints without completion-status model calls or scheduled agent polling.
- **FR-007**: Retrieve a bounded readable report for a known run; distinguish pending,
  partial and final reports. Keep per-task investigation outcomes visible.
- **FR-008**: Support idempotent cancellation with requested and terminal states,
  owned-process cleanup and preserved available evidence.
- **FR-009**: Define MCP/run lifecycle states for prepared, starting, running,
  cancelling, finished, cancelled, failed and interrupted, retaining underlying
  task outcomes and explicit uncertain-attempt information where applicable.
- **FR-010**: Preserve the existing terminal entry point, investigation profiles,
  bounded actions, checkpoint identity rules and evidence semantics.
- **FR-011**: Restrict access to registered configurations and run-owned artifacts.
  The MCP surface must not accept arbitrary shell commands or arbitrary read paths.
- **FR-012**: Provide deterministic fake-agent acceptance examples without live
  accounts and an explicit opt-in path to configured live investigations.
- **FR-013**: Separate protocol messages from process/report logging so subprocess
  stdout and stderr cannot become malformed MCP responses.
- **FR-014**: Preserve existing call-reservation behaviour and reject silent retries
  of interrupted paid attempts. Show unavailable token totals explicitly.
- **FR-015**: Document setup and use in beginner-friendly terms, including what
  users authorize, how to stop work and what happens when the chat closes.
- **FR-016**: Verify the MCP fixture journey natively on Windows and Linux; document
  actual skips, known limitations and failures rather than inferring platform support.
- **FR-017**: Concurrent requests must not create duplicate ownership, overwrite a
  newer terminal state or relaunch an already consumed start operation.
- **FR-018**: On chat/server disconnection, this bootstrap must stop its owned run
  safely and preserve available progress. Independent reconnectable execution is
  a later milestone. Report abrupt termination as interrupted when graceful cleanup
  cannot be confirmed; do not claim an abrupt host kill guarantees a final report.
- **FR-019**: Allow one active investigation per server storage root in this first
  version. Return a clear busy result for another start. Later parallel builders
  remain accepted scope and do not change this bootstrap limit.

### Key Entities *(include if feature involves data)*

- **Registered investigation**: Local operator-configured alias, configuration path,
  description, scope and demo/live identity.
- **Prepared launch**: Effective immutable input summary for confirmation and launch checks.
- **Start operation**: Stable caller operation identifier associated with one run.
- **Run**: Stable identifier, lifecycle status, owned execution and evidence location.
- **Task outcome**: Existing investigation phase/outcome, distinct from run process state.
- **Control event**: Start, progress, cancellation, completion or interruption record.
- **Report**: Bounded readable investigation output with availability and finality metadata.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A clean simulated-client journey lists, prepares, starts, inspects and
  reads one complete investigation without live model accounts.
- **SC-002**: A repeated start operation launches exactly one run, including competing
  requests and simulated loss of the first control response.
- **SC-003**: While a delayed fixture runs, the same client can obtain progress and
  request cancellation without waiting for its completion.
- **SC-004**: Cancellation stops the owned fixture descendants so a delayed marker
  cannot be written; state reports cancellation accurately.
- **SC-005**: Unknown run IDs, traversal payloads and unregistered start inputs return
  errors with zero unrelated reads or launched commands.
- **SC-006**: A finished catalog containing blocked tasks reports their outcomes
  accurately and makes no whole-project success claim.
- **SC-007**: Fixture journeys pass on native Windows and Linux with protocol messages
  intact and results separated from logs.
- **SC-008**: No real agent call starts before confirmed launch, and no model call is
  used solely to answer status/report/control requests.

## Assumptions

- This is a staged access layer over investigation capabilities, delivered before
  project-building planning 001. Numbering reflects document creation, not dependencies.
- A local single-user server and explicitly registered trusted project configurations
  are proposed bootstrap boundaries. Remote hosting and multi-user authentication are later work.
- Full build permissions, embedded project planning, parallel builders, accepted
  commits and whole-project verification remain accepted future scope.
- Existing LFortran functionality is preserved; native compiler availability remains
  profile-specific and is not a prerequisite for the generic simulated MCP demo.
- Status requests from a user are distinct from an internal polling loop. Worker
  handoffs remain process-event driven.
- Source configuration changes require fresh preparation; completed investigation
  resumes keep the prototype's existing identity and paid-attempt protections.

## Clarifications

### Session 2026-11-11

- User selected safe stop on chat close for the bootstrap, with independent execution later.
- User selected one investigation at a time for the bootstrap.
- User requested the complete documentation baseline and a push before implementation.

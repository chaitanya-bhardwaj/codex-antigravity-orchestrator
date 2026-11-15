# Feature Specification: Build, Review and Correct a Task

**Feature Branch**: `main` (feature directory is independent of branch)
**Created**: 2026-11-15
**Status**: Implementation in progress; T001-T006 complete, no real build/review dispatch
**Input**: Connect Antigravity building and Codex review, corrections and exact
local task acceptance within existing permissions, workspace safety and budgets.

**Delivery scope amendment (2026-11-15)**: This feature supports the package/MCP
release, with no standalone app/frontend. Its serial task-loop scope and safety
requirements remain intact. Prove the Antigravity capability contract before
expanding dependent infrastructure; missing proof requires a reviewed design
decision, not silent fallback. Full project integration and expanded MCP remain
separate release gates, not capabilities conferred by finishing this feature.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Build a permitted task (Priority: P1)

A user with an approved plan and task working copy asks Antigravity for a bounded
change. Duet applies permitted proposals and records actual effects. Builder
success alone never accepts a task.

**Why this priority**: Makes the existing planning/workspace prototype useful for
editing projects without bypassing authority controls.

**Independent Test**: A deterministic builder proposes a real change in a disposable
working copy. Verify exact bytes, unchanged original project, saved evidence and a
task awaiting review. No live account is needed.

**Acceptance Scenarios**:

1. **Given** current approval, a ready independent task and verified capabilities,
   **When** building, **Then** only permitted changes occur in the owned copy and
   each invocation is accounted for once.
2. **Given** denial, stale approval, exhausted allowance, unsupported capability or
   unavailable dependency content, **When** a step is requested, **Then** no agent
   call is reserved/launched and no file changes.
3. **Given** a response requesting extra permission, **When** received, **Then** the
   exact proposal waits for consent; the completed invocation remains charged.
4. **Given** externally changed content, **When** applying a proposal based on old
   bytes, **Then** preserve external content and report conflict.

### User Story 2 - Review and correct actual results (Priority: P1)

Codex reviews exact changes, requirements and check evidence. Specific rejections
guide Antigravity corrections; approval retains an exact accepted local result.

**Why this priority**: Independent lead judgment is the point of the build loop.

**Independent Test**: Review a captured fixture candidate with a planted defect;
reject it, apply a real correction, then accept only the corrected candidate.

**Acceptance Scenarios**:

1. **Given** a captured candidate, **When** reviewed, **Then** Codex receives actual
   changes, relevant source, criteria, observed checks and explicit context omissions.
2. **Given** a rejection, **When** correcting, **Then** saved concrete fixes guide
   a new candidate and rejection/candidate history is retained.
3. **Given** an older candidate, changed evidence, stale plan or incomplete required
   checks, **When** approval arrives, **Then** acceptance is refused.
4. **Given** valid exact approval and required evidence, **When** accepted, **Then**
   retain the local commit and immutable acceptance receipt, leaving original code
   unchanged and project completion false.
5. **Given** missing review context, **When** Codex requests permitted source,
   **Then** provide candidate-pinned content and account for subsequent review
   invocations; do not silently switch to mutable working-copy content.

### User Story 3 - Inspect and continue without repeating effects (Priority: P2)

Users inspect blocked/interrupted tasks and continue safely without duplicate
spending or overwriting work. Another independent task remains selectable.

**Why this priority**: Real agent calls and edits must survive failure honestly.

**Independent Test**: Interrupt disposable runs at launch, response, file-write,
capture and acceptance boundaries, then reconcile without repeating calls/writes.

**Acceptance Scenarios**:

1. **Given** unknown invocation completion, **When** replayed, **Then** retain its
   reservation, expose uncertainty and do not blindly retry.
2. **Given** matching conclusive saved evidence, **When** reconciled, **Then** attach
   once; missing/conflicting evidence remains unresolved.
3. **Given** three implementation rejections by default, **When** retrying, **Then**
   basic mode waits for the user; all-approved requires saved lead continuation
   within existing bounds or blocks.
4. **Given** a task waiting for input, **When** another independent task is selected,
   **Then** its serial step can proceed; dependent/conflicting work waits.
5. **Given** cancellation or budget/provider limits, **When** stopping, **Then** save
   progress and distinguish infrastructure failure from implementation rejection.

### Edge Cases

Missing/changed CLI; unsupported model/effort; undeactivatable tools/subagents;
refused/missing/malformed/oversized replies; unknown token usage; traversal/private
paths/links/case collisions; binary content; concurrent edits; partial file writes;
checks changing content, timing out or leaving children; no-change tasks; duplicate
operation IDs; stale approval/review; uncertain repository receipts; and accepted
dependency metadata whose code has not been incorporated into the next task base.
Tests execute project-controlled code: fixed commands/process limits are not
filesystem or network sandboxes.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Support serial Antigravity building and Codex review of one approved
  independent task at a time. Preserve investigation, planning, fixture execution
  and workspace behavior; Claude and parallel scheduling remain later features.
- **FR-002**: Before reservation/launch, check current approved plan/settings/source,
  readiness, ownership, capability, permissions and shared allowance. Report
  distinct blockers without launching or mutating target files.
- **FR-003**: Agents return structured requests without native project tools,
  external tool connections or descendant agents. Duet applies validated requests.
  Verify effective controls without paid calls before enabling an adapter; absent
  proof means capability unavailable, never prompt-only permission enforcement.
- **FR-004**: Preserve selected model/effort, forbid silent fallback, and distinguish
  Duet invocations from unobservable provider-internal requests.
- **FR-005**: Proposals identify task, scope, expected prior content and concrete
  changes. Validate all operations before the first effect; reject disallowed,
  private, special, linked or conflicting paths/content.
- **FR-006**: Apply bounded text writes/deletions through Duet with durable intent
  and exact old/new content evidence. Extra consent binds the saved concrete
  proposal. Denial cannot be overridden by agent text.
- **FR-007**: Run only configured checks with command/environment policy, exact
  checked content, exit/output/time and cleanup evidence. Separate observed checks
  from agent claims. Executing project code requires truthful execution-policy
  consent; unavailable required isolation must fail without host fallback.
- **FR-008**: Capture actual changes through the existing candidate lifecycle
  before final review. Bind checks to exact content; changed content or missing
  required checks prevents acceptance. A no-change result may use an already
  retained exact revision without inventing an edit/commit.
- **FR-009**: Supply requirements, exact candidate/base differences, relevant source,
  checks and scoped candidate-pinned follow-up reads. Disclose omissions and block
  if required review evidence cannot fit supported bounds.
- **FR-010**: Validate accepted, changes-requested and blocked review outcomes with
  per-criterion evidence/limitations. Rejections require specific fixes. Invalid
  replies/infrastructure failures do not count as implementation rejections;
  builder success cannot accept work.
- **FR-011**: Acceptance binds latest eligible revision/candidate, review context,
  checks, task and current approval. Retain its local commit and append an immutable
  acceptance receipt without rewriting candidate history. Replay cannot duplicate
  acceptance or rejection increments.
- **FR-012**: Corrections use saved fixes and preserve history. Enforce configurable
  retry thresholds with basic user or all-approved verified-lead escalation rules.
- **FR-013**: Reserve each launched agent step once in the shared ledger before
  launch, preserving reservations on uncertainty. Report valid available token/time
  usage with provenance and explicit missing values; do not claim savings.
- **FR-014**: Persist response/effect evidence before attachment. Inspection/replay/
  reconciliation cannot repeat calls or writes. New retries after unresolved
  effects require explicit uncertainty decisions and proof of inactive ownership;
  they never authorize overwriting unknown work.
- **FR-015**: Existing repository-wide workspace uncertainty and ownership also
  govern broker mutations/checks. Other interfaces cannot bypass active/uncertain
  overlapping work.
- **FR-016**: Allow selection of another independent serial task while waiting.
  Until accepted dependency code can be safely materialized, explicitly block
  dependency-bearing real tasks even if predecessor metadata says accepted.
- **FR-017**: Expose bounded local preview, capability, step, proposal-decision,
  inspection and reconciliation controls with concrete effects and truthful
  live/fixture status. No arbitrary executor/result import, mark-accepted endpoint
  or shell-command shortcut.
- **FR-018**: Provide a fresh-destination offline demo with real edits, capture,
  seeded-defect rejection, correction and acceptance using deterministic agents.
  Verify authority/failure/recovery on native Windows/Linux; label simulation.
- **FR-019**: Keep artifacts/configs/credentials private, send only approved bounded
  provider context, preserve upstream notices, and perform offline verification
  without live accounts or changes to global/user settings.
- **FR-020**: Separate acceptance from integration/completion. Do not merge into
  source/starting branches, push, deploy, start a daemon or claim project completion.

### Key Entities *(include if feature involves data)*

- **Build loop**: Approved task, working copy, execution-policy confirmation, stage,
  pending proposal and exact retained result.
- **Agent step**: Role/model/effort, bounded context, capability proof, reservation,
  saved response and outcome; never permission authority.
- **Proposal/effect**: Prior/intended content, paths, permission decision and
  completed/uncertain file-effect evidence.
- **Check evidence**: Exact content, approved check, observed outcome, cleanup proof
  and criterion coverage, separate from model assertions.
- **Review/acceptance**: Candidate and context/check identities, criterion outcomes,
  fixes/limitations and immutable acceptance provenance.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Offline sample completes real edit, seeded-defect rejection,
  correction and exact task acceptance with zero paid calls and unchanged source.
- **SC-002**: Every denied/stale/unsupported/exhausted pre-launch validation case
  launches zero agents and performs zero target file mutations.
- **SC-003**: Every accepted sample identifies retained revision and complete required
  evidence; every obsolete/mismatched/incomplete approval case is refused.
- **SC-004**: Every specified interruption boundary preserves usage and prior user
  content; replay/reconciliation duplicate zero calls, edits or approvals.
- **SC-005**: Native Windows and Linux run offline success/failure journeys;
  unsupported live capabilities remain visibly unavailable, never silently skipped.
- **SC-006**: A blocked task leaves independent work selectable; unavailable
  dependency content blocks dependent real work.

## Assumptions

- Depends on completed 001/002/003/004. Source is a clean committed ordinary local
  repository supported by 004; dirty imports and initialization are excluded.
- First version handles bounded UTF-8 regular files under explicit path policies.
  Binary edits, broad renames and automatic dependency installation are excluded.
- Serial stepping is a bounded delivery slice, not a replacement for future
  parallel scheduling, batch review or whole-project verification.
- Arbitrary tests are untrusted code. Optional trusted-host execution requires
  informed consent and does not enforce indirect filesystem/network effects;
  required sandbox execution may remain unavailable.
- Antigravity was not found on this session's PATH. Live capability support requires
  verifiable installed-harness controls and separately authorized live validation.
- This specification grants no development live-account allowance. Technical
  designs remain proposals until reviewed.

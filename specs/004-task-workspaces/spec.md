# Feature Specification: Isolated Task Workspaces

**Feature Branch**: `main`
**Created**: 2026-11-13
**Status**: Implementation in progress; workspace lifecycle controls implemented; final proof pending
**Input**: Start spec004 after execution contracts: separate local task working copies, exact base/candidate identities, protection of user files, and recoverable workspace lifecycle.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Give a task its own working copy (Priority: P1)

A user wants Duet to prepare a separate place for one approved task to change code,
without moving their starting branch or disturbing their own unfinished work.

**Why this priority**: Real builders need a concrete workspace before they may edit anything.

**Independent Test**: Prepare a workspace for an eligible task in a disposable local
repository. Inspect its starting revision and ownership, repeat the request, and
verify the user's starting files, index and branch head stay unchanged.

**Acceptance Scenarios**:

1. **Given** a current approved execution run and eligible task with a supported committed base, **When** workspace preparation is confirmed, **Then** Duet creates a uniquely owned task working copy and branch at the exact displayed base, records their identities, and starts no agent.
2. **Given** a repeated identical preparation request, **When** it is replayed, **Then** Duet returns the same workspace or its saved uncertain outcome; it does not create another branch or folder.
3. **Given** an existing unrelated destination, branch, or mismatched ownership record, **When** preparation is requested, **Then** Duet refuses without overwriting, adopting or deleting it.
4. **Given** tracked uncommitted changes or a missing committed base, **When** preparation is requested, **Then** Duet explains the setup blocker and preserves staged, unstaged and untracked content; it never stashes, resets or commits those files automatically.
5. **Given** two eligible independent tasks, **When** their working copies are prepared, **Then** each receives distinct ownership and paths, and changes in one task's files leave the other and the starting folder unchanged.

### User Story 2 - Save the exact candidate for later review (Priority: P1)

A user wants to inspect what a task changed and save an exact local candidate that
a later reviewer can refer to. A saved candidate must not be mistaken for accepted work.

**Why this priority**: Reviews must identify real changes, not a builder's summary.

**Independent Test**: Make a deterministic file change only in a disposable task
workspace, inspect its difference from the recorded base, save a candidate revision,
and verify that only the expected files are included and original user files remain intact.

**Acceptance Scenarios**:

1. **Given** an owned ready workspace, **When** its bounded change summary is inspected, **Then** the report identifies the task, base, current revision, changed paths and review status without a model call.
2. **Given** scoped changes and explicit permission for local candidate checkpoints, **When** a candidate is saved, **Then** Duet records the exact candidate revision, base, included paths and content identity, labels it unreviewed, and does not change the starting branch.
3. **Given** an excluded path, unapproved new file, changed branch/base or concurrent modification during candidate capture, **When** saving is attempted, **Then** Duet refuses or records uncertainty with evidence; it never silently includes different content.
4. **Given** an earlier saved candidate and later workspace edits, **When** progress is inspected, **Then** the earlier candidate retains its identity and the new edits are shown separately. Neither inherits review acceptance.
5. **Given** no changes since the relevant recorded revision, **When** a candidate is requested, **Then** Duet reports no change without inventing a new revision or implying a completed task.

### User Story 3 - Recover without losing unfinished work (Priority: P2)

A user can reopen Duet after an interruption and learn which workspace belongs to
which task, what Git operations are uncertain, and which files need attention.

**Why this priority**: Separate folders are useful only if their ownership and history survive failure.

**Independent Test**: Interrupt preparation and candidate capture at meaningful
boundaries, reopen the saved session, reconcile matching resources, and verify
that unmatched resources and partial edits are retained without a repeated operation.

**Acceptance Scenarios**:

1. **Given** an interrupted preparation or candidate operation, **When** the session reopens, **Then** Duet reports the uncertainty and checks actual owned resources before another mutation; it does not assume the operation never happened.
2. **Given** matching recorded ownership, repository, branch and revisions, **When** explicit reconciliation establishes the outcome, **Then** Duet attaches that outcome without creating another workspace or candidate.
3. **Given** missing, moved, externally modified or conflicting resources, **When** reconciliation cannot prove their identity, **Then** Duet preserves the evidence and remaining files and reports a blocker rather than adopting or repairing resources by force.
4. **Given** an already terminal operation or a newer candidate, **When** an old result arrives, **Then** it cannot overwrite the terminal decision, current workspace identity or newer candidate.
5. **Given** a change to original project inputs or approval, **When** another workspace mutation is requested, **Then** affected execution authority is rechecked under the existing contract; the saved workspace and its edits are retained for inspection.

### User Story 4 - Retain or remove only the owned workspace (Priority: P2)

A user can keep unfinished work by default and, when it is safe, remove a specific
Duet-owned task working copy without affecting other work or erasing its saved history.

**Why this priority**: Cleanup must not turn task isolation into accidental data loss.

**Independent Test**: Retain a dirty or uncertain workspace, reject cleanup with an
active owner or mismatched path, then confirm removal of a clean inactive fixture
workspace while verifying the starting folder and unrelated workspaces survive.

**Acceptance Scenarios**:

1. **Given** a completed, failed or blocked task, **When** no cleanup was confirmed, **Then** its workspace and candidate history remain available; finishing a task does not silently delete files.
2. **Given** a clean inactive owned workspace with recorded recoverable revisions, **When** its exact removal is confirmed under effective deletion permissions, **Then** only that working copy is removed and a retained record explains what remains recoverable.
3. **Given** dirty, untracked, ignored, uncertain or actively owned workspace content, **When** cleanup is requested, **Then** Duet refuses automatic removal and shows why; broad permission mode alone cannot authorize discarding unknown content.
4. **Given** a workspace outside the recorded owned location, another task's workspace, or changed ownership, **When** cleanup is requested, **Then** Duet refuses without destructive action.

### Edge Cases

- The chosen project is a subdirectory of another repository, or session/workspace roots overlap project inputs or each other. Refuse ambiguous ownership rather than expanding scope to an enclosing repository.
- A repository is empty, detached, shallow, sparse, uses submodules, large-file tooling, unusual checkout filters or hooks, or cannot provide a stable local base. Report supported/unsupported behavior explicitly; do not fetch or run repository-defined programs to make it work.
- The selected base, user branch head, approved context or workspace registration changes between inspection and mutation. Stop before mutation where detectable; retain uncertainty if an effect may already have occurred.
- A repository-level operation is requested concurrently for two tasks. Conflicting mutations must serialize or reject clearly; one task's ownership cannot authorize another's files.
- Disk exhaustion, access denial, path replacement or state-write failure occurs after a Git resource was created. Preserve evidence and report the partially established outcome without duplicate creation or forced cleanup.
- A candidate includes deletion or executable/symlink changes. Apply the relevant permission categories and supported path constraints; a generic checkpoint permission does not authorize additional file effects.
- External edits, symlinks or junctions move an owned path outside its expected location. Refuse mutation and cleanup when containment cannot be established.
- A readable report claims a candidate is accepted. Reports and copied metadata cannot grant acceptance, merge authority or wider filesystem permissions.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Workspace creation MUST require current approved run/task authority, an eligible task, a supported local repository with a committed base, and an exact displayed preparation confirmation binding repository, base, scope and intended ownership. It MUST NOT invoke an agent. Covered by Story 1 scenarios 1/4.
- **FR-002**: Each workspace MUST belong to exactly one project session, run and task, with an immutable starting revision and distinct recorded task branch/location. Preparation MUST use separate local Git worktrees and branches as required by the accepted product decisions. Covered by Story 1 scenarios 1/5.
- **FR-003**: Duet MUST preserve the starting working folder, staged content, existing user branch heads, untracked/ignored files and unrelated task workspaces. It MUST NOT auto-stash, reset, clean, force checkout, stage or commit the user's unfinished starting work. Covered by Story 1 scenarios 4/5 and all cleanup scenarios.
- **FR-004**: The first version MUST block preparation when tracked starting work differs from the committed base or the base cannot reproduce the approved selected inputs. Untracked/ignored starting files MUST NOT be imported automatically. Missing-base or unsupported-repository failures MUST explain required setup without performing it implicitly. Covered by Story 1 scenario 4 and unsupported-base edge cases.
- **FR-005**: Session state, task workspaces and starting project inputs MUST have distinct validated locations. Existing unrelated resources, ambiguous enclosing repositories, path escapes and ownership mismatches MUST be refused before mutation. Covered by Story 1 scenario 3, Story 4 scenario 4 and containment edge cases.
- **FR-006**: Metadata mutations MUST use the execution contract's current authority, operation identities, state versions and durable history. Identical completed operations MUST replay saved outcomes; conflicting requests MUST fail. A lost response MUST NOT authorize repeating an uncertain Git mutation. Covered by Story 1 scenario 2 and Story 3 scenarios 1/2/4.
- **FR-007**: Workspace operations MUST explain permitted local metadata effects and evaluate all required permissions, including scoped reads/edits, candidate commits and explicit cleanup. Preparation MUST NOT grant a general writable executor or bypass required harness isolation. Covered by Stories 1/2 and policy edge cases.
- **FR-008**: Inspection MUST report ownership, approved base, current workspace state, changed paths, saved candidate identities, active ownership and recovery blockers without agent calls or target changes. Oversized, binary or unsupported output MUST be bounded or summarized explicitly rather than silently omitted as a clean result. Covered by Story 2 scenarios 1/4/5 and Story 3.
- **FR-009**: Candidate checkpoints MUST include only explicitly permitted scoped changes and approved new paths. Excluded/private/ignored files MUST NOT be staged automatically. A deletion or other separately controlled effect MUST satisfy its own category, and unexpected paths MUST block capture. Covered by Story 2 scenario 3 and the candidate-effects edge case.
- **FR-010**: Candidate capture MUST bind the exact task, base, branch, included paths and resulting revision/content identity. It MUST detect relevant concurrent changes where observable and never represent a different captured result as the one displayed for confirmation. Uncertain effects MUST be retained for reconciliation. Covered by Story 2 scenarios 2/3 and Story 3 scenarios 1/2.
- **FR-011**: Saved candidates MUST be append-only identified records, explicitly unreviewed. Workspace changes after capture MUST NOT alter a prior candidate's identity or inherit its future review. An unchanged capture MUST report no change. Covered by Story 2 scenarios 4/5.
- **FR-012**: Neither workspace readiness nor a candidate commit MUST mark a task accepted or a project complete. Real review, accepted-work commits, integration into a starting branch, pushes and deployment MUST remain unavailable in this slice. A deterministic demonstration MUST label any review simulation explicitly. Covered by Story 2 scenarios 2/5 and the report-authority edge case.
- **FR-013**: After interruption, explicit reconciliation MUST compare actual repository/worktree/branch identities and saved operation evidence before attaching outcomes. It MUST preserve partial work and uncertainty when proof is missing or conflicting, without forced repair, duplicate creation or overwriting terminal/newer decisions. Covered by Story 3 scenarios 1-4.
- **FR-014**: Only one supported mutating owner may act on a workspace at a time. Conflicting repository-level mutations across tasks MUST serialize or reject without corrupting either operation; cleanup MUST reject an active owner. Owner absence MUST NOT itself prove a Git operation never ran. Covered by Story 4 scenario 3 and concurrency/interruption edge cases.
- **FR-015**: Retention MUST be the default. Cleanup MUST require exact owned-resource confirmation and applicable deletion permission, refuse dirty/untracked/ignored/uncertain content, and remove only a clean inactive working copy. Candidate commits and branch history MUST remain retained in this slice; branch deletion, broad pruning and garbage collection are out of scope. Covered by Story 4 scenarios 1-4.
- **FR-016**: Workspace management MUST operate locally without requiring GitHub, remote access, model accounts or agent calls. It MUST NOT invoke repository-defined programs, initialize submodules, install missing tooling or fetch missing objects to satisfy an operation; unsupported requirements MUST block with a reason. Covered by unsupported-repository edge cases and Story 1's independent test.
- **FR-017**: Workspace state/history MUST integrate with the existing project session, preserving prior planning/execution IDs, approvals, cumulative agent reservations and evidence. Local Git management MUST NOT consume or reset an agent-call allowance; future agent invocations still require the shared ledger. Changed approval/source settings MUST not silently retarget an existing workspace. Covered by Story 3 scenario 5 and session-reopen checks.
- **FR-018**: Verification MUST include deterministic actual file changes in disposable owned task workspaces, exact candidate identity, original-file/index/branch preservation, independent workspace separation, interrupted operations, conflicting ownership and conservative cleanup, plus the existing regression suite on native Windows/Linux. No live builder or reviewer is required or authorized by this feature. Covered by all four independent tests and SC-001..006.

### Key Entities *(include if feature involves data)*

- **Workspace preparation**: The displayed repository/base/scope summary and exact confirmation for creating one owned task working copy.
- **Task workspace**: The saved relationship between session/run/task, repository, base revision, task branch, working-copy location, ownership and lifecycle status.
- **Candidate checkpoint**: An immutable unreviewed local revision and scoped change identity, tied to the workspace/task/base that produced it.
- **Workspace operation**: A uniquely identified preparation/capture/reconciliation/cleanup request with its current authority, effects and outcome or uncertainty.
- **Ownership evidence**: Records allowing Duet to distinguish its own exact resources and active mutating owner from unrelated or externally changed resources.
- **Retained history**: Candidate and operation records that remain inspectable after a working copy is removed; not an acceptance or rollback guarantee.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In every supported preparation/candidate/cleanup acceptance scenario, the starting folder's user/project file bytes, staged state and existing user branch heads remain unchanged. Fixture edits appear only in the intended task workspace. Creation of the explicitly explained Duet-owned Git metadata is permitted; this is not a byte-for-byte immutability claim for the repository's administrative files.
- **SC-002**: Preparing two independent tasks produces two distinct owned working copies. Editing one changes zero files in the other or the starting folder. Replaying a completed preparation creates zero additional resources.
- **SC-003**: Every saved candidate in the demonstration identifies the exact base, task and resulting content; later edits do not change that candidate identity, and zero candidates are mislabeled accepted or integrated.
- **SC-004**: Every tested denied, stale, unsupported, overlapping or ownership-conflicting request performs zero new project-file or branch/ref mutations before refusal; interruptions after an effect preserve uncertainty and never trigger automatic duplicate work or destructive cleanup. Internal coordination-lock metadata is not a claim of a completely write-free filesystem operation.
- **SC-005**: A user can reopen a saved session and identify each workspace, candidate, blocker and recoverable retained revision without reading raw command logs. Tested recovery/cleanup retains all dirty or unowned resources.
- **SC-006**: The deterministic workspace journey and existing suite pass on native Windows/Linux with zero live agent calls, zero remote repository operations, preserved agent usage counts, and skips/unsupported capabilities reported separately.

## Assumptions

- Spec003 provides approved execution runs, effective permissions, current-version checks and shared call accounting. Existing investigation behavior stays unchanged.
- This is spec004 and roadmap milestone 003. The repository's development branch stays main; the task branches described here belong to future Duet-managed project workspaces.
- The first version supports ordinary local repositories with an existing committed base and a supported checkout configuration. Creating an initial project commit, resolving dirty starting work and enabling specialized repository features are explicit setup concerns outside this bounded feature. Duet does not silently perform them.
- Task worktrees separate working files and provide local revision identities. They MUST NOT be advertised as operating-system sandboxes or permission to run arbitrary code. Real builder containment and adapters need subsequent verified features.
- This slice can save unreviewed candidate commits with explained permission. Automatic commits of accepted work remain a later real-review responsibility; a candidate checkpoint is not accepted work.
- Preparation/capture/cleanup effects must be inspectable and bounded. Unknown or unsupported repository automation must fail rather than be executed incidentally. Exact supported configurations and detection are engineering gates for the technical plan.
- Cleanup removes only a confirmed clean working copy and retains branch/candidate history. Full undo, accepting/integrating candidates, branch pruning, parallel scheduling, independent supervision, expanded MCP, Claude lead and the app remain later work.
- Tests use disposable repositories and deterministic file edits. This specification authorizes no live-agent run, changes to unrelated repositories or deletion of existing user workspaces during development.

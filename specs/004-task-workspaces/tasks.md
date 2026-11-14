# Tasks: Isolated Task Workspaces

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md),
[data-model.md](data-model.md), [CLI contract](contracts/workspace-cli.md).
**Status**: Runtime implementation and native verification complete at 3d13c54.
All four native jobs passed 200 tests and the isolated installed-wheel demo in run
43589001511. T039/T040's final documentation/visual pass is deferred to project end;
essential API/run instructions are already current. Minor tracker updates are
batched with the next substantial milestone rather than committed separately.
**Tests**: Required by FR-018. Write the relevant regression/failure cases before
their implementation; tests use only disposable repositories and deterministic edits.
**Organization**: Shared setup/foundation, four user stories, final integrated proof.
Paths below are repository-relative. Git worktrees are not OS sandboxes.

## Phase 1: Setup

- [X] T001 Create the WorkspaceService package boundary in duet/workspaces/__init__.py and duet/workspaces/service.py, preserving investigation behavior, existing model choices and fixture-only execution registration; add no Python runtime dependency. (FR-012/017)
- [X] T002 Add disposable committed-repository, approved-run, sentinel-file and two-independent-task setup in tests/test_workspaces.py and fixed data under tests/fixtures/workspaces/; record original source/index/branch identities and usage before any workspace operation. (FR-003/018)

## Phase 2: Shared Foundation

Complete this phase before implementing story controls. Keep Git mutations outside
agent dispatch and out of long session-lock callbacks.

Implementation dependency clarification: shared journal/owner/profile safeguards
precede each enabled write. T006/T007/T009 also contain operation-specific coverage
for later stories (including stale teardown and candidate forms); those remaining
portions stay open while the corresponding story supplies its implementation.
No future command form is enabled merely because its contract is documented.
Remaining shared coverage is supplied by tests/test_workspace_capabilities.py and
tests/test_workspace_recovery.py as well as the original foundation tests.

- [X] T003 Add schema compatibility/write-failure tests in tests/test_workspaces.py and tests/test_planning.py: schema-1/2 reads, conflict-safe original-byte backup, explicit 2->3 upgrade, unknown/corrupt-state preservation, and later planning/execution mutations preserving schema 3, approvals, IDs, journals and usage. (FR-006/017)
- [X] T004 Implement schema-3 workspace_state records/candidates/mutations validation and upgrade in duet/planning/store.py and duet/workspaces/models.py; preserve state.schema2.backup.json and prior schema-1 backup, never silently downgrade/reset execution, and validate separate Git object_format sha1/sha256 with a "full 40/64-character lowercase hexadecimal ID" and required object type rather than execution.models.sha. (FR-006/017)
- [X] T005 Implement strict policy/record/journal validators in duet/workspaces/models.py: generated UUID-hex identities, immutable ownership/base/candidate links, documented lifecycle/status enums, candidate_commits "ask/allow/deny, default ask", edit paths present in base, new paths absent and delete paths a subset of edit paths; enforce "Up to 32 unique paths in the combined union, each at most 512 UTF-8 bytes", "4 MiB exact serialized session size and 1,024 global control operations", "32 workspace records, 256 candidates and 256 mutation records" without pruning history. (FR-002/005/007/011/017) Apply contracts/ownership-protocol.md root/repository/receipt schemas and bounds: immutable root header <=4 KiB, 1,024 root slots <=8 KiB each, and 1,024 repository receipts <=16 KiB each; root headers never grant task authority.
- [X] T006 Add controlled-runner and read-only preflight tests in tests/test_workspaces.py for capability mismatch, malformed/oversized output, actual binary content, inherited Git environment, malicious hooks/filter/fsmonitor/signing/network traps and every initially unsupported repository/configuration type; assert no program trap, source edit or ref mutation on refusal. (FR-004/008/016; SC-004) Use contracts/git-profile.md as the exact truth table; trap any workspace call through the old planning Git/source-approval helper, including preview and stale teardown, and verify system/global attribute suppression.
- [X] T007 Implement the bounded native argv-only Git adapter and repository inventory in duet/workspaces/git.py using the controlled profile, no shell/aliases, disabled automation, no lazy fetch/protocol access, literal paths and strict output parsing. Enforce "5,000 tracked files, 8 MiB per file, 128 MiB total", "Inventory output <=4 MiB; blob output <=8 MiB", "generic diagnostics <=64 KiB", "Each Git process <=30 seconds" and "120-second total deadline" per mutation; reject incomplete inventories rather than report clean. (FR-004/008/016) Implement workspace-git-v1 exact prefix/environment/override and typed-command tables from contracts/git-profile.md; no additional form is admitted implicitly.
- [X] T008 Implement shared repository/workspace ownership and durable mutation-intent helpers in duet/workspaces/service.py and duet/workspaces/models.py: common-directory identity across sessions, repository -> workspace -> session lock order, exact resource preconditions before Git effects, terminal/uncertain replay guards and no agent reservations. Do not use a session-only or work-root-only repository lock. (FR-006/013/014/017) Implement contracts/ownership-protocol.md durable common-directory receipts before mutating subprocesses, foreign-session scans, process cleanup proof, terminal session-before-receipt ordering, and repository -> root -> workspace -> session locks. A released OS lock must never clear logical uncertainty.
- [X] T009 Add separate-process shared-repository contention and mutual-exclusion tests in tests/test_workspaces.py and tests/fixtures/workspaces/: two sessions/different roots, two task controls, and workspace mutation versus execution dispatch; active/uncertain conflicting work must block, and owner loss must not imply no external effect. (FR-014/017; SC-004) Include parent loss with possibly live child, missing originating session, terminal-session/pending-receipt split, and a third session attempting a new mutation; all must retain repository-wide exclusion until matching proof exists.
- [X] T010 Integrate workspace-mutation exclusion into duet/execution/service.py and shared session validation in duet/planning/store.py, preserving schema-1/2 behavior and agent counts; workspace operations must check active/uncertain agent attempts as well as normal task eligibility. (FR-001/014/017) Extract raw selected-file reading and pure run/approval validation in duet/planning/service.py and duet/execution/models.py so WorkspaceService uses only the profile-backed source inspector from its first Git query; preserve existing service defaults.

## Phase 3: US1 - Give a Task Its Own Working Copy (P1, first milestone)

**Goal**: Prepare an owned working copy from the exact approved committed base.
**Independent proof**: Create two task worktrees, replay a request, compare original
source/index/branch/sentinels, and reject dirty, stale or conflicting preparations.

- [X] T011 [US1] Add create/preview tests in tests/test_workspaces.py for missing approval, stale inputs/settings/base, blocked dependencies, dirty tracked/index state, untracked selected inputs, occupied path/ref, enclosing repository, detached/unborn base and unchanged replay, asserting no agent calls and preserved starting work. (FR-001..006; SC-001/002/004)
- [X] T012 [US1] Implement repository/base/policy preview and exact preparation digest in duet/workspaces/service.py and duet/workspaces/models.py, binding run/task, complete base object, checkout profile, source identity, derived path/ref, scoped metadata effects and consent. Validate portable contained paths, exclusion names, case collisions, reserved components and source/session/work_root non-overlap. (FR-001/004/005/007) Bind empty-root state or root_id/header digest and actual directory identity in confirmation; a concurrently initialized different root requires a fresh preview.
- [X] T013 [US1] Implement workspace ownership allocation in duet/workspaces/service.py: "At most one nonremoved workspace per run/task", derived work_root/w-<workspace_id> and refs/heads/duet/<session_id>/<workspace_id>, external .duet-ownership/<workspace_id>.json and matching duet:<session_id>:<workspace_id> Git lock reason; refuse adoption or overwrite of unrelated resources. (FR-002/005/014) Initialize .duet-root.json exclusively under the durable receipt protocol, verify creator-receipt provenance and namespace, and bind each slot to root/repository/session/journal plus actual Git registration; copied files alone never establish ownership.
- [X] T014 [US1] Implement confirmed create in duet/workspaces/service.py and duet/workspaces/git.py: save intent/schema upgrade before Git, create locked no-checkout branch/worktree at the pinned base, materialize controlled bytes, verify registration/ownership and attach result without holding session.lock during Git mutation; never stash/reset/clean/force or modify starting refs/index. (FR-001..006/013/017)
- [X] T015 [US1] Add preview-create/create/show JSON CLI adapters in duet/workspaces/__main__.py and contract tests in tests/test_workspace_cli.py for read-only versus mutating request formats, strict fields, interface version 1 versus storage version 3, UUID conflicts, stable errors and saved-operation replay. (FR-006/007/008)
- [X] T016 [US1] Verify two-task separation, original tracked/untracked/ignored sentinel bytes, starting index and branch heads, selected source reproduction, moved roots and unchanged agent counts in tests/test_workspaces.py; document this first bounded checkpoint in specs/004-task-workspaces/quickstart.md without calling it a builder. (FR-002..005/017/018; SC-001/002) Exercise root initialization contention across two repositories, replaced/wrong-version/copied headers, absent creator receipts, orphan slots and unknown root entries without adopting or deleting unrelated resources.

## Phase 4: US2 - Save the Exact Candidate for Later Review (P1)

**Goal**: Inspect real changes and save an immutable unreviewed candidate.
**Independent proof**: Make a deterministic scoped edit, capture exact bytes/parent,
edit again, verify earlier identity stays fixed, and reject unintended inclusions.

- [X] T017 [US2] Add inspection/capture tests in tests/test_workspace_capture.py: exact base/parent/tree/commit, staged/out-of-scope/private/ignored changes, unapproved new paths, deletion permissions, changed ref/index/content, binary/oversized data, no change, repeated capture and later edits; neither task acceptance nor source-index mutation may occur. (FR-003/007..012; SC-001/003/004)
- [X] T018 [US2] Implement bounded live inspect and change manifests in duet/workspaces/git.py and duet/workspaces/capture.py and duet/workspaces/service.py, reporting changes since current_parent and original_base, authority/owner status, unknown/binary/oversized output and inspection_complete; no Git mutation or false-clean result on incomplete inventory. (FR-008/011)
- [X] T019 [US2] Implement exact capture preview and permission evaluation in duet/workspaces/capture.py and duet/workspaces/service.py and duet/workspaces/models.py: policy/session deny precedence, explicit ask consent, read/edit/commit plus delete when needed, stable current-parent/index/profile/content binding, and displayed fixed candidate attribution. Do not infer personal global Git identity. (FR-007/009/010)
- [X] T020 [US2] Implement private captured-byte manifests and private-index tree construction in duet/workspaces/git.py and duet/workspaces/capture.py and duet/workspaces/service.py: only allowed regular paths, "At most 32 changed paths and 128 MiB captured bytes per operation", existing executable modes preserved, no new executable/mode/symlink edits, raw blobs, explicit deletions and a parent-seeded private index; never git add -A or the starting index. (FR-003/009/010)
- [X] T021 [US2] Implement one-parent candidate commit creation, durable expected-commit journal and expected-old CAS of only the owned task ref in duet/workspaces/git.py and duet/workspaces/capture.py and duet/workspaces/service.py; fix author/committer/time/message in the intent and verify parent/content identities before publication. (FR-010/011/013)
- [X] T022 [US2] Implement conditional owned task-index synchronization and append-only candidate attachment in duet/workspaces/capture.py and duet/workspaces/service.py and duet/workspaces/models.py, preserving the original base while advancing current_parent; refuse overwriting an external staged edit, keep interruption uncertainty, label review_status=unreviewed and return no_change without a new commit. (FR-010..013)
- [X] T023 [US2] Add inspect/preview-capture/capture CLI handling in duet/workspaces/__main__.py and contracts in tests/test_workspace_cli.py, including exact digest changes, permission asks/denials, no public acceptance/integration/remote controls and no caller-selected Git command. (FR-006..012)
- [X] T024 [US2] Verify second-candidate parent chaining, immutable earlier candidates, no-change/replay behavior, all scoped add/edit/delete cases, unchanged original refs/index/sentinels, and unchanged usage in tests/test_workspace_capture.py; ensure real Git candidates cannot enter simulated execution acceptance. (FR-003/009..012/017/018; SC-001/003)

## Phase 5: US3 - Recover Without Losing Unfinished Work (P2)

**Goal**: Reopen and reconcile exact known effects without repeating Git mutations.
**Independent proof**: Interrupt creation/capture at their side-effect boundaries,
then attach matching proof once or retain conflicts/partial files for inspection.

- [X] T025 [US3] Add fault-injection/restart tests in tests/test_workspace_recovery.py and tests/test_workspaces.py before/after registration, materialization, object creation, expected-commit persistence, CAS, index sync and final state save, including lost stdout, disk/access errors, timeout, stale plan and conflicting late/terminal outcomes. Preserve files and reject blind retries. (FR-006/010/013/014; SC-004/005) Inject loss between session intent and repository receipt, after Git effects but before either final metadata save, and after root-header creation; verify no blind replay.
- [X] T026 [US3] Implement read-only recovery projection and owner-aware reconciliation in duet/workspaces/recovery.py and duet/workspaces/service.py: acquire matching repository/root/workspace locks, validate saved journal/resource/evidence identities, attach only proven outcomes and preserve unknown/moved/mismatched resources without repair, force cleanup or a new agent call. (FR-008/013/014) Reconcile both session and repository receipts with conclusive trusted runner cleanup evidence; finalize only coordinator metadata, never restart Git or clear a foreign/missing-session marker by timeout/PID assumptions.
- [X] T027 [US3] Implement explicit capture recovery classification in duet/workspaces/recovery.py and duet/workspaces/models.py for old ref/unpublished objects, expected new ref/verified tree and parent, incomplete index sync, unexpected ref values and resource loss; do not promise loose-object durability or silently reapply a ref update. (FR-010/011/013)
- [X] T028 [US3] Add reconcile CLI and structured blocker/history inspection in duet/workspaces/__main__.py and tests/test_workspace_cli.py; support stale-plan inspection, new reconciliation operation IDs, exact completed replay, conflicting operation reuse and incomplete evidence without exposing raw secrets/configuration. (FR-006/008/013/017)
- [X] T029 [US3] Verify cross-session recovery contention, unrelated session-version advances during Git work, expired ownership with potentially running external effects, late old results, schema reloads and immutable task/run/base association in tests/test_workspace_recovery.py and tests/test_workspaces.py and tests/fixtures/workspaces/; record unsupported process/filesystem guarantees explicitly. (FR-006/013/014/017; SC-004/005) Verify every session checks foreign nonterminal receipts even after native owner loss and different work-root selection; no public takeover/force-clear exists.

## Phase 6: US4 - Retain or Remove Only the Owned Workspace (P2)

**Goal**: Retain by default and remove only a confirmed clean inactive working copy.
**Independent proof**: Reject dirty/unowned/active removals, then remove one clean
owned copy and verify retained refs/candidates/history and original user work.

- [X] T030 [US4] Add removal tests in tests/test_workspace_removal.py for dirty tracked/index state, ignored/untracked files, active/uncertain operations or attempts, wrong root/session/ownership, stale delete settings, moved paths and changed tip; assert preservation and no forced/global cleanup. (FR-003/005/007/014/015; SC-001/004/005) Check root header, creator proof, slot nonce and repository receipt before teardown as well as registration/ref; unknown or incomplete proof blocks deletion.
- [X] T031 [US4] Implement exact preview-remove and current read/delete authority in duet/workspaces/cleanup.py and duet/workspaces/service.py, allowing narrowly confirmed clean teardown of stale runs or terminal tasks without renewing their execution authority; require explicit concrete-resource confirmation under either preset and retain all other blockers. (FR-007/013..015)
- [X] T032 [US4] Implement removal intent, owned registration unlock, normal no-force worktree removal and retained tombstone in duet/workspaces/cleanup.py and duet/workspaces/service.py and duet/workspaces/git.py; preserve candidate/task refs, never delete branches/prune/gc, and leave partial unlock or missing identity uncertain rather than repairing it implicitly. (FR-003/005/013..015)
- [X] T033 [US4] Add preview-remove/remove CLI controls and contract tests in duet/workspaces/__main__.py and tests/test_workspace_cli.py: exact digest replay, clean-retained history, denied deletion, no arbitrary recursive path target and no authority escalation through stale-run cleanup. (FR-005..008/015)
- [X] T034 [US4] Verify interruption before/after unlock/removal, matching absence versus lost registration, retained branch/candidate reachability, unrelated workspace survival and default retention in tests/test_workspace_removal.py; repeated confirmed operations must not delete additional resources or spend agent calls. (FR-003/006/013..015/017/018; SC-001/005)

## Phase 7: Integrated Verification and Handoff

- [X] T035 Implement the fixed actual-file offline demo in duet/workspaces/fixtures.py and its bootstrap in duet/workspaces/__main__.py: exactly operation_id/destination, no --session/expected version, fresh sibling source/session/work-root, disposable initial commit, deterministic approved run, two workspaces, exact unreviewed candidate and conservative cleanup; report actual_git=true, simulated_lead=true and agent_calls=0. (FR-012/016/018; SC-001..005)
- [X] T036 Add installed-interface/demo negative tests in tests/test_workspace_cli.py for unknown commands/settings/executables, existing/partial output refusal, bootstrap version sequence, original/index/ref preservation, quota/diagnostic boundaries and zero real-agent/remote operations. (FR-003/005/012/016/018; SC-001..006)
- [X] T037 Run targeted/full offline suites, then build/install the wheel and run help/demo without optional MCP or runtime Spec Kit; record actual passes/failures/skips and filesystem limitations in docs/validation.md. Preserve existing investigation and planning/execution regressions. (FR-017/018; SC-006)
- [X] T038 Run the existing native Windows/Linux Python 3.11/3.13 matrix in .github/workflows/tests.yml, adapting Git-capability setup only if needed and never converting unsupported feature proof into silent passing skips; record actual Git versions, native results and meaningful skips in docs/validation.md. (FR-016/018; SC-006) Record profile/capability test evidence for the exact tables, including root initialization and repository-wide uncertainty under native processes.
- [ ] T039 [DEFERRED TO FINAL PROJECT DOCUMENTATION PASS] Replace proposed examples with tested requests/commands in specs/004-task-workspaces/quickstart.md and specs/004-task-workspaces/contracts/workspace-cli.md, update docs/README.md and docs/delivery-roadmap.md, and map every FR/SC to measured evidence in docs/validation.md while keeping real builder/reviewer/integration unavailable. (FR-008/012/018; SC-003/005/006)
- [ ] T040 [DEFERRED TO FINAL PROJECT VISUAL PASS] Update changed implemented architecture in docs/design/architecture.md and docs/design/visuals/current-system.md at the workspace milestone; retain planned labels for future build/review/runtime/MCP, avoid routine wireframe redraws, and keep the final visual-polish reminder in docs/delivery-roadmap.md. (FR-018; inspectable handoff)

## Dependencies and Execution Order

Setup T001-T002 -> foundation T003-T010 -> US1 T011-T016 -> US2 T017-T024 ->
US3 T025-T029 -> US4 T030-T034 -> integrated proof T035-T040.
Within phases, write meaningful failure tests first, then the corresponding code.
US1 needs foundational ownership/journal safeguards before its first Git mutation;
US3 adds complete recovery coverage, not permission to omit those early safeguards.
US2 depends on an owned workspace; US3/US4 depend on the recorded resources they
reconcile/remove. Each story is independently demonstrable after its prerequisites.

## Parallel Opportunities

No implementation tasks are marked [P]: models, Git runner, service, CLI and tests
are shared repeatedly, and the source changes depend on common authority semantics.

- US1: once interfaces are stable, read-only review of path/ref fixtures can accompany a separate schema review; source edits remain sequential.
- US2: reviewers may separately inspect capture manifests and original-index assertions, then integrate findings before editing shared code.
- US3: independent test processes deliberately contend and fail at different barriers; this tests runtime ownership, not permission for parallel source changes or agents.
- US4: cleanup refusal scenarios and retained-history evidence can be reviewed independently; removal and recovery implementations stay ordered.

These are opportunities for later authorized review, not instructions to spawn agents.

## Implementation Strategy and Commits

First bounded milestone: foundation + US1 with actual isolated working copies and
preserved originals, zero agents. Follow with candidate capture, explicit recovery,
clean teardown, then full installed/native evidence. Keep smaller meaningful verified
commits for schema/ownership, controlled Git/creation, candidates, recovery/removal
and integration documentation. Do not commit every small task or separate trivial edits.

Before implementation, run speckit-analyze and resolve high/critical findings.
Neither task coverage nor a passing checklist proves executable isolation, complete
project correctness, general Git support or a functioning real-agent builder.

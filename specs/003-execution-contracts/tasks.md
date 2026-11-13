# Tasks: Execution Contracts

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md),
[data-model.md](data-model.md), [control contract](contracts/execution-cli.md).
**Status**: All 34 tasks complete for the fixture-only execution-contract scope; final native CI run 43195052862 passed all four jobs (126 tests each, one platform skip). Real building remains unavailable.
**Tests**: Required by FR-018 and the constitution. Write meaningful failure/race
tests before the corresponding behavior, then make them pass. No live calls.
**Organization**: Setup, shared foundation, four user stories, cross-cutting proof.
All paths below are repository-relative. No new runtime dependency is planned.

## Phase 1: Setup

- [X] T001 Create the execution package boundary in duet/execution/__init__.py and document fixture-only execution in duet/execution/service.py; do not register a real executor, change investigation behavior or add a runtime Spec Kit dependency.
- [X] T002 Create disposable approved-plan/typed-action data in tests/fixtures/execution/ and reusable temporary-session setup in tests/test_execution.py, including two independent tasks and a third dependent task; assert fixtures never invoke real agents or edit caller project files.

## Phase 2: Shared Foundation

Complete this phase before story work. No separate authoritative execution ledger.

- [X] T003 Add schema compatibility and write-failure tests in tests/test_execution.py and schema-1 planning regressions in tests/test_planning.py: preserve exact approval/content identity, usage, operations and IDs; reject malformed/unknown state; simulate failures before backup, after backup, before/after snapshot replacement and downgrade attempts.
- [X] T004 Implement strict schema-2 execution validation and confirmed-prepare upgrade in duet/planning/store.py and duet/execution/models.py, with original-byte private state.schema1.backup.json preservation, conflict-safe backup retry and unchanged schema-1 reads; enforce "Unknown fields, nonfinite numbers, duplicate IDs and inconsistent references fail validation", "Maximum 16 runs per session", "4 MiB snapshot limit, 1,024 session operations and 256 total agent attempts", "at most 512 actions session-wide", "256 KiB control input/evidence" and "4,000 characters per effect description" from data-model.md; never prune records to fit. (FR-017) Persist execution.actions as the authoritative session-wide action map and validate bidirectional task indexes and same-run/task attempt references.
- [X] T005 Extract command/request replay and cumulative per-role reservation/usage helpers into duet/session.py; integrate duet/planning/service.py and duet/planning/store.py without changing planning request/digest semantics. Enforce unique per-role reservation ordinals across planning/execution, retain conservative legacy usage excess, and aggregate both attempt maps with unknown telemetry explicit. (FR-008/009/012)
- [X] T006 Verify planning mutations preserve schema-2 execution data and that a second prepared run/restart gains no allowance in tests/test_execution.py and tests/test_planning.py; retain selected models/efforts and existing conservative approval invalidation on configure, including allowance increases. (FR-008/013/017)
- [X] T007 Define strict run/task/action/attempt/evidence types and transition guards in duet/execution/models.py: use existing bounded identifiers/digest version 1 and approved plan graph validation, roles codex/agy, documented phases/decision states, "One active action/attempt per task", "retry_threshold: integer 1..10, default 3", "merge_preapproved: boolean, false by default", "up to 32 relative contained paths (512 characters each)", combined steps "at most 10" with "no nested combined actions", and bounded nonnegative token counts/finite nonnegative elapsed time. (FR-003/005/010/015/017) Include escalation_history and exact continue/block verdicts, user/lead actors, a nonempty rationale of at most 4,000 characters, due-boundary checks and matching internal lead-evidence references.

## Phase 3: US1 - Prepare the Approved Work (P1, first milestone)

**Goal**: Save inspectable tasks from the exact approved plan without executing work.
**Independent proof**: Prepare/reopen a disposable run; replay prepare, change inputs
and attempt stale preparation; dependents stay waiting and no calls are consumed.

- [X] T008 [US1] Add tests in tests/test_execution.py for unapproved/stale plans, changed context/settings, preview mismatch, duplicate/conflicting prepare operations, malformed manifests and dependency waiting, asserting no calls or target writes. (FR-001/002/009; SC-001)
- [X] T009 [US1] Implement manifest/preview normalization and preparation digest in duet/execution/models.py and duet/execution/service.py, binding scope, approved revision/context/settings and schema-upgrade notice; validate publication kind push/deploy and requirement IDs, default empty publication_scopes, separate merge preapproval and the displayed retry threshold. (FR-001/005)
- [X] T010 [US1] Implement prepare in duet/execution/service.py using Store.transaction and the explicit upgrade: recheck current approval/source and expected version, snapshot immutable plan/manifest and task graph, save operation replay and advance session state without reservations or target writes. (FR-001/002/009/017)
- [X] T011 [US1] Implement read-only show/run/task status projection in duet/execution/service.py and duet/execution/models.py: display approval identity, source/settings freshness, dependency reasons, active ownership and current session allowances; always report project_execution_complete=false and unavailable real execution capabilities. (FR-003/012/014; SC-004)
- [X] T012 [US1] Add prepare/preview/show JSON CLI adapters in duet/execution/__main__.py and contract tests in tests/test_execution_cli.py: strict fields, schema/interface version distinction, stable errors/exits, replay before stale-version rejection and no executable input. (FR-001/009/012)

## Phase 4: US2 - Apply the Selected Permissions (P1)

**Goal**: Show complete policy decisions and capture exact one-action grants.
**Independent proof**: Request every category under both presets and overrides;
edit-plus-install asks, deny wins, changed actions invalidate grants, real dispatch
stays unavailable even where policy permits the action.

- [X] T013 [US2] Add table-driven policy tests in tests/test_execution.py for every CAPABILITIES category, both presets, explicit denies, unknown kinds/effects, path escapes, combined actions, merge preapproval and publication-plan scope, asserting no reservations. (FR-004..007; SC-001)
- [X] T014 [US2] Implement trusted kind-to-category union and scope/effects validation in duet/execution/policy.py: declared categories may add but not remove restrictions; deny wins; unknown behavior fails closed; merge needs explicit scope approval and push/deploy must match confirmed approved-plan-linked manifest scopes. (FR-004/005/007)
- [X] T015 [US2] Implement request-action and decide in duet/execution/service.py, persisting concrete effects, reason, scope, exact authority/action digest and pending/granted/denied states; changed content invalidates grants, consent cannot override denial or required containment, and policy status remains separate from executability. (FR-006/007/013) Atomically insert execution.actions[action_id] and its unique task.action_ids index; the key must equal the action id and all references must resolve within that run/task.
- [X] T016 [US2] Add request-action/decide CLI handling in duet/execution/__main__.py and JSON contracts in tests/test_execution_cli.py; show concrete agreement details, reject unknown decision values/fields, preserve explicit deny and report dispatchable=false/real_executor_unavailable in production. (FR-004/006/007)
- [X] T017 [US2] Verify grant replay, changed plan/scope/payload/settings, denied decisions, combined-category completeness and stale decision races in tests/test_execution.py; ensure no public request can turn a displayed policy decision into a reusable launch token. (FR-002/006/009/013) Reject detached grants, dangling indexes, cross-run action references, duplicate action IDs and inconsistent authoritative action counts.

## Phase 5: US3 - Keep Call Limits Accurate (P1)

**Goal**: Reserve once before dispatch and conserve session-wide allowances.
**Independent proof**: Deterministic injected executors compete for the last call;
only one reserves, grant consumption is atomic, and replays/failures never refund.

- [X] T018 [US3] Add reservation/dispatch tests in tests/test_execution.py: competing actions, planning versus execution and separate runs in distinct processes, duplicate/conflicting operations, stale authority, unsupported executor identity/capabilities and exhausted allowance; assert exact launch/reservation counts. (FR-002/008/009; SC-001/002)
- [X] T019 [US3] Implement internal injected dispatch in duet/execution/service.py with validated owner-before-session locking, task-active exclusion, shared replay/version checks, complete policy/capability validation and atomic grant consumption/attempt creation/usage save. No public or dynamically imported executor may dispatch. (FR-002/006..010/017)
- [X] T020 [US3] Implement fixture launch acknowledgement, final prelaunch freshness check, bounded result/usage validation and matching private evidence save in duet/execution/service.py and duet/execution/models.py; preserve selected model/effort and role, never await executor work under session.lock, and retain reservations for every post-save failure. (FR-007/010/012/013)
- [X] T021 [US3] Verify failed launch, invalid result, cancellation, post-reservation input changes, unknown save outcome and telemetry gaps in tests/test_execution.py; all retain consumption and no result self-accepts a task. Confirm a larger allowance preserves prior calls and old execution authority stays invalid until reapproval/new preparation. (FR-008/010/012/013/016; SC-001/002)
- [X] T022 [US3] Integrate execution attempt history and usage into shared planning/execution inspection in duet/planning/service.py and duet/execution/service.py; never use historical plan_approval.remaining_calls as authority and keep provider failures distinct from Duet budgets. (FR-008/012; SC-004)

## Phase 6: US4 - Inspect and Reconcile Unfinished Work (P2)

**Goal**: Retain evidence, block unsafe retries and show independent eligibility.
**Independent proof**: Lose a fixture owner after reservation, reopen and inspect,
reconcile matching/conflicting evidence, explicitly retry within allowance, exercise
review rejection thresholds and retain late evidence without overwriting decisions.

- [X] T023 [US4] Add restart/fault-injection tests in tests/test_execution.py covering reservation, acknowledgement, result write and attachment boundaries, active-owner exclusion, missing/conflicting evidence, late terminal results and recovery traversal separation from planning. (FR-010/011/017; SC-003)
- [X] T024 [US4] Implement explicit reconcile and owner-aware abandonment handling in duet/execution/service.py using generated-ID private evidence paths, exact run/task/action/attempt/request/authority/executor identities and byte/content digests; preserve uncertainty without matching proof and never overwrite terminal decisions. (FR-010/011/013)
- [X] T025 [US4] Implement distinct retry_of validation and unresolved-effects acknowledgement in duet/execution/service.py and duet/execution/models.py: retain old attempts, block existing owners, require current authority/remaining calls and consume a new reservation without automatic retry. (FR-009/010/011; SC-003)
- [X] T026 [US4] Implement trusted fixture-only review/check evidence submission and rejection accounting in duet/execution/service.py and duet/execution/models.py; bind exact result identity, count a rejected reviewed attempt once, exclude infrastructure failures, enforce both permission modes at the configured threshold, preserve lifetime count and next boundary, and prohibit production task acceptance. (FR-003/015/016) Append escalation history; continue advances the due boundary once and clears only escalation, while block preserves the boundary; reject premature/stale decisions and fabricated lead evidence.
- [X] T027 [US4] Add resolve-escalation/reconcile CLI controls in duet/execution/__main__.py and contracts in tests/test_execution_cli.py; decisions cannot expand scope/permissions/allowance or invent review evidence, and no public accept/mark-complete/result-import command exists. (FR-011/015/016) Public decision is continue/block with rationale and inferred actor=user; public all-approved continue stays capability_unavailable, while user block is permitted in either mode.
- [X] T028 [US4] Verify pending/blocked/failed/uncertain task projections, both rejection modes below/at/above threshold, idempotent review/decisions, missing token data, late replies and independent/dependent eligibility in tests/test_execution.py; show must perform no dispatch/retry/evidence attachment and the project remains incomplete. (FR-003/011..016; SC-003/004) Verify both verdicts, empty/oversized rationales, repeated boundary decisions, retained history, unresolved unrelated blockers and internal lead evidence provenance.

## Phase 7: Cross-Cutting Verification and Handoff

- [X] T029 Implement the fixed offline demonstration in duet/execution/fixtures.py and its demo CLI adapter in duet/execution/__main__.py; require fresh private output, create only disposable sample inputs, simulate the complete four-story journey, label simulated calls/evidence/acceptance and refuse arbitrary executables/imports/live settings. (FR-018; SC-005) Bootstrap demo accepts only operation_id/destination and no --session or expected_state_version, creates fresh sibling sample-project/session directories, starts its fixture session at version 0, and follows returned versions thereafter; repeated/partial destinations fail without overwrite.
- [X] T030 Add end-to-end demo/CLI and negative escape tests in tests/test_execution_cli.py; record unchanged original target inputs, no live calls/processes/publication, strict bounds/errors, no fresh-call authority from control retries, and no project completion claim. (FR-007/016/018; SC-001/005) Exercise fresh and concurrent demo bootstrap, rejected session/version flags, unknown fields, existing/partial destination preservation and the documented initial-version sequence.
- [X] T031 Run targeted and complete offline suites plus wheel install/help/demo without optional MCP/Spec Kit; record actual results, failures and skips in docs/validation.md. Verify existing planning and investigation behavior alongside the new execution path. (FR-017/018; SC-005)
- [X] T032 Run the existing native Windows/Linux Python 3.11/3.13 matrix in .github/workflows/tests.yml, updating discovery/steps only if needed, and record results in docs/validation.md; distinguish fixture verification, skips, unsupported capabilities and unverified live behavior. (FR-018; SC-006)
- [X] T033 Replace proposed examples with tested request fixtures/commands in specs/003-execution-contracts/quickstart.md and specs/003-execution-contracts/contracts/execution-cli.md, update docs/README.md and docs/delivery-roadmap.md, and record FR/SC evidence plus limitations in specs/003-execution-contracts/design-review.md. (FR-012/018; SC-004..006)
- [X] T034 Review docs/design/architecture.md and relevant docs/design/visuals/ diagrams at the implemented milestone; update only changed system behavior, leave wireframes for their interaction stage, and record final visual-polish reminder in docs/delivery-roadmap.md. (FR-018; maintainable handoff)

## Dependencies and Execution Order

Setup T001-T002 -> foundation T003-T007 -> US1 T008-T012 -> US2 T013-T017 ->
US3 T018-T022 -> US4 T023-T028 -> integrated proof T029-T034.
Within each phase, proceed in task order; tests precede their implementation.
US2 uses a prepared run; US3 needs complete policy; US4 needs recorded attempts.
The stories have independently demonstrable checkpoints, not independent prerequisites.
US1 status uses the phase model now; US4 adds recovery/rejection projections later.

## Parallel Opportunities by Story

No [P] task markers: these changes repeatedly share models/service/CLI/test files.
Do not run story implementations concurrently against those files.

- US1: after the prepare interface is stable, a read-only schema review can accompany a separate review of CLI expected outputs; integrate before changing shared code.
- US2: the category truth table and path-scope review can be examined independently, then folded into T013/T014 sequentially.
- US3: independent test processes deliberately contend in T018; that verifies runtime accounting and does not authorize parallel source editing or live agents.
- US4: evidence-identity and threshold scenario reviews are separable read-only checks; T024-T028 stay sequential for shared state transitions.

These are opportunities for later authorized review, not instructions to spawn agents.

## Implementation Strategy

First milestone: foundation + US1, with a saved exact-plan task view and zero dispatch.
Second: policy and exact permission decisions. Third: internal fixture dispatch with
shared allowance proof. Fourth: recovery/review-state fixtures and integrated demo.
Then full/native checks and evidence updates. Commit coherent verified milestones;
do not commit each task or claim spec003 complete before the final proof.

Stop before coding if the subsequent consistency analysis identifies unresolved high
or critical design issues. No task authorizes a real agent run, changes to unrelated
projects, general worktrees, a scheduler, a desktop app or expanded MCP tools.

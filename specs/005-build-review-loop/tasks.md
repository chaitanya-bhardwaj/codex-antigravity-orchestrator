# Tasks: Build, Review and Correct a Task

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md),
[data-model.md](data-model.md), [CLI](contracts/build-cli.md),
[agent protocol](contracts/agent-protocol.md).
**Status**: Implementation started; T001-T006 completed (6/32). Internal loop preparation and the durable ownership journal are implemented alongside the closed registry/offline capability probe. T007 has strict loop/effect-intent validators only; advanced lifecycle records, Antigravity verification and real dispatch remain unavailable.
**Tests**: Required by FR-018. Add meaningful failure/regression tests before their
corresponding behavior. Fixtures must use disposable repos and no live accounts.
**Delivery amendment (2026-11-15)**: Package plus MCP server, no app/frontend.
Bring T031's credential-free feasibility research forward before expanding T007+
dependent infrastructure. This is not a live-call allowance or completed capability.
Record unsupported controls as a blocker and review the design before proceeding.
Keep existing safety contracts and task IDs; do not silently widen tools/roles.
**T031 checkpoint (2026-11-19)**: Installation-only diagnostics implemented and
tested; native Windows agy 1.5.9 exposes the inspected options. Effective restrictions
and credential-free inference routing remain unverified. T031 is not checked off;
this diagnostic performs no inference and enables no builder capability.
**T031 startup checkpoint (2026-11-22)**: One separately approved empty-input
startup echoed the requested agent/strict mode and reported 60 catalog entries.
Native process stopped; no task prompt was submitted. Follow-up research found
additional supported controls and reports that init catalog and actual declarations
can differ. No runtime guard/adapter is shipped from this observation. T031 stays
open; see research.md for evidence needed. No further account check is approved.
**Organization**: Setup, shared foundation, independently testable user stories,
then native/distribution/live proof. All paths below are repository-relative.

## Phase 1: Setup

- [X] T001 Create the duet/builds/__init__.py service boundary and disposable repo/approved-loop helpers in tests/build_helpers.py, preserving existing investigation fixtures and using no new runtime dependency. (FR-001/018)
- [X] T002 Add schema-4 migration/validation regression cases in tests/test_build_state.py and extend duet/planning/store.py with build namespace preservation, schemas 1/2/3 compatibility and schema-3 backup-before-upgrade; retain the 4 MiB state limit. (FR-001/019)

## Phase 2: Foundation

- [X] T003 Extend duet/session.py and tests/test_build_state.py so planning/fixture/build steps share one per-role ordinal ledger and combined 256-attempt quota, preserving unknown usage and all existing reservations without double collection. (FR-004/013)
- [X] T004 Define the closed adapter/capability registry in duet/builds/adapters.py and offline rejection tests in tests/test_build_adapters.py; proof binds launch/config/schema/model/effort and effective zero tools/descendants, with local-only credential-free probes and 40-second probe deadline; unsupported Antigravity remains unavailable before reservation. (FR-003/004/019)
- [X] T005 Extend duet/workspaces/models.py and duet/workspaces/service.py repository receipt/exclusion validation for inference/apply/check kinds, including session intent before repository receipt before effect, terminal session before terminal receipt, stopped-process evidence and cross-session/root blocking; cover all existing mutation entry points in tests/test_build_ownership.py. (FR-014/015)
- [X] T006 Implement common loop authority/readiness/preview/prepare in duet/builds/service.py and tests/test_build_policy.py, including dependency_base_unavailable for every dependency-bearing real task, exact policy/risk-summary confirmation, no paid call and no model wait under short locks. (FR-002/007/016/017/020)
- [ ] T007 Define strict build records/transitions in duet/builds/models.py with tests/test_build_state.py: loops 32, steps 256, proposals 128, effects/checks 256 each, reviews 128, acceptances 32, operations 1,024, artifacts 128 MiB/2,048 files; derive required criterion IDs from approved task/index/text hash and reject unknown/dangling/cross-task records. (FR-005/010/011/013/019)

Foundation checkpoint: unsupported live requests safely refuse without a charge;
no real project edit/acceptance is claimed. T005 includes failure receipt handling
needed by every later effect; do not defer repository-wide exclusion until US3.
Strict loop/effect-intent validation from T007 is implemented with T005/T006 so
producers cannot save unchecked records. T007 stays incomplete until its remaining
lifecycle records/transitions and artifact quotas are implemented. Inference/apply
journaling currently records intents only; their executors remain disabled.

## Phase 3: US1 - Build a permitted task (P1)

Goal: deterministic inference drives actual permitted editing and capture, without
task acceptance. Independent test: actual bytes in owned copy, original unchanged.

- [ ] T008 [US1] Add proposal/inference regression tests in tests/test_build_broker.py and tests/test_build_steps.py for denied/stale/exhausted/unsupported preflight, whole-batch validation, current file conflicts, malformed replies and saved-result replay. (FR-002/005/006/013)
- [ ] T009 [US1] Implement bounded observed source/inventory/context artifacts in duet/builds/context.py: 1 MiB serialized context, 16 scoped follow-up paths, 256 KiB/file, private-path rejection and immutable step-context/inventory digests. (FR-005/009/019)
- [ ] T010 [US1] Implement one tool-free builder invocation in duet/builds/service.py with durable shared reservation, inference receipt, released short locks, event/deadline/cleanup handling, 2 MiB response bound and strict typed protocol validation; use trusted deterministic adapters in tests/test_build_steps.py. (FR-003/004/013/014/015)
- [ ] T011 [US1] Implement proposal validation and journaled file effects in duet/builds/broker.py: at most 16 unique UTF-8 regular-file operations, 256 KiB/file and 1 MiB total, no NUL/link/binary/mode changes, old native identity/hash recheck, exclusive new creation and atomic replacement under cooperative ownership. Persist exact before/after evidence; retain partial effects without blind completion. (FR-005/006/014/015)
- [ ] T012 [US1] Implement exact saved-proposal consent/deny/consume controls in duet/builds/service.py and tests/test_build_policy.py, reusing effective permission categories; explicit deny wins, model text cannot grant, post-call permission waits retain usage and release ownership. (FR-006/017)
- [ ] T013 [US1] Implement preview/capture bridge and no-change retained-revision binding in duet/builds/service.py, with tests/test_build_capture.py for child-operation association intent/replay, candidate consent, later external candidate invalidation and unchanged original approval identity. (FR-008/014/015)
- [ ] T014 [US1] Add show/capabilities/preview/prepare/step/decide/apply/capture CLI controls in duet/builds/__main__.py and tests/test_build_cli.py using schema-1 envelopes, exact request fields, existing exit families and no executor/result/command imports. (FR-017/019/020)

## Phase 4: US2 - Review and correct actual results (P1)

Goal: check an exact retained candidate, reject a seeded defect, correct and accept
only the new result. Test review independently from US1 using captured fixtures.

- [ ] T015 [US2] Add tests/test_build_review.py and tests/test_build_checks.py for builder-pass/reviewer-reject, exact old/new source, stale candidate/check/approval, required criterion coverage, blocked verdict and content-changing/unclean check refusal. (FR-007/008/009/010/011)
- [ ] T016 [US2] Implement named python-syntax-v1/web-static-v1 observations in duet/builds/check_worker.py and duet/builds/checks.py without importing project code; use the pinned Python executable, -I -S -B and bounded JSON stdin, never shell/model-provided argv or criterion waivers. (FR-007/009/019)
- [ ] T017 [US2] Implement python-unittest-v1 in duet/builds/checks.py with fixed -I -S -B -m unittest discover -s tests -t . -v argv, 1..120-second deadline, at most 4 MiB output, exact revision/inventory and stopped-process evidence; require informed trusted-host consent, refuse unavailable required isolation, and test indirect-effect limitations in tests/test_build_checks.py. (FR-007/008/015)
- [ ] T018 [US2] Implement candidate-pinned review context in duet/builds/context.py using controlled raw blobs and complete changed-path inventory, mandatory-check evidence and explicit omissions; refuse missing required content instead of silently truncating. Cover follow-up reads and test-output instruction injection in tests/test_build_review.py. (FR-008/009/019)
- [ ] T019 [US2] Implement the Codex review adapter in duet/builds/codex.py by reusing/extracting existing zero-tools preflight primitives without changing planning defaults; validate selected model/effort, review schema, offline route and capability invalidation in tests/test_build_adapters.py. (FR-003/004/009/010)
- [ ] T020 [US2] Implement review/correction and separate escalation responses in duet/builds/review.py, sharing task history without duplicating rejections: at most 64 criterion results, 32 fixes/limitations, 4,000 chars/explanation; changes-requested increments once, blocked/infrastructure failures never increment, default threshold 3 remains configurable, and all-approved continuation needs saved matching lead evidence. (FR-010/012/016)
- [ ] T021 [US2] Implement exact acceptance intent/artifact/atomic attachment in duet/builds/review.py and real-versus-fixture provenance/projections in duet/execution/models.py and duet/execution/service.py; retain immutable candidate history and exact local commit, recheck all required evidence/current authority, and leave integration/project completion false. (FR-011/014/020)

## Phase 5: US3 - Safe inspection and continuation (P2)

Goal: interrupt/reconcile without repeated effects and select independent work while
waiting. Recovery is additive proof, not a permission bypass or repair engine.

- [ ] T022 [US3] Add interruption/failure tests in tests/test_build_recovery.py for reserve/launch/response/partial-file/check/capture-association/acceptance-attachment boundaries, late results, missing artifacts and terminal session/pending repository receipt splits. (FR-014/015)
- [ ] T023 [US3] Implement evidence-only reconciliation in duet/builds/recovery.py, deriving all artifact paths internally; attach only exact matching stopped-process/file/child-capture/acceptance evidence, revalidate current authority for acceptance, and retain uncertainty without retrying calls or missing writes. (FR-014/015/019)
- [ ] T024 [US3] Implement explicit retry-step in duet/builds/recovery.py and tests/test_build_recovery.py: confirmed original uncertainty digest, proven tool-free stopped process, no broker effects, durable abandonment/terminal receipt before new reservation, same immutable context/model/effort and retained original charge; never retry partial file/check effects or attach late abandoned replies. (FR-004/013/014)
- [ ] T025 [US3] Implement read-only saved/live blocker projections and independent task selection in duet/builds/service.py with tests/test_build_ownership.py; stale runs remain inspectable, waiting input releases mutation ownership, pending repository effects block all interfaces, and dependent real tasks remain unavailable. (FR-002/015/016/020)
- [ ] T026 [US3] Complete check/preview-check/reconcile/retry-step/resolve-escalation controls in duet/builds/__main__.py and tests/test_build_cli.py, including exact replay-before-version semantics, unknown field rejection, private error handling and no public acceptance/lead-evidence import. (FR-012/014/017/019)

## Phase 6: Cross-Cutting Verification and Essential Instructions

- [ ] T027 Implement fresh-destination actual-file offline demo in duet/builds/fixtures.py and tests/test_build_demo.py: fixed defect/rejection/correction/acceptance, unchanged original, actual_agent_calls=0, clearly simulated inference ledger, independent/blocked task observations and no existing-output overwrite. (FR-018/020; SC-001/006)
- [ ] T028 Add tests/verify_build_distribution.py and .github/workflows/tests.yml installed-wheel proof from outside checkout with -I -S, no optional MCP/runtime Spec Kit and zero model accounts; retain current workspace distribution checks. (FR-001/018/019; SC-005)
- [ ] T029 Run the affected tests and existing suite plus installed sample on native Windows/Linux Python 3.11/3.13, recording failures/skips/unsupported live capability separately; verify all preflight, stale acceptance and interruption cases rather than equating a green suite with complete correctness. (FR-018; SC-001/002/003/004/005/006)
- [ ] T030 Update essential current-capability/run instructions in docs/README.md, docs/guides/prototype-quickstart.md and this feature's quickstart.md, explaining verified versus unavailable behavior and integration limits; preserve third-party notices and defer presentation/visual polish. (FR-017/019/020)
- [ ] T031 Establish and implement a natively verified Antigravity zero-tools launch profile in duet/builds/antigravity.py with tests/test_build_adapters.py only if installed-harness controls can be independently proven offline; record specific unavailability otherwise and leave live enablement incomplete, without speculative flags/install/API fallback. (FR-003/004/019)
- [ ] T032 After separately scoped explicit live-check approval, verify a disposable real Antigravity build/Codex reject-correct-accept journey within selected models/efforts/call/deadline/effect limits; record private evidence and concise public capability limits in docs/validation.md. Without authorization or supported capability this task remains unverified, not skipped-success. (FR-001/003/010/011/013/018)

## Dependencies & Execution Order

Setup -> foundation -> US1 -> US2 -> US3 -> offline distribution/native proof.
US2 can exercise independent captured fixtures, but full correction combines US1.
US3's recovery tests extend intent/exclusion foundations already required in T005;
do not enable an unjournaled mutation until later. T031 capability research must
precede further dependent infrastructure under the revised release gate; live
enablement depends on its evidence. T032 requires T031, offline
success and separate actual user authority. Never treat an unavailable profile as
completion of T031/T032.

### Parallel opportunities

No concurrent edits to shared validators/services are assumed. Once foundation
interfaces stabilize, separate test-only preparation for US1 (broker/steps), US2
(checks/review) and US3 (failure injection) can proceed independently. These are
potential work divisions, not instructions to launch extra agents or model calls.

## Implementation Strategy

Completed foundation: compatible state/accounting, capability registry, prepared
loops and journaled ownership. Next: establish Antigravity feasibility under T031
before further dependent infrastructure; a blocked interface requires a reviewed
design decision. Then actual bounded file proposals/capture and checks/review/
correction/acceptance. Next: recovery/CLI/demo/native distribution. Then verified
authorized live proof once the verified adapter is integrated. Group related code/tests/essential instructions
into coherent verified commits; no per-task commit requirement. No diagram or
website work is needed for this feature's runtime checkpoints.

Do not call all of 005 complete after fixture-only proof. The prototype still
needs later accepted-base integration, scheduling and integrated project completion.

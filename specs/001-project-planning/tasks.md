# Tasks: Project Intake and Approved Planning

Input: spec.md, plan.md, data-model.md, contracts/planning-cli.md and research.md.
Status: implementation in progress. Tests are required for consent/state changes.

## Phase 1: Setup

- [X] T001 Define explicit JSON request, plan and settings bounds in duet/planning/models.py and update specs/001-project-planning/contracts/planning-cli.md.
- [X] T002 Record adapted planning-prompt provenance and ship its license through duet/planning/prompts/ and pyproject.toml.

## Phase 2: Foundation

- [X] T003 Implement canonical digest version 1, strict schemas, stable bounded IDs, graph validation and retired-ID rules in duet/planning/models.py.
- [X] T004 Implement bounded validated snapshots, nonblocking FileLock, atomic mutations, expected-state checks and operation replay in duet/planning/store.py.
- [X] T005 Verify malformed-state preservation, atomic failure, duplicate operations and stale-writer exclusion in tests/test_planning.py.

## Phase 3: US2 Explained Settings and Planning Consent

Independent proof: create a private session and confirm an exact setup summary with zero builder or model calls.

- [X] T006 [US2] Implement permission presets/overrides, Codex/Antigravity settings, reserved-call totals and honest capability checklist in duet/planning/models.py and duet/planning/service.py.
- [X] T007 [US2] Implement read-only bounded selected-file inspection, Git/dirty-state notes, supported project categories and non-overlapping session scope in duet/planning/service.py.
- [X] T008 [US2] Implement create/show/configure/confirm-planning with scope/settings-bound consent and invalidation in duet/planning/service.py.
- [X] T009 [US2] Test presets, overrides, changing allowances, denial before consent, unsafe paths and preserved dirty sources in tests/test_planning.py.
- [X] T010 [US2] Implement explicit Git-init confirmation with no staging, commits, remotes or enclosing-repository initialization in duet/planning/service.py and tests/test_planning.py.

## Phase 4: US1 Reviewable Plan Generation

Independent proof: simulated lead produces valid Python CLI/small-web plans, preserves answers and invalidates changed input; original project stays unchanged.

- [X] T011 [US1] Implement reservation-before-launch, single active generation, durable attempt evidence, replay/uncertainty and stale-result handling in duet/planning/service.py.
- [X] T012 [US1] Implement embedded prompt loading and a planning-specific lead interface with explicit fail-closed capability checks in duet/planning/lead.py.
- [X] T013 [US1] Implement answer/revise, required questions, stable/retired IDs and approval-blocking graph validation in duet/planning/service.py.
- [X] T014 [US1] Verify installed Codex restrictions and implement the scoped Codex adapter via duet/planning/codex.py and service.py; no live inference without separate authorization. Installed Windows CLI zero-tools and hostile-provider checks passed; one separately authorized Windows live-account trial passed at low effort.
- [X] T015 [US1] Test simulated generation, shared budgets, concurrent requests, cancellation, late replies and restart/evidence reconciliation in tests/test_planning.py and tests/fixtures/planning/.

## Phase 5: US3 Resume and Approve the Exact Plan

Independent proof: reopen and approve current content, reject stale/source-changed content, export a handoff without launching execution.

- [X] T016 [US3] Implement exact revision/context/settings approval, approval history and readable/machine exports outside project inputs in duet/planning/service.py.
- [X] T017 [US3] Add strict JSON CLI commands and stable error/exit mapping in duet/planning/__main__.py.
- [X] T018 [US3] Test exact approval, replay, restart, source freshness, CLI journey and no implicit builder work in tests/test_planning.py.

## Phase 6: Verification and Handoff

- [X] T019 Run targeted/full suites and native Windows/Linux CI; record real skips and results in docs/validation.md. Adapter matrix run 43175642397 passed all four jobs.
- [X] T020 Update specs/001-project-planning/quickstart.md and docs/guides/building-projects.md with tested commands, prototype limitations and remaining work.
- [X] T021 Review all FR-001..021 and SC-001..007 against implementation and tests in specs/001-project-planning/analysis.md; update docs/README.md and docs/delivery-roadmap.md statuses.

## Dependencies and Delivery

Foundation T001-T005 precedes US2; US2 precedes generation; generation and revision state precede exact approval. These tasks share evolving contracts and files, so no parallel implementation is marked. Unit tests must use injected deterministic leads. Real Codex capability validation is separate from live model behavior.

Deliver a CLI/service prototype before expanded MCP access. GUI/application work stays later. Do not claim an approved plan is a built project. A local simulated vertical slice is a checkpoint; it is not a replacement for T014 or native validation. Keep completed tasks checked and remaining adapter/platform work explicit.

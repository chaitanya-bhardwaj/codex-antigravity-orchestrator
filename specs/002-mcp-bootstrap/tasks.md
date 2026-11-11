# Tasks: MCP Bootstrap

**Input**: spec.md, plan.md, research.md, data-model.md and contracts/mcp-tools.md.
**Status**: Bootstrap implementation and verification complete. See docs/validation.md for evidence and limits.
**Tests**: Required by the MCP specification and constitution for lifecycle/authority changes.

## Phase 1: Setup

- [X] T001 Verify the proposed official SDK release and Codex compatibility; add minimal project packaging and optional MCP dependency in pyproject.toml without changing legacy CLI availability.
- [X] T002 Record exact selected dependency/protocol evidence and update THIRD_PARTY_NOTICES.md for packaged material.

## Phase 2: Foundation

- [X] T003 Define registry, preparation, operation, lifecycle and structured error validation in duet/mcp_control.py using the contract bounds.
- [X] T004 Implement exclusive instance locking and atomic control manifest loading/recovery in duet/mcp_control.py, preserving uncertain consumed operations.
- [X] T005 Add optional managed signal/output/structured-outcome hooks to duet/coordinator.py while preserving existing run/config CLI defaults and finally cleanup.
- [X] T006 Verify legacy invocation/output/evidence behaviour and the managed hooks in tests/test_mcp_control.py; distinguish the known CRLF baseline failure.

## Phase 3: US1 Discover, Prepare and Start

Independent proof: real SDK client lists demo, prepares with zero launches and starts
one fake-agent run; duplicate operation launches once and another operation gets busy.

- [X] T007 [US1] Implement alias listing and off-loop preparation identity/summary in duet/mcp_control.py with no model side effects.
- [X] T008 [US1] Implement confirmed start, replay/conflict validation and a request-cancellation-shielded durable persist/register boundary in duet/mcp_control.py.
- [X] T009 [US1] Register list/prepare/start tools and lifespan-owned manager in duet/mcp_server.py; keep all stdout protocol-only.
- [X] T010 [US1] Add deterministic registry/config fixtures under tests/fixtures and start/consent/identity/idempotency tests in tests/test_mcp_control.py.
- [X] T011 [US1] Test discovery/preparation/start over real stdio framing in tests/test_mcp_stdio.py, including response loss and overlapping requests.

## Phase 4: US2 Status and Reports

Independent proof: a delayed fixture allows status requests; report transitions from
pending to bounded available output and preserves blocked investigation outcomes.

- [X] T012 [US2] Implement checkpoint/event-based status and explicit outcome mapping in duet/mcp_control.py without mutating coordinator State.
- [X] T013 [US2] Implement bounded known-run report snapshots, report_version identity, quotas and Unicode-safe continuation in duet/mcp_control.py using fixed contract units.
- [X] T014 [US2] Register status/report tools in duet/mcp_server.py and reject unknown IDs/paths with stable errors.
- [X] T015 [US2] Add starting-without-checkpoint, changing/versioned/partial/missing/final report, quota, blocked task and traversal tests in tests/test_mcp_control.py.
- [X] T016 [US2] Verify responsive status/report and protocol cleanliness during execution in tests/test_mcp_stdio.py.

## Phase 5: US3 Cancellation and Disconnection

Independent proof: cancel/EOF cleanup prevents harmless delayed descendant markers;
terminal races preserve the actual outcome and restart never auto-replays uncertain work.

- [X] T017 [US3] Implement idempotent cancellation, reason recording and cleanup-before-slot-release in duet/mcp_control.py.
- [X] T018 [US3] Implement graceful EOF/server shutdown and cleanup deadline handling in duet/mcp_server.py, retaining the active slot while any owned task remains alive.
- [X] T019 [US3] Add cancellation before/after persistence/registration, normal completion races, noncooperative cleanup, second-instance ownership and abandoned execution versus unused preparation recovery tests in tests/test_mcp_control.py.
- [X] T020 [US3] Test client disconnect and descendant marker cleanup natively in tests/test_mcp_stdio.py; report abrupt-host-kill limits without overstating guarantees.

## Phase 6: Cross-Cutting Verification and User Documentation

- [X] T021 Run targeted MCP and full legacy suites on native Windows/Linux using .github/workflows/tests.yml; change CI only for the optional dependency/test invocation needed by this feature.
- [X] T022 Perform an authorized Codex host smoke check using the deterministic demo and record versions/results in docs/validation.md without private paths or logs.
- [X] T023 Replace proposed-only commands with verified instructions in docs/guides/mcp-usage.md and specs/002-mcp-bootstrap/quickstart.md after runtime checks pass.
- [X] T024 Update README.md and docs/README.md capability status, limitations and release evidence, then review all spec success criteria and unresolved failures.

## Dependencies and Parallel Work

Setup T001-T002 -> foundation T003-T006 -> US1 T007-T011 -> US2 T012-T016 ->
US3 T017-T020 -> final verification T021-T024. Within each story, the implementation
and its tests share files or depend on unsettled contracts, so no task is marked
parallel by default. Read-only review can occur independently. The small bootstrap
is not an occasion to introduce unneeded concurrent implementation changes.

US2/US3 share manager lifecycle with US1 and must be integrated before release.
US1 is a demonstration checkpoint, not a release that may omit safe shutdown.

## Requirement Mapping

FR-001/013: T001, T009, T011, T016. FR-002/003/004: T003, T007-T011.
FR-005/017/019: T004, T008, T010-T011, T019. FR-006/007/009: T012-T016.
FR-008/018: T005-T006, T017-T020. FR-010/014: T005-T006, T012, T021.
FR-011: T003-T004, T014-T015. FR-012/016: T010-T011, T020-T022.
FR-015: T023-T024. All SC-001..008 require evidence before marking the feature done.

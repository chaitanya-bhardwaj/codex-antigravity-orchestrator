# Execution Design Review

Status: execution contracts implemented, 2026-11-12; local and final native CI verification passed. Real builders remain unavailable.

## Coverage

| Requirements | Planned design/verification |
| --- | --- |
| FR-001..003 | Exact approved run/manifest binding, task graph and phase/status projection; stale and dependent-action cases |
| FR-004..007 | Typed action category union, deny precedence, one-use grants, separate capabilities, publication and merge confirmation |
| FR-008..010 | Single session transaction and counters, operation replay, durable attempt lifecycle; planning/execution cross-process contention |
| FR-011..013 | Owner-aware reconciliation, terminal evidence guards, telemetry and conservative authority invalidation; crash/late-result cases |
| FR-014..016 | Dependency eligibility, idempotent rejection threshold decisions, fixture-only acceptance; no scheduler or real completion claim |
| FR-017..018 | Strict schema upgrade/backup and bounded persistence, deterministic demo/full regression/native matrix |

All six success criteria have concrete scenarios in quickstart.md. The 34-task
implementation list now exists in tasks.md. This table is design coverage, not
implementation completion.

## Resolved design findings

- Use live session counters, never the historical remaining_calls in plan approval.
- Reuse approval content digest while advancing the session version for history.
- Expand usage reporting to both planning and execution; missing telemetry remains unknown.
- Upgrade schemas explicitly and preserve older state; old binaries must fail safely.
- Reserve calls and consume grants in one save, not two independently authoritative files.
- Permission allow and actual executability are distinct. Real dispatch stays blocked.
- Terminal task/attempt evidence needs explicit guards; copying planning attachment code unchanged is insufficient.
- SC-001 was refined to distinguish pre-reservation authority rejection from an input change after reservation. A later freshness failure must preserve that reservation under FR-010. No external filesystem freeze or exactly-once effect claim is made.

## Gates before implementation

Dependency-ordered tasks have been generated. The first cross-artifact analysis
found three design gaps, resolved with user-authorized document edits:

| Finding | Resolution | Task coverage |
| --- | --- | --- |
| High: actions had no authoritative storage location | execution.actions plus bidirectional task indexes, same-run/task attempt references and session-wide quota validation | T004/T015/T017 |
| Medium: escalation decision values/effects undefined | continue/block, rationale/history, due-boundary guards, user/lead evidence distinction and unavailable public all-approved continue | T007/T026/T027/T028 |
| Medium: fresh demo session bootstrap unspecified | Separate no-session/no-version bootstrap; fresh sibling project/session, initial version 0, no overwrite or implicit replay | T029/T030/T033 |

These edits change no accepted product goal and authorize no runtime action.
The read-only consistency analysis was rerun before implementation with no remaining blocking findings.

Review strict state bounds, manifest confirmation, owner-lock ordering, fixture-only
acceptance and the reservation/launch gap during that analysis. No paid validation
or live builder run is authorized by this plan. Future real containment requires
its own reviewed feature and native proof.


## Implementation evidence

The foundation, four stories and fixed offline demo are implemented. Full local
Windows suite: 125 tests with one platform skip; installed wheel demo/help passed
without optional MCP or runtime Spec Kit. Native execution CI is pending. The earlier
proposed-design sections above record the planning stage rather than remaining work.

FR001-003: prepare/source/manifest/replay tests and task projections. FR004-007:
category/preset/deny/combined-scope tests and no public dispatch. FR008-010: session
accounting, separate-process contention, cancellation and unknown-save tests.
FR011-013: evidence conflict/late-result/reconcile/retry and source/settings cases.
FR014-016: dependency readiness, exact fixture review and both escalation modes.
FR017-018: schema/backup/write failures, demo and full existing regression suite.
SC001-005 have corresponding local fixture proofs; SC006 awaits native CI. None of
this establishes real builder execution, complete code correctness or token savings.


SC006: native matrix 43194169082 passed four jobs with 125 tests each and one
platform skip per job. Final scope review also rejects moved overlapping sessions
on every shared Store transaction; its new regression requires the final CI rerun.
This guard retains the original create-time non-overlap rule across later reloads.


## Final verification, 2026-11-12

All 34 tasks are complete for this bounded feature. Final commit 519dca9 passed
native CI run 43195052862 on Windows/Linux Python 3.11/3.13:126 tests per job,
one platform-specific skip. Full local Windows suite also passed126 tests with
one POSIX-only skip. Earlier pending-CI statements above are historical checkpoints.
https://github.com/chaitanya-bhardwaj/codex-antigravity-orchestrator/actions/runs/43195052862

All FR001-018 and SC001-006 now have the stated deterministic/native evidence.
The result remains execution contracts with simulated agents, not an actual project
builder. No live provider calls were used to implement or validate spec003.

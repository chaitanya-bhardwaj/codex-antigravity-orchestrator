# Planning Implementation Review

Reviewed before implementation against spec001, proposed plan/data model and constitution 1.0.1.

- The 14-item requirements-quality checklist is complete. No unresolved product question blocks task generation.
- Scope is a CLI/service planning prototype, then expanded MCP, with app work later. It does not authorize builders, installs or paid development calls.
- Keep JSON state separate from legacy investigation State. Every mutable user request needs an operation ID and expected version. Reserve calls before launching and do not hold mutation locks across agents.
- Concrete schema bounds and canonicalization must be added during T001, rather than invented differently by separate modules.
- Real Codex restrictions are not yet verified. T014 must establish supported restrictions before real planning can be presented as available. Injected deterministic leads prove state behavior only.
- The technical plan's CRLF-baseline text is historical: bootstrap fixed that assertion and passed native Windows/Linux CI. New failures must be compared with that passing baseline.
- All 21 requirements map to the task phases: FR001/002/020 -> T007/T015; FR003/005 -> T003/T013; FR004/008/009/016 -> T013/T016/T018; FR006/007/017/018 -> T006/T009/T014; FR010/011/012/014/019 -> T004/T008/T011/T012/T015; FR013 -> T002/T012; FR015 -> T007/T015/T018; FR021 -> T010.

No new runtime dependency is required. No diagrams or GUI framework are required for this checkpoint. Final coverage and limitations will be recorded after tests, without marking unresolved tasks done.

## Planning Prototype Verification

The local Windows Python 3.14 full suite passed: 83 tests, 82 passed and one
POSIX-only skip. The planning module contributes 28 deterministic tests, with no
real Codex/Antigravity calls. A built wheel was installed into a fresh environment
without MCP or Spec Kit; embedded prompt and MIT license loading passed.

Completed proof includes CLI create/show/revise/approve, exact/stale approvals,
questions and changed answers, required-task coverage, invalid graphs, retired IDs,
denied source reads, dirty-project preservation, allowance accounting, operation
replay, active/late/uncertain attempts, evidence-gap reconciliation, Git-init scope
and failure boundaries, source-stale exports and an explicit simulated demo.

The contract now records exact prototype bounds and canonical digest version 1.
The CLI model-generation path fails closed with capability_unavailable before any
call is reserved. Official Codex noninteractive/configuration docs and installed
0.167.0-alpha.3.2 help were inspected; an enforceable all-tools-disabled adapter has
not been established. This is a remaining implementation task, not a claim that
Codex cannot support the feature. No paid capability experiment was run.

| Success criterion | Prototype evidence and remaining gap |
| --- | --- |
| SC001 plans for supported examples | Injected-lead Python CLI/small-web and manual CLI journey pass; real lead pending |
| SC002 valid unique task graph | Validation/coverage/retired-ID tests pass |
| SC003 permissions match summary | Preset/override/denied-read tests pass; builder dispatch enforcement is later work |
| SC004 stale approvals rejected | Version, settings, selected source and exact digest tests pass |
| SC005 no blind repeated calls | Replay/restart/uncertain/evidence-gap tests pass with injected leads |
| SC006 allowance conservation | Reservations, invalid replies, cancellation and explicit retries pass |
| SC007 native Windows/Linux | Local Windows passed; new feature CI results pending at this checkpoint |

Spec001 remains in progress until T014 is implemented and verified. Approved plans
are not executed builds. Expanded planning MCP tools and an app are not part of this
prototype checkpoint. No whole-project correctness or token-saving claim is made.

# MCP Bootstrap Document Analysis

Reviewed 2026-11-11 against constitution 1.0.1, spec, plan, model, contract and tasks.
This is a documented consistency review; it is not runtime test evidence.

## Findings Resolved in the Baseline

- Disconnect and concurrency staging now match user answers: stop on graceful close,
  one active investigation per storage root. Full independence/parallelism remain later.
- Duplicate start checks precede busy checks, preventing a lost-response retry from
  becoming a second run or an incorrect busy result.
- Process-wide signals/stdout need managed hooks; T005/T006 cover those compatibility risks.
- Terminal reasons distinguish cancellation, budget stops and catalog completion.
- Instance ownership is required across server processes, not just coroutines.
- Known run IDs map to bounded reports; caller-supplied read paths are not permitted.
- Cancellation of a control request does not itself cancel an accepted run.
- Tasks include protocol-level fixture tests and graceful EOF cleanup before release.
- Report continuation binds immutable snapshot versions and explicit size/retention bounds.
- Persist/register is protected from individual request cancellation once consumption begins.
- Cleanup timeout retains ownership while the task lives; it cannot free a busy slot.
- Restart reconciliation changes abandoned executions, not unused preparation records.

## Remaining Engineering Gates

- Verify proposed SDK release/API/host compatibility before dependency addition.
- Measure the proposed cleanup deadline against actual client shutdown behaviour.
- Verify native descendant containment and document abrupt-kill limitations.
- Do not treat confirmation digest as independent human authentication.
- The old Windows newline failure remains known until a separately reviewed fix.

No unresolved product clarification or knowingly uncovered functional requirement
remains in this feature. All 19 requirements map to proposed work. Engineering gates
are explicit setup/verification tasks, not claims of compatibility already achieved.
All 24 tasks remain unchecked. Feature is ready for implementation-plan review.

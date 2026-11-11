# Duet Verification Scenarios

Drafted 2026-11-11. These are proposed future checks, not tests that already exist.
The source-grounded existing test baseline is in docs/prototype-audit.md. Initial
planning requirements are in specs/001-project-planning/spec.md. Later milestone
labels refer to docs/delivery-roadmap.md, not approved technical specifications.

## How to Use This Matrix

Use simulated agents and disposable fixture repositories for deterministic checks.
Each test must inspect observable state and effects, not merely match the engine's
own success message. Use native Windows and Linux for platform-sensitive behaviour.
Live adapter checks require their own explicit scope and allowance.

| ID | Trigger and setup | Observable outcome to require | Owner |
| --- | --- | --- | --- |
| V01 | Create plan from existing fixture with dirty user files | Plan names compatibility boundaries; original dirty files remain byte-identical | 001 |
| V02 | Propose duplicate tasks or a dependency cycle | Readiness blocked with actionable item references | 001 |
| V03 | Reopen draft with settled answers | Same answers/revision restored; no duplicate paid planning call | 001 |
| V04 | Approve stale revision after a second session edits it | Stale confirmation rejected; current diff presented | 001 |
| V05 | Edit permissions or limits after approval | Changed settings require reconfirmation; old authority cannot dispatch changed work | 001, 002 |
| V06 | Choose preset then override one action | Final summary and actual decisions use the override consistently | 001, 002 |
| V07 | Harness cannot support requested policy | User sees restriction; execution does not silently use weaker permissions | 001, 002, 004 |
| V08 | Two workers request the one remaining builder call | Exactly one reservation succeeds; no overspend or lost update | 002, 006 |
| V09 | Launch reserved call then lose the reply | Reservation retained; unknown outcome distinguished from validated completion | 002, 005 |
| V10 | Replay an unchanged completed request | Saved validated result reused without another call | 002, 004 |
| V11 | Same prompt but changed source or plan revision | Old result cannot silently authorize current work | 002, 004 |
| V12 | Invoke a test command that also attempts file deletion | Policy/isolation handles actual effects according to the defined contract; test label alone grants no extra permission | 002, 003 |
| V13 | A process attempts actions outside selected workspace | Defined confinement boundary enforced or capability blocked; truthful limitation reported | 002, 003 |
| V14 | Create two worktrees from one accepted base | Changes stay isolated and original checkout stays intact | 003 |
| V15 | User edits starting branch during a task | User work preserved; stale integration detected before merge | 003, 006 |
| V16 | Builder writes files, then crashes before result | Work captured as uncertain/unaccepted; no automatic accepted commit claim | 003, 005 |
| V17 | Ask to undo accepted work with subsequent user edits | Defined protected recovery path; no blanket destructive reset of user changes | 003, 005 |
| V18 | Review batch accepts A and rejects B | A stays accepted; B receives corrections; neither is miscounted on resume | 004 |
| V19 | Seed defect that builder tests miss but acceptance check catches | Review/final verification rejects and records concrete evidence | 004, 008 |
| V20 | Third rejected task attempt in basic mode | One durable input request; independent task can proceed | 004, 006 |
| V21 | Third rejection in all-approved mode | Lead may revise approach within scope/limits; bounded unresolved work becomes blocked | 004, 006 |
| V22 | Agent claims success with missing or malformed evidence | Task remains unaccepted; diagnostic identifies missing evidence | 004 |
| V23 | Source changes after successful review but before integration | Review is invalid for new change; recheck required | 004, 006 |
| V24 | Chat disconnects during approved build | Worker continues under limits; reconnect reveals same run | 005, 007 |
| V25 | User requests pause during active file edit | Specified safe pause behaviour occurs; status distinguishes request from completed pause | 005 |
| V26 | User explicitly cancels rather than disconnecting | Cancellation stops owned work according to contract, preserves progress and releases ownership | 005 |
| V27 | Worker leader exits while child still holds output pipes | Process cleanup completes within documented deadline; child cannot continue unowned work | 005 |
| V28 | Coordinator is killed abruptly and restarted | Ownership/reconciliation prevents duplicate owners and blind replay of uncertain effects | 005 |
| V29 | Two independent tasks and a third depending on both | First two can overlap; third waits for accepted integrated prerequisites | 006 |
| V30 | Two tasks unexpectedly modify same interface | Conflict detected and reconciled; lead cannot report both accepted solely from isolated tests | 006 |
| V31 | One blocked task and one task sharing its unresolved contract | Shared-contract task remains blocked; genuinely independent task runs | 006 |
| V32 | Lead increases worker count while resources/budget are constrained | Runtime respects configured bounds even if model requests excess workers | 006 |
| V33 | Child agent independently launches model subagents | Every permitted call is accounted for; unsupported accounting blocks claimed budget guarantees | 002, 006 |
| V34 | Two clients send approve/start for the same run revision | At most one execution starts; other client sees the same durable identity | 005, 007 |
| V35 | Permission denied while original client is disconnected | Run records request/denial; reconnect does not imply consent | 005, 007 |
| V36 | Every task marked done but integrated acceptance check fails | Project remains incomplete; failure maps to requirements and recovery work | 008 |
| V37 | A required check cannot run or needs human inspection | Handoff marks it unverified; project completion cannot hide the gap | 008 |
| V38 | Push/deploy requested without approved plan permission | No publishing occurs; user sees the missing authorization | 002, 008 |
| V39 | All-approved local build with push/deploy not in approved scope | Broad preset does not invent publishing work | 002, 008 |
| V40 | Provider supplies no token information | Missing usage explicitly reported rather than zero or inferred savings | 004, 009 |
| V41 | Provider returns unknown error text | Preserve evidence and unknown classification; no fabricated reset countdown | 004, 005 |
| V42 | Fresh user follows sample setup | Reproducible demo without maintainer paths; simulated mode needs no live accounts | 009 |
| V43 | Later lead fallback with configured alternative | Basic mode asks; all-approved switches under scope/budget, retaining evidence and review context | Later Claude lead |

## Cross-Platform Cases

Use spaces and non-ASCII paths, long prompts, CRLF/LF output and invalid UTF-8 logs.
Verify exact argument passing for prompt text containing quotes, dollar signs and
ampersands. Test native executable resolution and rejected wrapper forms explicitly.
Exercise deadline, output overflow, cancellation, process-leader exit and containment
assignment failure with harmless markers in disposable directories. Record actual
skips and their reasons. Python version and OS belong in every reported baseline.

Raw evidence hashes and displayed text have different purposes. Define whether text
normalization is presentation-only and retain reproducibility of raw failure records.
Do not fix an assertion by silently changing all evidence semantics.

## What Counts as Proof

- A permission test observes both the decision and whether the side effect occurred.
- A recovery test restarts an actual disposable process or reconstructed durable state
  at the relevant boundary; it checks call counts and filesystem outcomes afterward.
- A parallel budget test forces competing reservations rather than running calls serially.
- A code-review test uses a known seeded defect and checks whether evidence catches it.
- A completion test examines integrated accepted code, not independent worktrees alone.
- A platform claim names native runs; a configured CI matrix alone is not proof.

## Remaining Policy Decisions

Detailed specs must define command-side-effect enforcement, safe pause/undo semantics,
subagent accounting and what constitutes complete verification for supported project
types. These cases identify the contracts that need answers; they do not silently
choose the implementation or prove enforcement is already possible in every harness.

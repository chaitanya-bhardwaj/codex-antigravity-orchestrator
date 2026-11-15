# Test Strategy

Documentation baseline, 2026-11-11. This distinguishes observed tests from proposed
coverage. Detailed future scenarios are in [the verification matrix](verification-scenarios.md).

Release scope amendment, 2026-11-15: validate the serial package/MCP workflow before
optional parallel/detached capabilities. Required proof includes real file edits,
review/correction, accepted-base integration, installed MCP control and fresh package
installation outside the source checkout. Keep deterministic tests and separately
authorized live checks distinct. No frontend/site testing is a current release gate.

## Observed Baseline

The imported native Windows Python 3.14 offline run executed 33 tests: 31 passed,
one failed and one POSIX-only test skipped. ProcessTests.test_exit_event_and_pipes
expects LF output while Windows print emits CRLF. Raw evidence hashing must be
preserved when deciding the proper fix. The CI matrix declares Ubuntu/Windows and
Python 3.11/3.13; configuration alone does not prove those jobs passed.

Existing tests cover validation, bounded actions, saved identity and lock checks,
call reservations, fake-agent handoffs, output/deadline cleanup, fresh failure
confirmation and latest-result precedence. These tests do not establish MCP, writable
builds or parallel scheduler correctness. See [audit](prototype-audit.md).

## Verification Layers

1. Schema/state tests for invalid inputs, stable identities and revision checks.
2. Process fixtures for output, cancellation, shutdown, descendants and failures.
3. Official MCP SDK client/server tests over real stdio framing and tool calls.
4. Offline end-to-end fixture investigations and later project-building scenarios.
5. Separately authorized real adapter smoke checks with exact model/effort/allowance.
6. Native platform/packaging checks and fresh-user setup walkthroughs.

Use deterministic simulated agents for the default suite. Simulations must be visibly
selected and cannot silently become real model calls. Live tests remain opt-in.
No arbitrary coverage percentage is imposed. Critical invariants need tests that
fail when the prohibited side effect, duplicate call or stale approval occurs.

## First MCP Acceptance

Require spec002 SC-001 through SC-008 plus disconnect and single-active ownership
coverage. Test repeated starts after response loss, concurrent start/cancel races,
missing report, malformed checkpoint, unknown run IDs, changed preparation identity,
protocol stdout separation and a second server instance using the same storage root.

A real client should still inspect status while a delayed investigation runs. Do not
mock away framing and lifespan behaviour. Native Windows tests must cover the gated
child cleanup path. POSIX abrupt host death is documented as an interruption limit.

## Planning Acceptance

Use spec001 and its quickstart for scope consent, local init, plan revisions, answers,
shared call reservation, late replies and two-client stale mutation cases. Verify
unchanged project bytes and no builder calls. Agent restrictions need actual capability
checks before an authorized live integration test.

## Full Product Acceptance

Use Python CLI and small-web fixtures with acceptance requirements selected before
building. Include seeded defects, partial batch acceptance, integration conflicts,
blocked independent/dependent tasks, reapproval, undo with user changes and final
unverified requirements. Count worker calls against the shared run allowance.

## Evidence and Reporting

Record commit, platform, Python/Git/agent versions, commands, exit codes and meaningful
logs. Keep private paths, prompts and live usage evidence outside version control.
Reports distinguish passed, failed, skipped and unverified. Preserve pre-existing
failures distinctly. Do not turn an inability to run a test into a passing result.

Compare Codex-only and Duet on matched briefs and acceptance checks. Report all model
usage available, elapsed time, human interventions, failed attempts and missing data.
Parallel measurements include integration and review time, not just builder duration.

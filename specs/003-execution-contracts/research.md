# Execution Contract Research

Design findings, not implementation verification.

## Shared storage and accounting

**Decision**: Execution records live in the existing session snapshot. Both services
reserve using shared helpers under session.lock; usage.codex/agy remain authoritative.

**Rationale**: PlanningService.generate currently saves its usage increment and
attempt together. Store.transaction reloads under FileLock; atomic_json saves the
snapshot. A copied execution balance could overspend after interleaved requests.
plan_approval.remaining_calls is historical, never the current allowance authority.
content() excludes usage/history, allowing reservations without changing plan approval.
Update Store.validate and _usage_summary to account for both attempt collections.

**Alternatives**: Separate ledgers introduce dual-write recovery. SQLite could be a
future option but requires moving all authority now. Its transaction machinery is
more than file replacement: [SQLite atomic commit](https://www.sqlite.org/atomiccommit.html).

## Compatibility and durability

**Decision**: Read schema 1 unchanged. Confirmed execution preparation upgrades once
to schema 2, saving a private original-byte backup before the main snapshot save.
Malformed or unknown schemas fail without repair. Every planning mutation preserves
schema-2 execution records. Older binaries must fail explicitly rather than drop data.

**Rationale**: Current Store.validate requires schema 1 and exact root fields.
atomic_json fsyncs a temporary file, replaces the destination and syncs the directory
on POSIX. Reuse it while reporting Windows/power-loss/filesystem limitations.
[Python os.replace/fsync documentation](https://docs.python.org/3.11/library/os.html#os.replace)
does not make external actions transactional. Windows native failure tests remain
required; network filesystems and synchronized multi-host writers are unsupported.

**Alternatives**: Silent schema-1 additions obscure downgrade compatibility; separate
authoritative files recreate dual-write problems. No new runtime dependency needed.

## Permissions and executable authority

**Decision**: Trusted typed action kinds infer required categories; declared categories
can add restrictions, never remove them. No arbitrary shell action or dynamic CLI
executor import. Displayed policy results are not reusable launch tokens. Dispatch
rechecks authority and consumes grants with reservations in one transaction.

**Rationale**: Existing settings already resolve allow/ask/deny. Merge requires an
extra explicit preapproval even where the preset says allow. Free-text plans cannot
safely infer publication scope; a confirmed execution manifest must link declared
push/deploy scopes to approved requirement IDs. No real publishing adapter exists.

**Alternatives**: Model-authored consent and permission labels do not enforce OS
restrictions. An action named test can still have arbitrary side effects.

## Ownership, evidence and replay

**Decision**: Per-attempt owner lock before session.lock; never await executor work
inside the session transaction. Recovery takes the same owner lock nonblockingly.
Exact command/request replay returns saved results; pending responses never relaunch.

**Rationale**: Existing generation.lock/recovery provide a pattern. Execution evidence
needs additional run/task/action/attempt identity and terminal guards; do not copy
_finish blindly. Reservation without acknowledgement is uncertain, not proof of no
launch. Planning recovery must never interpret execution evidence as a planning reply.

**Alternatives**: Timeout-only recovery cannot prove an owner stopped. Exactly-once
external effects cannot be promised. Background supervision is a later feature.

## Fixture boundary and changes to inputs

**Decision**: Public controls manage metadata. Production real dispatch/acceptance
are unavailable. The built-in demo uses injected deterministic actions and labels
all evidence simulated. A fixture-only matching review can show dependency progress.

**Rationale**: No worktree or real builder/review boundary has shipped. Selected-file
freshness is bounded observation, not a freeze of arbitrary project state. Future
adapters must validate containment and context at launch. Conservative invalidation
blocks all tasks when settings change; independent tasks continue only when authority
can still be proved valid.

**Alternatives**: A real-agent experiment expands scope and needs a separate live
allowance. A builder self-report cannot substitute for review.

## Research limits

Inspected planning models/store/service/CLI, platform FileLock, atomic_json and CI.
A read-only research agent independently reviewed accounting and compatibility.
DevRelay tools were unavailable, so no community consensus or DEV source is claimed.
Official references support storage semantics; native behavior still needs tests.
All unknowns for this bounded design are resolved; future workspace isolation,
scheduler and independent process ownership remain separate features.

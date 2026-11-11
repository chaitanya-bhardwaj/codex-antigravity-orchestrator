# ADR-003: Local Worktrees and Efficient Parallel Builders

Status: worktrees, automatic accepted commits and lead-chosen concurrency accepted.
Scheduling, integration and undo implementation remain proposed future design work.

## Context

Builders should work quickly in parallel without sharing editable files. The user
may already have local changes. GitHub availability must not be necessary.

## Decision

Use separate local Git worktrees and task branches, accepted base revisions and
recorded review candidates. The lead chooses useful workers within budgets/resources
and task constraints. Integrate accepted work through checked revisions before
whole-project completion. Keep accepted work on the project branch until authorized merge.

## Alternatives

Several agents editing one checkout makes isolation and review identity ambiguous.
Branches without separate worktrees do not give simultaneous isolated working folders.
Copy-only workspaces preserve files but do not provide the agreed Git recovery history.

## Consequences

Need a conflict scheduler, atomic shared call reservations and integration tests.
Git undo cannot undo external deployments or provider calls. Initial repository
creation must not stage private user files without a defined consented baseline path.

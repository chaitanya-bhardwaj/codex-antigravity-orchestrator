# Task Workspace Research

Status: proposed design, 2026-11-13. The native probe below is narrow Windows
research evidence, not verification of the future workspace service.

## Shared session integration

**Decision**: Schema 3 adds workspace records, candidate records and a mutation
journal beside execution, preserving all existing IDs, approvals and usage.

**Rationale**: Store.validate accepts exact schema-1/2 fields; execution validation
accepts only runs/actions/attempts. Workspace Git management is not an agent call.
ExecutionService.dispatch reserves a call and permits exactly FixtureExecutor;
routing local Git through it would miscount usage and blur the fixture boundary.
Store.upgrade currently returns only for schema 2: it must preserve schema 3 rather
than resetting execution data when an execution run is prepared later.

**Alternatives**: A sidecar authoritative ledger needs cross-file transactions.
Adding fields silently to schema 2 hides downgrade incompatibility. Broadly moving
all storage to a database is not required for this bounded feature.

## Repository ownership and journal

**Decision**: Coordinate through a fixed native FileLock in the verified Git common
directory. All Duet sessions use repository -> root -> workspace -> session lock order.
Persist a pending exact intent, release session.lock, mutate Git, then attach proof.
An interrupted intent blocks overlapping operations until explicit reconciliation.

**Rationale**: A lock under one session or user-selected work_root cannot coordinate
other sessions using the same repository. Git's own ref locks do not prove Duet task
ownership. The common directory, registration, locked reason, owned ref and external
ownership record jointly identify resources. A path alone is insufficient.

**Alternatives**: Long session locks obstruct unrelated controls and cannot make
external Git effects atomic. Timeouts alone cannot establish operation failure.

## Worktree creation and removal

**Decision**: Create a generated task branch/worktree at a full pinned object ID,
with --no-checkout and --lock. Materialize only after ownership checks, using the
controlled read-tree/checkout-index path. Do not use -B, --force or broad pruning.

**Rationale**: Git documents explicit worktree registration, shared repository data,
machine-readable listings and protected locked worktrees. Clean removal is available
without forcing; Duet additionally rejects ignored content and active/uncertain
owners. See [git-worktree](https://git-scm.com/docs/git-worktree) and
[git-checkout-index](https://git-scm.com/docs/git-checkout-index).

**Alternatives**: A generic copy loses branch/commit relationships. A separate clone
violates the accepted shared-local-repository worktree design and adds synchronization.
Force cleanup could discard unknown work and is excluded.

## Controlled Git execution

**Decision**: Native argv-only runner, exact command allowlist, fresh Git environment,
empty global/system configuration, hooks disabled per command, no fsmonitor,
external diff/textconv, automatic maintenance, signing or lazy fetch. Reject special
repository/filter/attribute configurations that the profile cannot safely reproduce.

**Rationale**: Git has executable hooks and configurable behavior; a directory copy
is not an OS sandbox. Official controls include core.hooksPath, optional-lock and
lazy-fetch suppression, configuration-file selection and alternate indexes. See
[Git environment/options](https://git-scm.com/docs/git) and
[hook behavior](https://git-scm.com/docs/githooks). No environment profile proves
containment against an uncooperative local process.

**Alternatives**: Inheriting arbitrary Git environment/configuration or running
porcelain commands with hooks enabled makes incidental effects hard to bound.
Installing special tools or fetching missing objects expands authorization.

## Exact candidate capture

**Decision**: Build a candidate from captured allowed bytes using a private index,
raw blobs, a tree and one-parent commit. Save the intended commit identity before
compare-and-swap of only the owned task ref. Then synchronize only the task index.

**Rationale**: The parent is the latest recorded candidate, initially the immutable
workspace base. Earlier candidates remain unchanged; no change means no new commit.
Git supports raw hashing, alternate indexes, explicit commit creation and expected-old
ref updates: [hash-object](https://git-scm.com/docs/git-hash-object),
[read-tree](https://git-scm.com/docs/git-read-tree),
[update-index](https://git-scm.com/docs/git-update-index),
[commit-tree](https://git-scm.com/docs/git-commit-tree),
[update-ref](https://git-scm.com/docs/git-update-ref).

**Alternatives**: git add -A/git commit can include unintended files or depend on
index state. Updating the starting branch would violate preservation. A commit
message saying accepted cannot substitute for later review evidence.

## Native disposable probe

An ignored local research script used Git 2.50.1.windows.1 in a fresh temporary
repository, not the project repository. It created a no-checkout locked worktree,
materialized a regular source file, captured a raw-byte candidate through a private
index, updated its task ref with the expected parent, synchronized the task index,
and removed the clean worktree while retaining its branch. Assertions passed for
starting source bytes, starting index bytes, starting HEAD, exact candidate content,
absent hook markers and retained branch. No agent/network calls occurred.

This proves one proposed mechanism on Windows, not full hostile-config suppression,
crash durability, service authorization, path-race safety or native Linux behavior.
Those require implementation tests. No probe resources were left in the real repo.

## Source review and research limits

A separate read-only research agent inspected shared Store, session accounting and
ExecutionService. Findings include explicit schema evolution, current-authority
creation/capture, narrowly authorized stale-run cleanup, repository-wide ownership,
active/uncertain task exclusion and distinct Git object-ID validation. All are
incorporated in data-model.md and the control contract.

DevRelay community tools were unavailable; no DEV consensus is claimed. Official
Git sources above support command semantics; the repository's requirements determine
the chosen boundaries. No unresolved design choice requires new product permission.


## Post-analysis design corrections

The first task analysis found one high-priority cross-session recovery gap and two
medium specification gaps. They were corrected with explicit user authorization.
contracts/ownership-protocol.md now makes repository receipts durable across sessions,
requires stopped-process proof and defines root header/creator/slot provenance.
contracts/git-profile.md fixes exact command/environment/configuration forms and
routes approval inspection through the same profile instead of the older Git helper.
The local Git accepted the required global flag prefix in a read-only --version check.
This is not native enforcement proof; corresponding implementation tests are required.

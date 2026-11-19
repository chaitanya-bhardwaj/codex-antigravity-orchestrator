# RFC-002: Parallel Runtime, Independent Ownership and Recovery

Status: future design outline. Product requirements P08, P09, P11, P13.

Scope amendment, 2026-11-19: parallel workers are backlog; automatic execution after
chat closes is removed. Detached-supervision sections below are historical and
superseded. Neither is required for the working package/MCP release. Retain necessary
serial stopping/recovery and independent-task selection in current feature contracts.

## Problem and Outcome

Run useful independent tasks concurrently and survive chat disconnect without losing
control of budgets, edits or paid attempts. This extends bootstrap lifetime explicitly.

## Required Contract

One authoritative owner serializes transitions and call reservations. The lead proposes
worker concurrency and tasks; the scheduler validates dependency/resource/permission
constraints. A waiting task does not block genuinely independent work. Shared unresolved
interfaces remain dependencies even if task descriptions mention different files.

The full worker has discoverable local ownership and a control interface used by all
clients. Client disconnect, worker crash, user pause and cancellation have distinct
state transitions. No client may independently replay an uncertain attempt.

## Recovery and Undo

Reserve calls before launch. Track active child calls or block unaccountable recursive
subagents. Persist event/attempt identities. Pause reaches a specified safe boundary.
Reconcile files, commits and evidence after interrupted edits. Undo must preserve later
user changes and state which external effects cannot be rolled back.

## Verification

Race workers for the final allowance; force conflicts and disconnects; kill a disposable
owner at reservation/edit/commit boundaries. Confirm independent tasks continue, dependent
tasks wait, duplicate owners cannot start and resource bounds remain enforced.

## Decisions Required Before Implementation

Supervisor lifetime and cross-platform startup, store transaction model, cancellation
deadlines, worker limits, dependency/conflict declaration, scratch quotas, multi-client
revision control and migration from bootstrap control records.

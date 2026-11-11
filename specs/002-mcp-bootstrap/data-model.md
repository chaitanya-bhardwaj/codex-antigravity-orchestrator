# MCP Bootstrap Control Model

Proposed control schema version 1. Never rewrite legacy coordinator state.json.

## Registry

A private operator-owned JSON file defines aliases, configuration paths, descriptions
and demo/live identity. Validate aliases as bounded identifiers. Resolve all paths
at startup relative to the registry location. No secrets are stored in the registry.
All referenced configurations and project commands are trusted operator inputs.

## Control Manifest

control.json under the private run root holds schema_version, preparations,
operations and runs. Individual records carry timestamps. The instance lock grants one process ownership for
that root. The manager mutex guards short read/validate/write transitions. Reuse
atomic_json for complete snapshots; raw evidence files are not authority records.

Preparation contains preparation_id, alias, effective input digest, scope summary,
selected commands/models/efforts, limits, execution policy and created_at. Digest
includes configuration content plus current core tool/source/engine/platform identity.
No dynamic timestamp is part of the effective input digest. Repeated preparation is
read-only with respect to target projects and does not reserve agent calls.

Start operation maps operation_id to preparation_id, request digest and run_id.
An operation ID is bounded to 128 ASCII identifier characters. Reuse with different
contents is an operation_conflict. Same-content replay returns the existing run,
even when another active run means a new operation would be busy.

Run records are keyed by run_id and contain preparation_id, lifecycle state, reason,
timestamps, an optional structured core outcome and retained snapshot versions.
The preparation supplies the source alias; the run directory and report availability
are derived rather than duplicated in the manifest. Run IDs are server-generated opaque identifiers. Paths are constructed
from these IDs, validated within the run root and never accepted from tool callers.

## States

prepared -> starting -> running -> finished or failed.
starting/running -> cancelling -> cancelled after confirmed owned cleanup.
Abandoned execution states starting/running/cancelling -> interrupted when a new
server owner opens them. Unconsumed preparation records remain inspectable and must
pass fresh identity checks before start; they are not interrupted executions.
An unconfirmed cleanup deadline -> interrupted. Terminal status is immutable except
for explicit additional diagnostic metadata; no late cancel rewrites finished work.

Reasons include catalog_completed, user_cancel, client_disconnect, server_shutdown,
budget_exhausted, identity_changed, invalid_reply, execution_error and owner_lost.
Use structured core signals, not natural-language report parsing. A catalog finished
state can still contain blocked investigation tasks. This is not project completion.

## Start Transaction

1. Acquire manager mutex with exclusive instance ownership already established.
2. Validate operation replay/conflict before checking active ownership.
3. Revalidate prepared inputs and explicit caller confirmation.
4. Reject a distinct start if a starting/running/cancelling run owns the slot.
5. Allocate run directory and persist starting plus operation mapping.
6. Register one managed coordinator task before releasing the mutex.
7. Record running as core execution enters. Completion awaits cleanup, then persists
   terminal outcome and releases the active slot.

A crash between steps 5 and 6 leaves a consumed uncertain operation, not permission
to start it on reconnect. A start-tool request cancellation after durable scheduling
does not cancel the investigation itself; use explicit cancel or server shutdown.
This distinction prevents a lost tool response from becoming an ambiguous paid retry.
The short persist/register transaction must be shielded from individual request
cancellation once persistence begins. Cancellation before the boundary consumes
nothing; after it, complete registration exactly once or retain an interrupted
consumed operation if the server itself fails. Never relaunch a consumed operation.

## Cancellation

Under mutex, observe terminal state first, otherwise record reason/cancelling and
signal the owned task once. Await cleanup outside the mutex so status remains
responsive. Core outcome handling then resolves the normal-completion/cancel race.
Do not release active ownership merely because cancel was requested. If cleanup
times out while the owned task is alive, keep the slot reserved and disable new
starts until cleanup completes or this instance exits. An interrupted status alone
does not grant permission to overlap still-owned work.

## Output Bounds

Each report read returns a report_version identifying immutable bytes. A first read
captures a bounded-size snapshot for continuation. If the source changes during
capture, retry at most three times then return report_changing. Retain at most the
latest four snapshots per run, each at most 1 MiB; reject larger reports explicitly.
A new source version needs a new first read; evicted/unknown versions return
stale_report. Never combine chunks from different versions.
Report chunks use UTF-8 byte offsets and a default/maximum 32768-byte limit, with a
returned next_offset when more exists. Require limits of at least four bytes so a
single Unicode codepoint can fit. Offsets must be zero or previously returned
codepoint-boundary offsets. Read only the bounded chunk; hold incomplete trailing
UTF-8 bytes for the next read and return its byte boundary. Invalid underlying text
is an explicit report encoding error. Status summaries omit full logs. Never decode
an arbitrarily large report merely to truncate afterward.

## Ownership and Shutdown

Hold the instance FileLock for server lifetime. On normal EOF, disable new starts,
request cancellation, await managed cleanup and close the lock. Proposed overall
cleanup deadline is 10 seconds, validated against real host shutdown behaviour.
If the host force-kills sooner, the record may remain nonterminal and becomes
interrupted on next start. POSIX abrupt-death descendant cleanup is not guaranteed.

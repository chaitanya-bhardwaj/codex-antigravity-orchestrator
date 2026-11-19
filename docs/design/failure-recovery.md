# Failure and Recovery Model

Proposed full-product contract. Detailed state formats are specified per feature.
Current checkpoint safeguards are described in the prototype audit.

For the current package/MCP release, safe stopping, durable recovery and explicit
continuation are required; advanced undo remains backlog. Detached execution was
removed 2026-11-19. The full-runtime disconnect row below is historical and superseded.
Specify and test actual build-MCP disconnect behavior before enabling it.

| Event | Required behaviour | Work that may continue |
| --- | --- | --- |
| Basic-mode permission request | Save pending action and ask; no action before approval | Independent authorized tasks |
| Three rejected task attempts | Basic mode asks; all-approved lets lead revise within limits then block | Independent tasks |
| Missing dependency/tool | Record setup or task blocker; no silent global installation | Tasks not needing the dependency |
| Provider limit/authentication failure | Preserve call reservation/evidence; identify affected agent | Work not needing unavailable capabilities |
| Call budget exhausted | Stop new calls for that budget; preserve progress | Already authorized work not requiring extra calls |
| User changes requirements | Safely finish/stop current action; revise affected plan and reapprove | Work still valid under existing approval |
| User pauses | Record request and reach the specified safe boundary | None within paused scope after pause completes |
| Explicit cancellation | Stop owned operations and save available state | Other separately owned runs only |
| Chat disconnect in bootstrap | Request cancellation and await cleanup | None of that server's investigation |
| Chat disconnect in full runtime | Keep approved work running under limits | Independent authorized tasks |
| Crash after reserving call | Mark outcome uncertain unless matching committed evidence exists | Other independent work under remaining limits |
| Late result after plan edit | Keep evidence; do not replace newer content | Work valid under current approved revision |
| Integration conflict | Preserve worktrees and require lead reconciliation/review | Nonconflicting independent work |
| Failed final requirement check | Project remains incomplete; create scoped correction work | Valid independent tasks |

## Recovery Invariants

- Reserved, running, validated and accepted outcomes are different facts.
- No missing reply is treated as proof that a model/action never ran.
- Call consumption survives failed/interrupted attempts and increased limits.
- Repeating a control request is not a paid retry authorization.
- Reload under a lock before a state mutation; reject stale revisions.
- A readable report cannot authorize execution or establish acceptance by itself.
- Terminal outcomes cannot be retroactively overwritten by a late cancellation.
- Preserve partial work and original evidence before attempting reconciliation.

## Bootstrap Shutdown Contract

On ordinary connection close, stop accepting starts, record cancellation reason,
cancel the owned asynchronous investigation, await its process-tree and lock cleanup,
then finish server shutdown. A deadline bounds cleanup. If cleanup cannot be confirmed,
record interruption/uncertainty and report the limitation rather than claiming success.

POSIX processes launched into their own sessions can outlive an abruptly killed parent.
The bootstrap does not claim that SIGKILL or power loss can produce a final report
or guaranteed cleanup. Stronger independent supervision is later work.

## Open Runtime Details

Safe edit boundaries, external side-effect reconciliation, disk quota policy, worktree
undo with later user edits and cross-version full-runtime migrations need their own
specifications. These details are engineering gates before the corresponding feature
ships, not assumed guarantees of the current prototype.

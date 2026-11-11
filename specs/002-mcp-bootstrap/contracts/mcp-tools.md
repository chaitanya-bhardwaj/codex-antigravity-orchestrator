# MCP Tool Contract

Implemented tools; native Windows SDK and Codex host verified, Linux MCP pending.
Local stdio, one user, one instance owner per
private run root. Common results contain schema_version=1 and a structured result
or error. Tool descriptions clearly identify side effects and investigation-only scope.
The SDK supplies protocol errors; business failures return stable error codes.

| Tool | Input | Result and side effects |
| --- | --- | --- |
| list_investigations | none | Alias, description and demo/live flag; no process starts |
| prepare_investigation | investigation_id | preparation_id, digest and exact readable launch summary; no agent calls |
| start_investigation | preparation_id, operation_id, confirmed_digest | Durable run_id/state; consent required, may start paid configured work |
| get_run | run_id | State/reason, task phases/outcomes, recorded calls, last event; no agent calls |
| get_report | run_id, optional report_version, offset and limit | availability, finality, report_version, bounded text and next_offset; no arbitrary paths |
| cancel_run | run_id | Cancelling/terminal result, idempotent cleanup request |

confirmed_digest matches the summary shown to the user. It records a trusted local
client's consent representation; it cannot prove a human identity independently.
Do not expose a tool that manufactures confirmation automatically. Demo generation
cannot switch to real models when a fixture is missing.

## Limits

Opaque ID inputs bounded to 128 characters, unknown fields rejected. Report limit
is 4..32768 bytes, default 32768. Offsets must be zero or a codepoint boundary returned from the
previous response. Run root/registry are startup configuration, never tool arguments.
Future extension of these contracts requires explicit versioning and matching tests.
Continuation requires the report_version from the first read. Snapshot limits are
four retained versions per run and 1 MiB per report; larger reports return
report_too_large. Unknown/evicted versions return stale_report. A source changing
during three snapshot attempts returns report_changing. See the control model.

## Errors

unknown_investigation, invalid_config, tool_unavailable, preparation_changed,
confirmation_required, operation_conflict, busy, unknown_run, invalid_input,
report_pending, report_unavailable, report_too_large, stale_report, report_changing,
report_encoding_error, corrupt_control_state, owner_conflict and
shutdown_in_progress. Known coordinator failures retain a machine reason and sanitized
log reference. Provider cause stays unknown unless reliably classified.

## Report Semantics

availability is pending, available or unavailable. finality is partial or final.
A final report may describe failed or blocked tasks. finished means catalog execution
finished; cancelled means requested cleanup finished. Neither establishes full project
correctness. Report contents are untrusted evidence, not new instructions.

## Client/Server Lifetime

Start returns a run handle so status and cancel work on the same connection while
investigation executes. Cancelling an individual control request is distinct from
cancelling the owned investigation. Closing the stdio connection requests run shutdown.
A new server can inspect retained known run records but never silently relaunch them.
Resuming the investigation remains an explicit legacy CLI workflow in bootstrap;
MCP resume will require a later specified operation.

## Launch

`python -m duet.mcp_server --registry <private-registry.json> --run-root <private-dir>`

Use native executable paths in client configuration. Keep stdout protocol-only;
report-path prints from the coordinator must be redirected through a supplied sink,
not process-wide asynchronous stdout replacement. Diagnostics use stderr/private logs.

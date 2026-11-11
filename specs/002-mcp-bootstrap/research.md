# MCP Bootstrap Research Decisions

Reviewed 2026-11-11. Proposed technical choices, not implementation claims.

## R1 Official SDK and local stdio

Use the official Python MCP SDK v2, proposing the locally available 2.3.0 release
as an optional pinned dependency. Verify its package metadata and real client
compatibility during dependency setup. Keep investigation execution without MCP
extras. Manual JSON-RPC framing is unnecessary. HTTP hosting is outside bootstrap scope.
[Official SDK](https://py.sdk.modelcontextprotocol.io/)
[Package metadata](https://pypi.org/pypi/mcp/2.3.0/json)

The stdio binding reserves stdout for protocol, permits stderr diagnostics and
uses input-stream closure for normal shutdown. These determine output/lifespan tests.
[Stdio specification](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/stdio)

## R2 In-process managed coordinator

Choose one owned asyncio task calling the existing coordinator. Make core signal
management optional and report output injectable; obtain structured completion
reason. Preserve CLI defaults. No process-wide stdout redirection. The existing
run_process owns and cleans command descendants on cancellation.

Alternative: a coordinator subprocess would require separate status/control and
signal bridging to distinguish cooperative report generation from forced tree kill.
It can be reconsidered for the later independent supervisor. Source evidence:
duet/coordinator.py run, duet/platform.py install_signals, duet/process.py run_process.

## R3 Exclusive ownership and durable launch IDs

One instance FileLock per configured storage root plus one asyncio manager mutex.
Persist consumed operation/run mapping before scheduling; check duplicate operations
before busy. A competing instance must fail explicitly. Config/source locks in the
existing core remain additional protection, not a replacement for server ownership.
Alternative: only an in-memory active flag fails across server instances and restarts.

## R4 Explicit terminal reasons and shutdown races

Store cancellation request separately before cancelling. Coordinator.run currently
catches CancelledError and returns 1, also used for other stops. Classify with a
structured core outcome and the manager request, never by exit code alone. Normal
completion winning the race stays finished. Deadline-exceeded cleanup becomes
interrupted rather than falsely cancelled. Preserve core finally cleanup.

## R5 Read known run data; never accept artifact paths

Map opaque run IDs through the control manifest to private run directories. Read
bounded existing state/report files. A starting run may not have a checkpoint yet.
A cancelled run may have a partial report or none. Task evidence remains owned by
the coordinator, never mutated by the MCP adapter. Read-only checkpoint inspection
must not instantiate State and accidentally acquire or rewrite its ownership.

## R6 Local trusted caller confirmation

Preparation returns a digest and scope summary; start requires that preparation and
an explicit confirmed request. The local chat client must display it and obtain the
user's choice. An AI-supplied boolean is not independent human identity proof. The
bootstrap trusts a local user-authorized client, not adversarial multi-user clients.
Remote consent/authentication requires a separately designed trust model.

## R7 Recovery and profile compatibility

Abandoned starting/running/cancelling entries become interrupted on a new owner.
Do not automatically schedule them. An old start ID remains consumed; users inspect
saved evidence and explicitly initiate a recovery operation. Existing paid-attempt
and fingerprint rules remain enforced. Preserve both existing profiles; the generic
fake-agent example is the mandatory platform-independent acceptance path.

## Resolved Product Choices

User selected safe stop on chat close and one active investigation initially.
Independent supervisor and parallel project-building remain later milestones.

# ADR-001: Shared Core and Staged MCP Access

Status: shared core, MCP-first delivery, single bootstrap run and disconnect-stop
are accepted product choices. In-process wrapper design is proposed.

## Context

The existing Python coordinator performs bounded investigations. The product will
later build projects and run independently. The user wants MCP access first.

## Decision

Use a thin MCP adapter over existing investigations before the planning/build engine.
Propose one owned asyncio coordinator task with optional signal/output/outcome hooks.
Preserve the terminal defaults. Server lifespan owns graceful shutdown. Keep stdout
protocol-only and record structured reasons for termination.

## Alternatives

A fresh orchestration engine would delay the first useful MCP journey. A child
coordinator process would isolate server code but introduce cooperative control and
signal bridging. Full detached supervision is a later explicit lifecycle feature.

## Consequences

MCP delivery can be independently demonstrated with fake agents. Bootstrap work
stops on normal disconnect. Abrupt kills remain interruption limits. Future independent
execution changes ownership behind the same control interfaces rather than adding
another disconnected source of project truth.

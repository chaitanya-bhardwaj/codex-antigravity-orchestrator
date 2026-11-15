# Project Rules

Read the [accepted product decisions](docs/product-decisions.md) and
[documentation hub](docs/README.md) before changing Duet. Consult the local
`.specify/memory/constitution.md` when available; it is development guidance and
is not required to run Duet.

- Product requirements and accepted user decisions govern scope. Technical plans
  remain proposals until reviewed. Surface contradictions explicitly.
- Work in this existing orchestrator repository. Preserve the separate LFortran
  project and the legacy investigation behaviour unless a feature specifies change.
- MCP bootstrap 002 precedes project planning 001 in implementation order.
- Deliver an installable package and local MCP server; no standalone app/frontend.
  Follow the current release gates, preserving earlier expanded features as backlog.
- Prove required agent controls before expanding dependent implementation. Missing
  capability is a blocker to resolve, not grounds for a silent role/billing change.
- Reuse existing primitives where correct. Keep authority, evidence and model claims separate.
- Paid calls, publishing and effects outside the agreed scope need actual session authority.
- Verify lifecycle/permission changes with meaningful fixture and native-platform tests.
- Mark future commands/capabilities clearly. Never report documentation as runtime proof.
- Keep credentials, local configs, run state, logs and executable caches out of Git.
- Preserve third-party copyright/license notices and record adapted source provenance.
- Keep personal instructions local; commit related verified changes at coherent milestones.

Detailed runtime policy is in [permissions](docs/reference/permissions.md).
Agent-development instructions are in [AGENTS.md](AGENTS.md).

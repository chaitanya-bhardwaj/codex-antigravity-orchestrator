# Architecture Decision Records

Accepted product decisions come from the user and constitution. These records
explain proposed technical choices. A record marked proposed is not ratified by
being committed to Git.

| Record | Status | Reason |
| --- | --- | --- |
| [ADR-001 Shared core and staged MCP](001-shared-core.md) | Product direction accepted; design proposed | Reuse investigation behaviour and expose it first |
| [ADR-002 Planning state and authority](002-planning-state.md) | Proposed | Separate mutable planning from old checkpoint identity |
| [ADR-003 Workspaces and concurrency](003-workspaces.md) | Product direction accepted; runtime details proposed | Parallel work must preserve user changes and evidence |

## Amendments

Record context, decision, alternatives and consequences. Change a decision through
an explicit new/superseding record, updating affected requirements/plans/tests in
the same review. Do not silently rewrite the reason an earlier choice was made.

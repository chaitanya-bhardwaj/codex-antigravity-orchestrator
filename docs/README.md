# Duet Documentation

Duet is evolving from a local investigation coordinator into a project-building
orchestrator. Codex leads; Antigravity builds. Claude lead support is removed from scope.

Current delivery target: an installable package plus a working local MCP server.
No standalone app/frontend. The first release prioritizes serial building, review,
correction, local acceptance and necessary integration/completion checks. Parallel
workers remain backlog; Claude lead and automatic post-chat execution are removed. See the
[release gates](delivery-roadmap.md); these are targets, not shipped capabilities.

## Read This First

| Capability | Status |
| --- | --- |
| Configured investigation CLI, agent handoffs, evidence and saved progress | Implemented prototype; see known validation limits |
| MCP list/prepare/start/status/report/cancel wrapper | Implemented; native Windows/Linux SDK matrix and Windows Codex host verified |
| Project planning and plan approval | Implemented; automated Windows/Linux checks and one Windows live-account planning trial passed |
| Execution permissions, shared budgets and recovery | Implemented with deterministic fixtures; real building unavailable; see validation for current platform proof |
| Task workspaces, candidates, recovery and cleanup | Separate working copies, exact unreviewed commits and evidence-based reconciliation; confirmed clean-copy teardown; no builder or acceptance |
| Project editing, real review/acceptance, integration and expanded MCP | Required for the package/MCP release; unfinished |
| Parallel builders | Backlog beyond the first usable release |
| Claude lead and automatic post-chat execution | Removed from product scope |
| Antigravity installation diagnostic | Version/help inspection available via python -m duet.builds.diagnostics; does not verify or enable live building |
| Installable published package | Python distribution configured; registry publication and full build workflow unfinished |
| Public documentation website | Optional backlog; repository Markdown is sufficient for release |

## Start Here

- [Visual guide: diagrams and editable wireframes](design/visuals/README.md)
- [Current prototype quickstart](guides/prototype-quickstart.md)
- [How Duet works](guides/concepts.md)
- [Current limitations and troubleshooting](guides/troubleshooting.md)
- [MCP setup and usage](guides/mcp-usage.md)
- [Future project-building workflow](guides/building-projects.md)

## Product and Engineering

- [Product requirements](product/prd.md)
- [Accepted decisions and open questions](product-decisions.md)
- [Architecture and lifecycle](design/architecture.md)
- [Permissions and user agreements](reference/permissions.md)
- [Failure and recovery model](design/failure-recovery.md)
- [Agent interfaces](reference/agent-contracts.md)
- [Test strategy](test-strategy.md)
- [Requirements coverage](product/traceability.md)
- [Delivery roadmap](delivery-roadmap.md)
- [Architecture decision index](decisions/README.md)
- [Future runtime RFC outlines](rfcs/README.md)

## Working on Duet

- [Development workflow](contributing/workflow.md)
- [Documentation website plan](documentation-site.md)
- [Documentation baseline validation](documentation-validation.md)
- [Third-party notices](../THIRD_PARTY_NOTICES.md)
- [Source-grounded prototype audit](prototype-audit.md)
- [Proposed verification scenarios](verification-scenarios.md)
- [Original validation record](validation.md)
- [Windows handoff](windows-handoff.md)

## Feature Documents

Implementation order differs from document numbering. MCP bootstrap 002 comes first.

1. [002 MCP bootstrap specification](../specs/002-mcp-bootstrap/spec.md)
2. [001 intake/planning specification](../specs/001-project-planning/spec.md)
3. [003 execution contracts specification](../specs/003-execution-contracts/spec.md), [technical plan](../specs/003-execution-contracts/plan.md) and [offline demo](../specs/003-execution-contracts/quickstart.md); execution uses deterministic fixtures only
4. [004 isolated task workspaces specification](../specs/004-task-workspaces/spec.md), [technical plan](../specs/004-task-workspaces/plan.md) and [workspace guide](../specs/004-task-workspaces/quickstart.md); all workspace controls and offline demo implemented; see validation for platform proof
5. [005 build/review/correction specification](../specs/005-build-review-loop/spec.md), [plan](../specs/005-build-review-loop/plan.md) and [tasks](../specs/005-build-review-loop/tasks.md); storage/shared budgets, offline capability gate, internal preparation and durable effect journal implemented; public build commands, actual editing/review/acceptance and live dispatch remain unavailable

Feature plans are proposed engineering designs. Only the constitution and explicit
product decisions are ratified; writing a design does not make it a shipped feature.

# Product Requirement Traceability

Baseline product IDs come from [PRD](prd.md). A feature being assigned here does not
mean it is implemented. Original milestone numbers below refer to the historical
roadmap. The [current package/MCP release gates](../delivery-roadmap.md) supersede
that delivery order: P09 is backlog; P13/P19 are removed (2026-11-19);
P11 advanced undo is backlog; P20
requires repository docs only. P21/P22 capture distribution and expanded MCP.

| Product ID | Feature/design owner | Proposed verification |
| --- | --- | --- |
| P01 | spec002 FR-001..019 | MCP fixture journey, real stdio, cancel/EOF, busy/idempotency |
| P02 | spec001 FR-001..005, 013, 020 | New/existing CLI and small-web planning fixtures |
| P03 | spec001 FR-008, 009, 019 | Two confirmations, stale approval and digest tests |
| P04 | spec001 FR-003..005 | Graph/ID validation and visible revision changes |
| P05 | spec001 FR-006, 007, 018; permissions reference | Effective policy and denied-side-effect cases |
| P06 | RFC-001; milestones 004/006 | Seeded defect, actual diff/evidence, partial batch acceptance |
| P07 | RFC-001/002 | Three rejected attempts and bounded mode-dependent recovery |
| P08 | RFC-002; milestone 006 | Independent task proceeds; unresolved-dependent task waits |
| P09 | RFC-002; milestone 006 | Competing workers, shared budget and conflict cases |
| P10 | ADR-003, RFC-001/002; milestone 003 | Isolated worktrees, accepted commit identity, preserved user edits |
| P11 | failure model, RFC-002; milestone 005 | Pause boundary, uncertain replay and protected undo |
| P12 | spec001 FR-011, spec002 FR-014; RFC-002 | Shared reservations, failed calls, unavailable usage |
| P13 | Removed 2026-11-19 | No automatic post-chat execution; normal disconnect stops, saved state permits explicit continuation |
| P14 | spec001 FR-004, 009; RFC-002 | Reapproval and stale-result rejection |
| P15 | RFC-003; milestone 008 | Integrated requirement checks and unverified-required gap |
| P16 | RFC-003; milestone 008 | Readable code/instructions/evidence/usage/unfinished handoff |
| P17 | permissions reference, RFC-003 | Merge/push/deploy denied or explicitly scoped cases |
| P18 | test strategy; milestone 009 | Fresh-user sample and native platform runs |
| P19 | Removed 2026-11-19 | No Claude runtime lead or automatic fallback |
| P20 | repository guides; optional documentation-site.md | Link/status/example checks; rendered site is not a release gate |
| P21 | current roadmap gate E; pyproject.toml | Fresh installed CLI/MCP journey outside checkout, artifact/notices and authorized versioned publication |
| P22 | current roadmap gate D; shared planning/build core | Installed MCP plan/approve/build/inspect/decide/stop/continue/report journey, replay and authority checks |

Future RFC owners must become clarified feature specifications before implementation.
Detailed tasks exist through spec005; later runtime/release contracts remain open.
Their details remain honestly open rather than filled with invented
requirements. The verification matrix proposes 43 cross-cutting failure scenarios.

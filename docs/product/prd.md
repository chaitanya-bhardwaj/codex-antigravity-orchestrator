# Product Requirements: Duet

Version 0.1, documentation baseline, 2026-11-11. Derived from the user's accepted
decisions and constitution 1.0.1. This document consolidates product intent. Detailed
implementation designs remain reviewable proposals. It does not assert release readiness.

## Problem and Users

Developers want a frontier coding model's planning and review while delegating most
implementation to Antigravity. They need saved progress, clear authority, evidence
and a reliable way to continue work without repeatedly managing handoffs themselves.

Initial users are individual developers working locally on small Python CLI tools,
small web apps and bounded changes to existing repositories. They provide their own
accounts and trusted projects. Setup must be understandable to new users, with
explicit scope, permissions and execution limits.

## Product Outcome

A user provides a brief and project location, confirms scope and agent-call limits,
reviews the proposed plan and approves it. Duet assigns implementation to Antigravity,
uses Codex for planning and batch review, integrates accepted local changes and
checks the whole result against the approved requirements. It reports unfinished
work honestly and preserves progress. Claude Code is a later alternative lead.

## Delivery Stages

1. Existing prototype remains a bounded investigation CLI.
2. First new delivery is local MCP control of that prototype. One investigation
   runs at once, and disconnect stops it safely. Use simulated agents for acceptance.
3. Add embedded adapted planning, two confirmations and mutable plan revisions.
4. Add write-capable task execution, review, workspaces, independent runtime and
   efficient parallel workers. MCP uses the same saved core state.
5. Add whole-project verification, packaging, measured evaluation and later Claude lead.

These are sequencing boundaries; later capabilities remain accepted product scope.

## Product Requirements

| ID | Requirement | Priority |
| --- | --- | --- |
| P01 | Local MCP starts, inspects, reports and cancels configured investigations | Must, first delivery |
| P02 | Plan small projects and existing-repo features using embedded adapted planning | Must, full product |
| P03 | Confirm scope/call budgets before paid planning and approve the resulting plan before building | Must |
| P04 | Users inspect/edit requirements, dependencies and completion criteria | Must |
| P05 | Basic/all-approved presets and individual permissions explain effective authority | Must |
| P06 | Codex leads initially; Antigravity implements; review actual diffs/tests in related batches | Must |
| P07 | Lead resolves disagreements; three rejected attempts trigger mode-dependent bounded recovery | Must |
| P08 | Continue genuinely independent tasks while a task awaits input or remains blocked | Must |
| P09 | Lead selects useful parallel workers within dependencies, resource and budget constraints | Must, full product |
| P10 | Separate local worktrees/branches and automatic commits for accepted work | Must, full product |
| P11 | Pause/resume/undo preserve accepted progress and protect user changes | Must, full product |
| P12 | Per-agent call allowances, available token/time reporting and explicit unknown usage | Must |
| P13 | Independent execution survives chat close in the full product; reconnect exposes saved state | Must, later stage |
| P14 | Requirement changes update the plan and need reapproval before affected work proceeds | Must |
| P15 | Completion checks the integrated project; required blocked/unverified work remains incomplete | Must |
| P16 | Handoff contains code, setup/run instructions, checks, usage and unfinished work | Must |
| P17 | Accepted changes stay on project branch until merge approval/preapproval; publishing is optional and scoped | Must |
| P18 | Setup checks, a sample project and separately verified Windows/Linux operation | Must |
| P19 | Claude Code can replace Codex later; permission-dependent fallback preserves run context | Later |
| P20 | Maintain repository docs now; build the versioned searchable website in the final stage | Must, final-stage website |

## Nonfunctional Requirements

- Decisions and reports must be supported by recorded evidence. Passing checks alone
  are not proof of all requirements or absence of bugs.
- Replay and cancellation must not duplicate accepted work or grant free paid retries.
- Prompts cannot be presented as an OS security boundary. Capabilities must reflect
  actual harness and execution restrictions.
- Keep local paths/configuration, credentials and private run evidence out of Git.
- Preserve existing entry points and evidence contracts unless a specified change
  explicitly replaces them and documents migration.
- Use event-driven process completion. User status requests must not cause model calls.
- Supported platform claims require native verification, with failures/skips reported.
- Keep required upstream copyright/license notices for embedded or copied material.

## Completion and Success Measures

The first MCP release must complete the deterministic start/status/report/cancel
journey on both target platforms, reject unknown IDs and duplicate starts, and
clean up owned fixture descendants on cancellation/disconnect.

For the full product, require a reproducible small-project build and existing-project
feature addition against pre-agreed acceptance checks. Measure frontier and builder
calls/tokens where available, total elapsed time, review corrections, interventions
and verified outcomes. Compare matched Codex-only and Duet trials. No numeric saving
or speedup claim is committed before baseline measurements.

## Boundaries

Initial local single-user operation is the design target. Remote multi-user hosting,
a dashboard, automatic public issue posting, arbitrary unregistered shell execution
through the bootstrap MCP tools and macOS release claims are outside initial scope.
Large-project autonomy and universal programming-language support are not established.

## Open Detail Register

Project-size limits, runtime permission enforcement, subagent accounting, safe pause
and undo, provider-limit detection, parallel conflict resolution, independent-worker
ownership and publishing adapters need their respective detailed specifications.
The MCP and planning documents settle their narrower contracts first. See the
[roadmap](../delivery-roadmap.md) and [decision record](../product-decisions.md).

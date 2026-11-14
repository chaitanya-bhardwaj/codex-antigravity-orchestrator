# Duet Delivery Roadmap

Drafted 2026-11-11 against constitution 1.0.1 and docs/product-decisions.md.
This proposes implementation order. Milestones are not claims of working features.
Specifications exist for planning (001) and MCP bootstrap (002). Later boundaries can change during
clarification without losing accepted product requirements.

## Revised First Delivery

Build a small MCP vertical slice before the planning engine. Expose the existing
investigation coordinator through a thin adapter, initially using deterministic
fake-agent fixtures for verification. Specify start/status/report/cancel semantics
and disconnect behaviour before implementation. This first slice demonstrates MCP
access to existing capabilities; project building and durable independent worker
operation remain later milestones. No desktop UI is required.

Bootstrap 002 is now implemented and verified with native Windows SDK and Codex
host checks and native Windows/Linux CI. Planning 001 now has a local CLI/state
prototype, simulated demo and Codex adapter with zero-tools preflight. One Windows
live-account planning trial and native automated matrix passed. Document numbers reflect creation order;
bootstrap implements delivery milestone 000 below.

Current focus: prove the project-building prototype first, then complete expanded
MCP access. Any standalone application comes later. The next end-to-end building
proof must connect an approved task, an isolated builder change and lead review;
the planning-state checkpoint alone does not demonstrate that loop.

Spec003 execution contracts now implement the shared authority/accounting foundation
with deterministic dispatch/review/recovery fixtures. Real task workspaces and the
Antigravity build/Codex review adapters remain the next building milestones. Workspace
preview/create/show now have a bounded CLI checkpoint; candidate capture, complete
workspace recovery/cleanup and the real build loop remain unfinished. This
checkpoint is not a real end-to-end project build.

## Dependency Order

| Milestone | Deliverable | Depends on | Reviewable demonstration |
| --- | --- | --- | --- |
| 000 MCP bootstrap | Thin MCP access to the existing investigation workflow | Existing coordinator and bounded control specification | Launch a fixture investigation, inspect status/report and verify cancellation/disconnection semantics |
| 001 Project planning | Brief, setup settings, revisions and approved plan | Current prototype assessment | Resume a draft and reject a stale approval using simulated agents |
| 002 Execution contracts | Project/task/attempt states, approval dispatch, shared budgets | 001 | Reject an unauthorized/stale action and prevent concurrent allowance overspend |
| 003 Writable task workspaces | Local Git worktrees, base revisions, accepted commits | 002 | Build an isolated fixture change and preserve user working files |
| 004 Build and batch review | Antigravity implementation, Codex evidence review, correction loop | 002, 003 | Reject a seeded defect, fix it and accept the exact reviewed change |
| 005 Independent runtime and controls | Survive chat disconnect, inspect/cancel/pause/resume via local control | 002; integrate 004 | Disconnect/reconnect and recover a stopped fixture run without duplicate accepted work |
| 006 Parallel scheduler and integration | Lead-chosen workers, dependencies, conflicts and shared accounting | 004, 005 | Two independent tasks overlap; dependent task waits; combined result is checked |
| 007 Expanded MCP access | Extend bootstrap to planning, independent runtime and saved projects | 000, 001, 005; integrate 006 | Start/inspect/answer/reconnect from supported Codex client |
| 008 Completion and handoff | Requirement verification, local reports, merge permissions | 004, 006; integrate 007 | Required blocked work stays incomplete; approved completion has evidence and instructions |
| 009 Distribution and evaluation | Setup diagnostics, sample, install guide, platform evidence, measurements | 001-008 | Fresh-user sample run and reproducible comparisons on supported platforms |
| Later Claude lead | Alternative adapter, context transfer and mode-dependent fallback | Stable role/approval contracts | Explicit basic-mode approval and authorized all-approved switch preserve run state |
| Final documentation website | Render/version/search repository guides and publish the reviewed site | Core release behaviour and validated guides | Verified examples, navigation, accessibility, search and authorized publication |

Update diagrams at major system milestones and revisit wireframes before implementing
their user interactions. Final-stage reminder: ask the user to review and polish the
visual guide against implemented behavior before documentation release.

This is a dependency graph rather than a demand to finish every numbered milestone
before exploring later independent design questions. For example, MCP and scheduling
specifications can be developed after the common control contract is agreed.

## Delivery Gates

### Planning gate

001's three product questions are resolved and its proposed technical design is
written. MCP bootstrap 002 has implemented controls and a 24-task progress record.
See [validation](validation.md) for completed checks and outstanding platform proof.
Keep architecture choices
traceable to approved behaviour. Do not invent a requirement to justify a preferred
library. Later feature specifications must name true predecessors and retained
prototype behaviour.

### First build gate

Demonstrate one task with a simulated builder, a real isolated file change, a test
result and a simulated review. Verify accepted commit identity before any integration.
Then perform a separately authorized real adapter check. This staged proof helps
separate execution defects from model behaviour.

### Parallel gate

Before concurrent live agents, use deterministic fixtures to demonstrate shared
call reservations, dependency scheduling, workspace isolation, conflicts, partial
batch acceptance, cancellation and uncertain-attempt recovery. Increasing workers
must not bypass these contracts. The lead chooses useful concurrency within limits.

### Independent-runtime gate

Distinguish chat disconnect, intentional pause, cancellation, process crash and
provider failure. Reconnect must reveal durable state. Automatic recovery must not
assume a missing reply means the external action never occurred. An agent's own
background processes need lifecycle accounting too.

### Completion gate

Run checks against the integrated accepted revision, map results to requirements,
include missing/manual verification and report incomplete required work. A completed
queue or zero remaining runnable tasks does not itself mean a completed project.

### Release gate

Use an ordinary new-user environment to follow setup without private paths or
maintainer knowledge. Report supported Windows/Linux versions and actual test
coverage. Preserve required third-party notices. Offer local completion without
requiring GitHub. Push/deploy examples require the selected permissions and plan.

## Accepted Scope Coverage

| Agreed behaviour | Milestones owning it |
| --- | --- |
| New small projects and existing-repo features | 001, 003, 004, 008, 009 |
| Embedded adapted planning workflow | 001 |
| Inspectable/editable plans and initial approval | 001, 002 |
| Two permission presets and individual controls | 001, 002, 003, 007 |
| Clear setup agreement checklist | 001, 009 |
| Per-agent call budgets and reported usage | 001, 002, 004, 006, 009 |
| Actual diff/test review and related-task batches | 004, 006, 008 |
| Bounded retries and lead authority | 002, 004, 006 |
| Continue independent work while awaiting input | 005, 006 |
| Pause/resume/undo and preserved progress | 003, 005, 006 |
| Automatic accepted local commits | 003, 004, 006 |
| Worktrees/task branches within local repo | 003, 006 |
| Lead-selected efficient parallelism | 006, 009 |
| Chat disconnect and reconnect | 005, 007 |
| MCP control of shared core | 007 |
| Requirement changes and reapproval | 001, 002, 005, 006 |
| Whole-project verification and incomplete status | 008 |
| Code/instructions/results/usage/unfinished handoff | 008 |
| Optional merge/push/deploy under approved scope | 002, 003, 008 |
| Setup checks, sample and cross-platform verification | 001, 009 |
| Later Claude lead and conditional fallback | Later Claude lead |

## Architecture Questions to Resolve Before Relevant Planning

These are design questions, not another questionnaire for the user to answer all at
once. Research existing code and current official interfaces before proposing answers.

- Who exclusively owns durable state and handles concurrent commands?
- What distinguishes project, run, plan revision, task, attempt, review and approval?
- How does an approved plan become an executable task graph without trusting free text?
- Which embedded planning files are copied, pinned, adapted and attributed?
- What precisely counts as a chargeable call reservation for subagents launched by an
  agent harness, and can that harness expose/enforce the required aggregate budget?
- Does Duet launch every builder independently or permit builders to spawn descendants?
  Unobserved descendant model calls would undermine budgets and effective permissions.
- How are task file overlaps declared or detected before and during execution?
- Which changes are integrated together, and what makes an accepted review stale?
- What happens if a worktree has new files but an agent's result was never committed?
- Can safe pause let an action finish, or must a user be offered immediate cancellation?
- How are external effects of tests, installs and deployments contained or reconciled?
- What service owns the worker when the launching chat process is terminated?
- How do two clients issuing pause/edit/approve concurrently reconcile revisions?
- How are token details extracted without treating absent data as zero usage?
- How is actual authentication/provider-limit failure distinguished from malformed output?
- What user data is sent to model providers, and where are private logs stored?
- How are legacy investigation configurations and saved runs supported or explicitly
  rejected without silently changing their evidence semantics?

## Evaluation Plan to Specify Later

Compare matched briefs and acceptance checks using Codex alone and Duet. Record
frontier calls/tokens, builder usage, elapsed time, verification results and interventions.
Use repeated trials with pinned inputs and environment details before generalizing.
Report failure cases, missing usage and cost-accounting limitations. A successful single
example is a case study, not a general saving claim.

Compare serial and parallel Duet on the same independent task graph. Include a
shared-interface case where concurrency offers little benefit. Report integration
repair and review time as well as builder time. This tests the user's efficiency goal
and the lead's worker decisions without assuming more workers always helps.

## Next Commands and Their Purpose

1. Finish native execution-contract verification and preserve the spec003 evidence in [validation](validation.md).
2. Continue spec004, corresponding to milestone 003: workspace creation, candidates, reconciliation and clean removal are implemented; finish the installed demo and final coverage.
3. Follow the checked task list and existing reviewed design; retain failure evidence and verify each implemented boundary.
4. Prove a deterministic isolated file change and accepted revision boundary before connecting real builder/reviewer adapters.
5. Ask separately before any live agent experiment, with concrete scope, selected model/effort and call allowance.

These commands belong in the coding chat. Terminal commands are used for setup,
verification and execution. The assistant can invoke the skills when asked to carry
out the corresponding step. This roadmap alone does not authorize live spending.

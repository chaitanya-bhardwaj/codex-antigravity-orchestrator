# Duet Constitution

Status: Approved by the user on 2026-11-11.

## Core Principles

### I. Clear Agent Roles and One Orchestration Core

Duet MUST initially use Codex as lead and Antigravity as builder. Claude Code is
planned as a later alternative lead. The lead plans, assigns work, reviews evidence
and decides review disagreements. Builders implement assigned work and corrections.

A shared orchestration core MUST own tasks, state and handoffs for both MCP control
and independent execution. Planning MUST be embedded in Duet using adapted Spec Kit
material with required upstream notices. Users MUST be able to use Duet planning
without separately installing Spec Kit or invoking its branded commands.

### II. Approved Plans and Inspectable Requirements

Users MUST be able to inspect and edit requirements, task dependencies and completion
criteria. Both permission modes MUST require project-plan approval before building.
Changed requirements MUST finish or safely stop the current action, update the plan,
and receive user approval before affected work continues. Independent work may continue
only where it remains valid under the approved plan.

Accepted requirements, proposed additions and deferred decisions MUST be distinguishable.
Specifications MUST state observable behaviour and verification criteria. Plans MUST
account for the existing code and recorded compatibility constraints.

### III. Explicit Permissions and Bounded Decisions

Setup MUST explain permissions through a checklist and final confirmation summary.
Offer basic-approvals and all-approved presets, with individual permission controls.
Basic mode permits scoped file reads, project edits and tests. Dependency installation,
file deletion, pushes and deployment require further approval. Automatic local commits
MUST be explained in setup. All-approved mode permits actions within the confirmed
scope, permissions and budgets. Harness restrictions MUST be reported and respected.

After three rejected attempts on a task, configurable per run, basic mode MUST ask
for user input. In all-approved mode, the lead may revise the approach within approved
scope and limits. If it cannot resolve the task within those limits, Duet MUST mark
it blocked and continue independent work. Blocking required work keeps the project
incomplete. Approval for one run does not authorize changing unrelated projects.

### IV. Efficient Parallel Work With Controlled Integration

The lead MUST choose and adjust the parallel worker maximum according to useful
independent work, dependencies, conflicts, resources, provider limits and run budgets.
Workers MUST use separate local Git worktrees and branches. Local operation MUST work
without a GitHub connection. Worker attempts MUST count toward the run's agent budgets.

Reviews MUST support batches of related tasks. The lead MUST inspect actual changes
and test evidence, with further source inspection available when needed. Rejections
MUST give specific corrections. Accepted work MUST create local commits automatically.
The integrated project MUST be checked before completion is claimed.

### V. Durable Progress and Recoverable Execution

Duet MUST save progress to support pause, resume and return to an accepted version.
Recovery MUST distinguish completed work from uncertain attempts before retrying.
Specifications MUST define safe pause boundaries and protection of user changes.

Approved work MUST continue after the initiating chat closes, within the confirmed
limits. Users MUST be able to reconnect. While awaiting input, only independent tasks
may proceed. A configured supported alternative lead may be used automatically in
all-approved mode; basic mode MUST ask first. Record lead changes and preserve state.
Until an alternative lead is implemented and configured, fallback is unavailable.

### VI. Measured Usage and Honest Limits

Initial budgets MUST support user-selected maximum call counts per agent. Track
available token usage and elapsed time per agent and task, including repeated attempts.
Missing measurements MUST be explicit. Duet MUST distinguish its own budgets from
provider account allowances and rate limits. When a limit blocks work, save progress
and identify the affected agent and reason. Review-dependent work MUST wait until
the lead is available or an authorized supported fallback takes over.

Reduced frontier-model usage is an evaluation goal. Savings claims MUST name their
comparison and measurements. Context reduction MUST retain access to relevant source
and evidence for review. Efficient concurrency MUST remain within run limits.

### VII. Verified Completion and Clear Handoff

Completion MUST include a whole-project check against the approved requirements,
including integrated behaviour. Reports MUST distinguish verified, failed, blocked and
unverified requirements. Required blocked or unverified work MUST be reported as
incomplete. Continue independent tasks where possible and preserve continuation state.

The final handoff MUST contain code, setup/run instructions, test results, available
usage totals and unfinished work. Accepted changes MUST stay on Duet's project branch
until merging into the user's starting branch is approved or explicitly preapproved
in setup. Pushing and deployment are optional and MUST be covered by both the approved
plan and selected permissions. The normal deliverable is local code.

### VIII. Reproducible Setup and Honest Platform Support

Users MUST be able to use their own repositories and agent accounts. Provide setup
checks for required agents, Git and permissions, plus a sample project. Progress MUST
be available through the coding chat and saved readable reports.

Initial platform targets are native Windows and Linux, verified separately. Document
known limitations. Keep credentials and private run data out of distributed source.
Execution policies MUST state actual isolation properties and fail explicitly when a
required policy is unavailable. Preserve explicitly selected models and effort.

## Product Boundaries

Initial scope covers small complete projects and bounded changes in existing repos.
Exact project types, size boundaries and runtime contracts remain to be specified.
Claude Code support follows the initial Codex lead implementation. Final whole-project
verification and parallel builders are accepted scope.

Use the existing investigation implementation as the baseline for incremental changes.
The separate lfortran-issue-finder repository preserves its original code. The detailed
accepted feature inventory and open decisions are in docs/product-decisions.md.

## Development Workflow and Quality Gates

Use Spec Kit to specify, clarify, plan, create tasks, analyze, implement and verify
bounded changes. Review requirements and plans before implementation. Record product
decisions explicitly and keep maintainer-specific instructions in ignored local files.

Reuse existing components when their behaviour fits. Changes to execution, recovery
or agent contracts MUST include meaningful verification of the affected behaviour.
Distinguish pre-existing failures, new failures and skipped checks. A green suite
alone does not establish requirement coverage. Retain execution evidence separately
from agent conclusions. Use process events for local handoffs, with deadlines for
safety rather than repeated model calls to ask whether work has finished.

## Governance

The user ratified this constitution on 2026-11-11. Specifications
and plans MUST be checked against it. Amendments MUST explain the changed rule,
rationale and affected specifications or code. Resolve conflicting requirements
explicitly with the user. Use major versions for incompatible principle changes,
minor versions for additions and patches for wording clarifications.

The prototype execution contract remains applicable until explicitly amended for a
specified feature. Planned Duet permissions describe the future product. They do not
themselves authorize live model spending, publication or unrelated changes during
Duet development. Continue work in the existing orchestrator repository.

**Version**: 1.0.1 | **Ratified**: 2026-11-11 | **Last Amended**: 2026-11-11

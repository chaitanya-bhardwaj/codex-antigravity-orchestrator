# Duet product decisions

Recorded 2026-11-11; release scope revised 2026-11-15.
This is the planning input for Spec Kit, not a finalized specification or a claim
that the planned features have been implemented.

## Next engineering checkpoint (2026-11-22)

Prove one bounded coding task before attempting whole-project orchestration:
approved scope -> Antigravity implementation -> checks -> Codex review/correction
-> exact accepted local result, then expose that journey through MCP and the package.
This is an intermediate implementation checkpoint, not removal of release integration
requirements or evidence of automatic entire-project completion. No app, parallel
workers, alternative lead or post-chat execution is added. The builder capability
gate precedes dependent implementation; live checks need separately scoped approval.

## Removed features (2026-11-19)

Claude Code as an alternative lead and automatic continuation after the initiating
chat closes are removed from product scope, not deferred backlog. Codex remains
the lead; Antigravity remains the builder. No automatic lead fallback or detached
run service is required. Safe stopping and explicit continuation from saved state
remain required. Older diagrams/RFCs mentioning these features are historical.

## Current delivery target (2026-11-15)

Deliver Duet as an installable package and local MCP server. No standalone app,
dashboard or frontend is planned for this delivery. A dedicated documentation
website is optional backlog; repository installation, usage and troubleshooting
guides are required. This decision supersedes earlier app-later and mandatory
final-stage website wording.

The first usable release must demonstrate actual scoped building, Codex review,
correction, accepted local results and MCP control using the same core. A published
package containing only fixtures or the existing investigation wrapper does not
meet that goal. Retain approvals, budgets, safe recovery and truthful limitations.
Use the existing Python package configuration; no JavaScript rewrite or npm
requirement. Validate installation outside the checkout before registry publication.

Prioritize a serial end-to-end workflow and the necessary accepted-base integration
and whole-project checks. Earlier parallel-worker and advanced-undo requirements
remain recorded as backlog, not first-release gates. Claude lead and detached
continuation were subsequently removed on 2026-11-19.
They are not implemented or silently removed. Continue independent eligible work
serially when another task waits, without bypassing unresolved repository effects.
The [roadmap](delivery-roadmap.md) defines the release gates and explicit limits.

Before expanding the remaining build engine, investigate the actual Antigravity
launch/control interface without account calls. If required controls cannot be
proven, record the blocker and review alternatives before dependent work. Do not
silently change builders, billing or isolation claims. Live verification still
requires separate model/effort/scope/budget approval.

## Product goal

Build a general-purpose local orchestrator that can build entire projects and
investigate existing projects. It should be installable and usable by other people
on their own repositories with their own agent accounts.

The lead is Codex. It plans, assigns tasks, reviews actual
code and evidence, and determines whether agreed requirements are satisfied.
Antigravity is the builder. It implements tasks, runs checks and addresses feedback.
Duet manages state, execution and handoffs.

Reduce frontier-model token use while retaining its planning and review judgment.
This is a goal to measure, not an established performance claim.

## Accepted direction

- One orchestration core owns the durable build and review workflow.
- After the investigation MCP bootstrap, prioritize a working project-building
  prototype, then complete expanded MCP access and installable distribution. No app.
- An MCP server exposes that core to the coding client; Codex is the runtime lead.
- Delivery starts with a thin MCP wrapper over the existing investigation workflow,
  before implementing the project-building planning engine. Document 002 covers this
  bootstrap and precedes implementation of document 001. The bootstrap disconnect
  lifetime is tied to its MCP connection: stop owned work safely on disconnect.
  Allow one investigation at a time initially. Parallel building remains backlog;
  automatic work after chat closure is removed.
- Initial scope includes small complete projects and bounded features in existing
  repositories. Target Windows and Linux, verifying each platform independently.
- Initial validated project examples are Python command-line tools and small web apps.
- Confirm scope and per-agent call allowances before paid planning calls, then obtain
  separate approval of the resulting build plan and execution settings.
- For a project without Git, offer local initialization after explaining and obtaining
  explicit setup confirmation. No GitHub repository is needed for local operation.
- Stop owned execution on normal disconnect; preserve state for explicit continuation.
  Do not implement automatic continuation after chat closure or claim abrupt kills
  guarantee cleanup. Independent tasks can proceed while a connected run awaits input.
- Completion requires a final whole-project check against approved requirements.
  If required work remains blocked, report the project as incomplete, explain the
  blockers and preserve continuation state. Continue independent work meanwhile.
- Final handoff includes code, setup/run instructions, test results, available
  usage totals and an explicit list of unfinished work.
- Accepted changes stay on Duet's project branch. Merging into the user's starting
  branch requires approval unless explicitly preapproved in the setup checklist.
- The normal deliverable is local code. Pushing or deploying is optional and
  requires inclusion in both the selected permissions and approved project plan.
- Users can inspect and edit the plan, task order and completion criteria.
- Users must approve the project plan before building starts in both permission
  modes. The selected permission policy governs execution after approval.
- Lead reviews use actual changes and test results, with further file inspection
  when needed. Rejections contain specific instructions for the builder.
- Review batches of related tasks to reduce handoff time. The lead decides review
  disagreements. After three rejected attempts on a task (configurable), basic mode
  requests user input. All-approved mode delegates disagreement decisions to the
  lead while preserving retry and budget bounds. In all-approved mode, the lead
  may revise the approach within approved scope. If it cannot proceed within the
  limits, mark the task blocked and continue independent work.
- While waiting for input, continue tasks that are independent of the blocked
  work. Track dependencies so affected tasks stay blocked.
- Support pause, resume and returning to a previously accepted version.
- Track tokens and elapsed time per agent and task, including repeated attempts.
- Initial run budgets use user-selected maximum call counts per agent. Track
  tokens when reported by the agent. Distinguish these budgets from provider
  account allowances and rate limits. When a budget or provider limit blocks work,
  save progress and identify the affected agent and reason. Work requiring an
  unavailable lead's review waits. Exact provider-limit detection and recovery
  behaviour remain to be specified.
- Provide setup checks for agents, Git and required permissions.
- Provide a sample project so a new user can try the workflow.
- Complete and push the documentation baseline before implementation begins.
- Plan a dedicated documentation website covering concepts, setup, usage, reference,
  troubleshooting and contribution. Keep its Markdown content in this repository
  and distinguish current capabilities from unreleased planned behaviour.
- The docs website is optional backlog; no site is required for package/MCP release.
  Repository Markdown is the required documentation surface.
- Defer diagram/wireframe updates and presentation polish to final documentation
  review. Keep existing sources as historical concepts; they do not require an app.
  Review only useful visuals against shipped behavior before release.
- Setup uses a step-by-step checklist, clear explanations and a final summary of
  permissions, budgets and selected settings before execution.
- No alternative runtime lead or automatic lead switching is planned. If Codex is
  unavailable, preserve progress and report the blocker.
- Use separate Git worktrees and task branches within the same local repository.
  Automatically create local commits after accepted work. Explain automatic
  commits in setup. Commits provide accepted recovery points.
  Local Git work requires no GitHub connection.
- Changed requirements finish or safely stop the current action, update the plan
  and return changes for user approval before affected work continues.
- Initial progress is available through the coding chat and saved readable reports.
- Support multiple builder subagents where parallel work improves completion time
  efficiently. Respect dependencies, conflicting changes, resources, provider limits
  and user budgets. Exact scheduling, limits and integration remain open designs.
- Explain edits, tests, installations, deletions, local commits, pushes, deployments
  and lead switching before permission confirmation. Support individual permission
  controls alongside the two presets. The lead judges the required and efficient
  maximum number of parallel workers dynamically, rather than requiring users to
  choose a worker maximum during setup. Decisions remain constrained by task
  dependencies, conflicts, available resources, provider limits and run budgets.
- Ask users which permission mode they want before execution. Provide an
  all-approved mode and a basic-approvals mode. All-approved preauthorizes actions
  within the selected scope and budgets. Basic-approvals preauthorizes basic work
  and requests approval for additional actions. The accepted initial basic actions
  are reading files, editing project files and running tests within the selected
  scope. Dependency installation, file deletion, pushing code and deployment are
  separate categories requiring approval in basic-approvals mode. These categories
  can be revised later. Final mode names remain to be specified.
  Apply the choice across Duet and supported agent
  adapters, reporting any harness restrictions that prevent the requested mode.
- Use Spec Kit to develop Duet. Write and review requirements and plans before implementation.
- Embed and adapt relevant Spec Kit planning instructions, templates and helpers
  inside Duet. Users install Duet and use its planning workflow without separately
  installing Spec Kit or invoking Spec Kit-branded commands. Adapt the embedded
  workflow to Duet's agent roles, dependencies, review loop and recovery model.
  Preserve required upstream copyright and MIT license notices in distributed
  copied or derived material. Routine product flows use Duet terminology.

## Previously deferred decisions now accepted

- Final whole-project verification was initially deferred. The user has now
  approved it as part of completion and final handoff.

## Open design decisions

- Exact supported project types, size boundaries and completion checks.
- MCP tools, run/worker lifetime and how independent runs are controlled.
- Lead invocation, context selection and persistent review context.
- Safe pause boundaries and recovery of partially edited work.
- Undo boundaries and protection of user changes.
- Retry thresholds, escalation criteria and detailed enforcement of the accepted
  initial permission categories, including commands that combine multiple actions.
- Usage reporting when a provider does not expose complete token or cost data.
- Dependency and shared-file conflicts while a task awaits user input.
- Parallel builder scheduling, concurrency settings, conflict resolution and
  integration verification, including batch reviews of parallel changes.
- Packaging, platform verification and distribution details.
- Which upstream planning components to embed, the pinned source revision,
  modification boundaries and how future upstream changes are reviewed.

## Existing code and separate project

The starting implementation is chaitanya-bhardwaj/codex-antigravity-orchestrator
at commit 1c75a9d3a0fdb55af54de9e17ed5235f60d76a37.

Duet evolves from that implementation. An independent sibling checkout named
lfortran-issue-finder preserves the original tracked code at that commit. Its
directory name changes its local project label. The original README and code are
retained verbatim. Duet continues in the existing GitHub repo. The sibling checkout
now points to the separate private repository
https://github.com/chaitanya-bhardwaj/lfortran-issue-finder, created with the original
code and history at the pinned commit.

The user has approved embedding an adapted Spec Kit-based planning workflow in
Duet. This replaces the earlier open proposal for an external planning integration.
Component selection and implementation remain to be designed.

### Import verification

The sibling checkout has a clean tracked working tree at the pinned commit.
The native Windows offline suite on Python 3.14 ran 33 tests: 31 passed, one failed
and one POSIX-specific test was skipped. The failure is
test_duet.ProcessTests.test_exit_event_and_pipes: expected `done\n`, received
`done\r\n`. Preserve this as a known baseline discrepancy for investigation.
The first sandboxed test invocation stalled and was stopped. The native run above
is the reported baseline. No live model calls were needed for import verification.

## Contribution Practices

Keep accepted features, proposals and deferred decisions distinct. Store maintainer
personal instructions in ignored local files rather than product documents. Commit
coherent verified milestones, grouping related changes without mixing unrelated work.

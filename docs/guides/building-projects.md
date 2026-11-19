# Building Projects With Duet

Status: full project building is planned. A local planning-state prototype now
supports saved drafts, permissions, plan edits, exact approvals and handoff exports.
Try the [explicitly simulated planning demo](../../specs/001-project-planning/quickstart.md).
Codex planning now uses a zero-tools capability preflight before spending a confirmed
agent call. One Windows real-account planning trial passed. No builder execution or MCP planning
tools are included in this checkpoint.

The sequence below describes the target package/MCP experience, not current
runtime capability. No standalone app/frontend is planned. Installation/setup and
MCP controls must work without a source checkout; those release steps are unfinished.

1. Give Duet a brief and project folder. Initial examples are Python CLI tools and
   small web apps, including bounded changes to existing projects.
2. Review scope, agent models/efforts and call allowances before planning calls.
3. Answer consequential questions; inspect requirements, tasks and completion checks.
4. Choose effective permissions and approve the current plan in either mode.
5. Duet assigns tasks serially to Antigravity in separate task worktrees. Codex
   reviews actual changes/checks. Parallel workers remain backlog.
6. Accepted work gets local commits. Rejected work receives concrete correction tasks.
7. If a task needs your input or is blocked, independent tasks can continue.
8. Changed requirements update the plan and require approval before affected work.
9. Whole-project verification checks the integrated result. Required blocked or
   unverified requirements keep the project incomplete.
10. Receive code, setup/run instructions, test results, usage and unfinished work.
    Merge/push/deploy follows your approved permissions and plan.

## Recovery and Limits

Safe stopping and explicit continuation must preserve progress and protect user
changes. The bootstrap MCP version stops on disconnect. Detached background runs
are removed; advanced undo remains backlog. The build MCP contract must state its actual
disconnect/cleanup behavior before shipping. Saved state alone is not background execution.

The lead owns review decisions. Basic mode asks after bounded repeated failures.
All-approved mode permits a revised approach within scope/limits, then blocks unresolved
work. Provider limits and configured budgets can still stop new calls.

See [permissions](../reference/permissions.md), [failure model](../design/failure-recovery.md)
and [roadmap](../delivery-roadmap.md) for the detailed accepted direction.

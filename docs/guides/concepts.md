# Concepts

## What Duet Is Becoming

Duet is a local coordinator. You describe a project. Codex makes and reviews a plan,
Antigravity builds, and Duet keeps track of the work. Claude Code will be an alternative
lead later. A local MCP server connects the coding chat to Duet's controls.
The deliverable is an installable package and MCP server, not a separate app.
Its first working release is serial; parallel workers and background supervision
are backlog. These are target capabilities, not current build support.

## Brief, Plan, Task and Attempt

A brief explains what you want. A plan records requirements and the work needed.
A task is a piece of that work with dependencies and a completion check. An attempt
is one try at doing or reviewing it. Several attempts may be needed for one task.
An accepted task is tied to reviewed code and evidence.

## Plans and Permissions

First you confirm scope and call limits so planning can use your agents. Then you
review the plan and approve building. Basic/all-approved modes describe how later
actions are authorized. Their checklist explains edits, tests, installation, deletion,
commits, merges, publishing and agent switching. You can adjust individual permissions.

## Branches and Worktrees

A branch records a line of local development. A worktree gives a branch its own folder.
Several builders can work without sharing the same editable files. GitHub is optional
for this local workflow. Combining branches still requires checking the integrated code.

## Calls, Tokens and Limits

A call is an invocation of an agent. Tokens measure model input/output where reported.
A per-agent call allowance bounds run attempts, including failures and retries.
Provider usage limits are separate. Missing token data is shown as unavailable.
More parallel workers still share the run's budgets.

## Current Versus Future

The existing investigation MCP controls one run and stops on normal disconnect.
The planned package release adds project building and its MCP controls. Independent
background execution and parallel builders remain backlog. Follow page status labels
before treating a command as available.

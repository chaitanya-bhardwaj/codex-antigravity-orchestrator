# Development Workflow

## Starting a Session

Read AGENTS.md, the constitution, product-decisions.md and the active feature spec.
Check Git status before changes. Continue in the existing orchestrator repository;
the separate lfortran-issue-finder repository preserves the old code.

Keep shared documentation focused on product behaviour and contribution standards.
Maintainer preferences belong in ignored local guidance. Planned permissions describe Duet's future runtime, not blanket
permission for development agents to spend, publish or alter unrelated projects.

## Spec Kit

Use these in the coding chat: `$speckit-specify`, `$speckit-clarify`, `$speckit-plan`,
`$speckit-tasks`, `$speckit-analyze`, `$speckit-implement`, `$speckit-converge`.
In Claude Code, use the corresponding slash form. Project skills are checked in;
local tools/caches and the current-feature pointer are ignored.

Terminal setup for a new contributor can use the official Specify CLI installation
instructions. Do not execute remote installation scripts without reviewing what
will run. The existing project scaffolding was generated using Spec Kit 1.4.0.
The global CLI is a developer tool; Duet's planned embedded workflow will not require
end users to install Specify separately.

## Authority and Changes

Product decisions and ratified constitution define intent. A feature spec defines its
bounded behaviour; technical plans and tasks implement it. If they conflict, surface
the conflict and fix affected artifacts together. Do not silently promote a proposal
into accepted scope. Record semantic architectural decisions in ADRs.

Before implementation, review the relevant plan and task/requirement analysis. Use
small reviewable changes. Run meaningful targeted checks and the applicable existing
suite. Report pre-existing failures distinctly. Never count an unexecuted checklist
or a configured CI matrix as runtime evidence.

## Commits and Publication

The approved documentation baseline is consolidated on main before implementation.
Use separate branches when a change needs isolation or review; routine approved
work can use main. Do not publish a documentation website without its release scope.
Future commits/pushes follow session
instructions and repository rules. Commit at coherent verified milestones, keeping
related changes together and unrelated work separate. Keep private configurations, prompts, logs, run
state and local executable caches out of Git even if the repository is private.

## Documentation Changes

Update docs/README.md navigation, requirement traceability, feature statuses and
applicable guides together. Check relative links, duplicate IDs, placeholder text,
command status labels and required third-party notices. Future generated-site checks
will add rendering/accessibility and versioned publishing validation.

# Development Workflow

## Starting a Session

Read AGENTS.md, product-decisions.md and the active feature spec. Consult the local
Spec Kit constitution when available.
Check Git status before changes. Continue in the existing orchestrator repository;
the separate lfortran-issue-finder repository preserves the old code.

Keep shared documentation focused on product behaviour and contribution standards.
Maintainer preferences belong in ignored local guidance. Planned permissions describe Duet's future runtime, not blanket
permission for development agents to spend, publish or alter unrelated projects.

## Spec Kit

Use these in the coding chat: `$speckit-specify`, `$speckit-clarify`, `$speckit-plan`,
`$speckit-tasks`, `$speckit-analyze`, `$speckit-implement`, `$speckit-converge`.
Development skills in `.agents/skills` and all of `.specify`, including templates,
scripts, installation metadata and the local constitution, stay local and ignored.
Project specifications, plans and decisions remain versioned as product artifacts.
Optional `.claude/` and `.codex/` settings also stay local. These developer tools are
separate from Duet's runtime and embedded planner; a Claude runtime lead is out of scope.

The existing local scaffolding was generated using Spec Kit 1.4.0. A fresh clone
contains the product documents, not an installed development integration. Recreating
local tooling requires a separate setup; review generated changes before committing.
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
related changes together and unrelated work separate. Batch trivial edits with the next
substantial implementation commit unless separately requested. Keep private configurations, prompts, logs, run
state and local executable caches out of Git even if the repository is private.

## Documentation Changes

Update docs/README.md navigation, requirement traceability, feature statuses and
applicable guides together. Check relative links, duplicate IDs, placeholder text,
command status labels and required third-party notices. Future generated-site checks
will add rendering/accessibility and versioned publishing validation.

Current release work targets an installable package and MCP server, not an app or
frontend. Follow the [release gates](../delivery-roadmap.md); resolve agent capability
blockers before building further dependent infrastructure. Preserve backlog explicitly.

Defer diagrams, wireframes and presentation polish until final documentation review.
Review useful visuals against shipped behavior then; a website is not a release gate.
When editing Excalidraw later, keep sources and SVG exports together and distinguish
implemented behavior from planned concepts.

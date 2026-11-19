# Duet Contributor Instructions

Read RULES.md and docs/README.md before work. Read the local
.specify/memory/constitution.md when available; Spec Kit development files stay local.
The accepted feature inventory and unresolved design choices are in docs/product-decisions.md.
MCP bootstrap spec002 precedes planning spec001 in implementation order.

If .duet-local/preferences.md exists, read it as private local guidance. Never stage,
quote into shared documents or publish its contents. Keep shared instructions focused
on repository behaviour and contribution standards.

Delivery target is an installable package and local MCP server, with no standalone
app or frontend. Use docs/delivery-roadmap.md release gates. Prove the builder
interface before expanding dependent infrastructure. Do not treat fixtures or
package installation as proof that real project building works.

Defer diagrams, wireframes and presentation polish to the final documentation stage.
Existing visuals may lag implementation. Review useful visuals against shipped
behavior at release; a docs website is optional and must not delay package/MCP work.

## Development Workflow

Use the installed Spec Kit workflow for bounded features. Preserve existing investigation
behaviour unless a reviewed feature explicitly changes it. Codex is the runtime
lead and Antigravity is the builder. Claude lead support and automatic continuation
after chat closes are removed from product scope.

Make commits at coherent verified milestones, grouping related code, tests and docs.
Batch trivial changes with the next substantial implementation commit unless a
separate commit is explicitly requested.
Keep unrelated changes separate. Avoid commits for every small edit and large mixed-purpose
commits. Publication, live spending and external side effects require session authority.

## Prototype Execution Contract

Never invoke or copy criu-agy. Keep profiles in the shared core rather than permanent
divergent implementations. Advance the configured investigation catalog after pass,
duplicate or blocked outcomes and retain its consolidated report. Do not modify
compiler inputs or publish investigation drafts without applicable authorization.
Preserve selected models and effort. Use process events for handoffs and deadlines for
safety. Preserve existing investigation evidence, checkpoints and paid-call protections.
Do not confuse read-only/plan prompts with OS sandbox enforcement. Fail explicitly when
required isolation is unavailable and state trusted-host limitations accurately.

Run the relevant checks and existing suite after application changes. Record failures,
skips and unverified capabilities distinctly. Native Windows/Linux claims require native
verification. No overnight or live-agent runs without their authorized scope and budgets.

Keep credentials, private paths/configs, agent logs, run state and personal instructions
out of version control. Preserve required third-party notices. Never claim complete bug
coverage or project correctness from a passing test suite alone.

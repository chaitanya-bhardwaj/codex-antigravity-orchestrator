# Agent Interface Requirements

Proposed full-product interface rules. Existing investigation replies remain governed
by duet/agents.py and cannot be interpreted as project-build replies.

## Roles

- Lead receives requirements, relevant source/diffs, checks and current authority.
  It returns task plans, review outcomes, specific corrections and justified blocked states.
- Builder receives a bounded task batch, accepted base revision, permitted worktree,
  allowed capabilities and budget. It returns changed revision/file information,
  commands/check results and remaining limitations.
- Runtime validates messages and enforces capabilities. A lead decision is not an
  authority grant. A builder's success string is not acceptance evidence.

## Shared Envelope

Version each message schema. Include project/run/task or batch identity, attempt ID,
plan revision, source base, role, configured model/effort, allowed context and requested
operation. Bound sizes and reject unknown/malformed fields. Keep raw tool output and
agent interpretation distinct. Detect partial/refused/missing structured output.

## Review Outcomes

Accepted, changes-requested and blocked are separate outcomes. Acceptance identifies
the exact candidate revision and requirements verified. A mixed batch records task-level
results. Rejections identify corrections and evidence. Infrastructure failures are
recorded separately from rejected implementations for the three-rejection policy.

## Capabilities and Usage

Adapters declare supported launch, structured output, tools, workspace scope, model
selection, cancellation, usage and failure classification capabilities. Validate them
against the installed harness rather than assuming compatible flags across products.
No silent model fallback. Normalize reported usage with source/availability fields.

The initial budget counts agent calls. Descendant subagent calls must be accounted
for or disallowed where they cannot be bounded. A process tree limit does not count
provider calls. Precise build-adapter enforcement is a later implementation gate.

## Existing Prototype

Codex uses read-only noninteractive execution. Antigravity uses plan mode. The prompt
forbids source edits and subagents; action_json requests bounded investigation actions.
Saved replies are schema-validated, and uncertain attempts do not automatically retry.
These contracts remain intact for MCP bootstrap investigations.

## Planning Slice

Use [the planning data model](../../specs/001-project-planning/data-model.md) and
[planning interface](../../specs/001-project-planning/contracts/planning-cli.md).
Duet supplies bounded source context and validates returned plans. Embedded templates
need pinned provenance and notices before redistribution.

# Research: Build, Review and Correct a Task

Status: original design research 2026-11-15; subsequent evidence dated below.
The original source review used implementation commit 3d13c54 and no model account.
The separately authorized 2026-11-22 startup observation is not live-build proof.

## T031 installation inspection checkpoint, 2026-11-19

### Subsequent startup observation, 2026-11-22

After separately scoped user approval, one native Windows agy 1.5.9 invocation ran
with gemini-3.8-flash-high/high, empty streaming input, a 15-second deadline and a
temporary custom agent declaring tools: [], mainAgent: true, subagent: false,
mcpServers: [], skills: [], plugins: [], and commandExecutionPolicy: off. The
temporary settings requested plan mode and strict permissions. No task prompt or
project files were submitted. The initial automatic approval rejection occurred
before execution; the approved single invocation then exited 0 with native stopped
Job evidence and one init event. That one-invocation approval is consumed.

The init event echoed the requested agent/model and strict permission mode, but
also reported 60 tools. Matching agent text alone does not prove the custom file
was loaded. No tool execution or task turn was observed. No provider usage totals
were emitted, so zero billed usage is not independently established. Raw logs,
process evidence, paths and conversation identity remain private.

### Supported-controls investigation, 2026-11-22

The official [CLI changelog](https://github.com/google-antigravity/antigravity-cli/blob/main/CHANGELOG.md)
introduced `excludeDefaultComponents: true` in 1.2.1 to exclude default prompt
sections and built-in tools. Our approved 1.5.9 startup did NOT include this flag
or `inheritCustomizations: false`; it cannot rule out that stronger profile.
A collaborator's [configuration guidance](https://github.com/google-antigravity/antigravity-cli/issues/1270)
also identifies `inheritMcp`, `inheritCustomizations`, `rules`, `agents` and `hooks`
as supported frontmatter keys. Empty MCP/skill/plugin lists alone do not establish
complete isolation of inherited customizations.

A maintainer's [text-only worker guidance](https://github.com/google-antigravity/antigravity-cli/issues/1080)
says a selected custom agent with `tools: []` removes tool/subagent declarations.
It also recommends an isolated home and two credit settings, `useG1Credits: false`
and `userSettings.useAiCredits: false`, in separate configuration files. Our
startup set only the first; its account spending behavior is not proven by that.
Private HOME alone is not a credential or OS sandbox boundary.

However, [issue 1015](https://github.com/google-antigravity/antigravity-cli/issues/1015)
contains later reporter observations that contradict a blanket zero-tools claim:
1.5.10 reportedly emits the same 60-name init catalog for different tool allowlists,
while the model declarations are filtered but still include `manage_task`. Older
reports compare empty and explicit allowlists with similar caveats. These are
external reports on other versions/platforms, not native proof for our 1.5.9 binary.
They mean `init.tools` cannot safely be assumed to be the effective model request.
Neither a nonempty catalog nor matching `init.agent` alone settles actual controls.
An empty catalog would also be insufficient to establish routing/isolation.

The inspected changelog through 1.5.14 does not identify a verified fix for this
specific main-agent/effective-tool reporting problem. Its 1.5.13 custom-model
`supportsToolCalls: false` fix concerns custom-model configuration, not proof for
the selected subscription-backed model. No CLI update or account check was run
as part of this follow-up research.

**Gate outcome**: no supported zero-tools profile is independently verified yet;
this is not proof that Antigravity cannot support the project. T031 remains open.
Do not implement a runtime gate equating init catalog names with actual model
capabilities. The initial unused startup-parser draft was kept private rather than
shipping a misleading or disconnected safety check. No application code changed.

**Next evidence required**: establish a supported, credential-free method to
observe the final model request after custom-agent resolution. Test an isolated
profile using `tools: []`, `excludeDefaultComponents: true`,
`inheritCustomizations: false`, `inheritMcp: false`, explicit empty customization
lists and command execution off, with a one-tool positive control and a missing-agent
negative control. Capture actual declarations, selected model/effort and schema;
verify customization isolation, routing, budgets and descendant cleanup separately.
Do not expose real credentials to an unverified endpoint. An init-only rerun or
model self-report cannot substitute for these checks. If no such method exists,
review the builder boundary explicitly before expanding dependent infrastructure.

The user requested continued supported-controls research and no further account
checks without approval. The single approved startup allowance is consumed. No
switch to SDK/API billing, substitute model/builder, weaker tool policy, installation
or external issue publication is authorized by these findings.

### Earlier version/help evidence

Native Windows inspection of installed Antigravity 1.5.9 used only --version and
--help with a private temporary working directory/home, filtered environment,
bounded output/deadlines and native stopped-process evidence. Both completed.
The required --agent, --disable-slash-commands, --effort, --json-schema, --model,
--output-format, --print, --print-timeout and --settings options were observed.
No prompt, login, configuration change or model request was attempted.

The repeatable setup command is `python -B -m duet.builds.diagnostics` with agy on
PATH. It reports option presence, executable identity digest and explicit blockers.
Exit 3 means capability remains unavailable, including when all options are present.
It reads no account configuration in Duet; it trusts the installed executable's
help behavior. Temporary home/env separation is not filesystem/network isolation.
It cannot mint CapabilityProof or enable the registry. T031 remains incomplete.

Official [headless documentation](https://antigravity.google/docs/cli/headless/)
describes single-prompt output, structured replies and init-event tool inventories.
[Custom agents](https://antigravity.google/docs/subagents/) document explicit tool
lists, a candidate approach for the tool-free profile. Neither is native proof of
the selected primary agent's effective tool set or disabled descendants.
[Customization discovery](https://antigravity.google/docs/customization-discovery/)
and [settings](https://antigravity.google/docs/settings?tab=cli) also document global
hooks/plugins/MCP configuration; hooks are separate from settings.json. A settings
override alone therefore does not demonstrate that executable customizations are off.

Remaining evidence: effective zero-tools/subagents, customization isolation and a
proven credential-free inference route. No provider route is inferred from missing
help flags. Do not send a prompt through the user's account to fill these gaps
without separately approved scope/model/effort/budget. This is unresolved capability,
not evidence the project is impossible and not permission to weaken the contract.

## R1: Separate real orchestration from fixture dispatch

**Decision**: Add BuildService and a strict schema-4 build namespace. Preserve the
existing FixtureExecutor path. Collect new agent steps in shared accounting exactly
once, and explicitly distinguish real/fixture acceptance in task validation.

**Rationale**: `duet/execution/service.py` rejects real workspaces; its result evidence
is simulated. `duet/execution/models.py` requires fixture-review provenance for an
accepted task. `duet/session.py` currently collects only planning and fixture
execution attempts. Removing a type check would bypass these invariants.

**Alternatives**: Reuse fixture replies as real evidence (false provenance); add an
independent ledger (budget bypass); replace investigation agents (compatibility break).

## R2: Tool-free inference followed by broker effects

**Decision**: Each agent call returns typed data. After durably completing that
inference attempt, separate broker operations read files, apply checked text changes,
run named checks or capture candidates. No agent gets native project tools.

**Rationale**: `duet/workspaces/models.py:agent_exclusion` and WorkspaceJournal
correctly forbid mutations while an agent is active/uncertain. Keep the loop phase
separate from a process attempt. Extend repository receipt and exclusion validation
to new broker effects rather than pretending a file write is a capture operation.

**Alternatives**: Native unrestricted editing (permission/accounting bypass);
keeping an agent attempt running across capture (self-conflict); trusting only a
prompt to forbid tools (not enforcement).

## R3: Conditional harness capability, not invented Antigravity controls

**Decision**: Built-in adapters are enabled only by offline, version/profile-bound
proof of the effective tool-free configuration. Reuse the Codex planning loopback
probe pattern with a review schema. Antigravity starts unavailable until equivalent
controls can be verified; no speculative command flags or automatic installs.

**Evidence**: Local `Get-Command agy` found no executable on this session's PATH.
Existing `duet/agents.py` uses plan/sandbox flags and a restrictive prompt, which
does not prove zero tools. `duet/planning/codex.py` routes an offline fixture to
loopback, inspects actual model/effort/tools and rejects unexpected events.

Official [Antigravity headless documentation](https://antigravity.google/docs/cli/headless/)
describes structured replies and stream events. Its
[CLI reference](https://antigravity.google/docs/cli/reference/) documents explicit
model/effort selection, and warns that the sandbox flag has no effect where
sandboxing is unavailable. These facts do not prove a zero-tools supported profile
for the installed harness. Documentation was checked 2026-11-15.

The [custom-agent documentation](https://antigravity.google/docs/subagents/) lists
an explicit tool allowlist and primary-agent selection. This is a promising profile
candidate to investigate against an installed version, not proof that an empty
list disables every built-in/extension tool or that local-only probes are supported.

**Capability checklist**: Identify executable and trusted launch assets; isolate
user/project tools, hooks, MCP, skills and discovery; disable descendant agents;
verify selected model/effort, final schema, actual offered tools and effective
configuration; route probes solely to a credential-free local fixture; bound output
and cancellation. No new provider endpoint or direct-API fallback is authorized.

**Alternatives**: Treat `plan`/sandbox as no-tools proof (incorrect); issue a paid
canary (requires separate consent and still weak evidence); silently use another
builder (violates selected roles); call a nonlocal service during preflight (spending
and privacy risk). The implementation can deliver offline orchestration and explicit
unavailable responses while live support is blocked; it must not label that full live
005 completion. A supported profile must be added and reviewed before enabling it.

## R4: Truthful check execution policy

**Decision**: Named check definitions contain fixed argv, cwd derivation, environment,
deadline, output bound and criterion coverage. Built-in static checks can run without
executing candidate code. Project-code checks require explicit `trusted-host` consent,
or a verified `required-isolation` runner. No isolation runner is promised in 005;
that policy returns unavailable when unsupported.

**Rationale**: `run_process` bounds lifetime/output and can prove owned descendants
stopped. Windows Jobs, POSIX process groups, worktrees and Python isolation flags
do not confine arbitrary project-code filesystem/network effects. A check command
allowlist prevents model-supplied shell injection, not malicious code execution.

The consent summary must state host-user privileges, lack of network/filesystem
containment, possible indirect deletion/install/publication or external spending,
and the user's responsibility to trust code. If that trust would contradict selected
restrictions, the requested check is unavailable, not implicitly authorized by test
permission. Only fixed harmless demo code uses the demo's trusted-host check fixture.

**Alternatives**: Treat tests as safe because argv is fixed (false confinement);
require a new portable sandbox now (large separate platform feature); accept
functional behavior based only on static syntax checks (inadequate evidence).

## R5: Exact acceptance, integration deferred

**Decision**: Keep candidates immutable and unreviewed in their original namespace.
Append separate review/acceptance receipts referencing exact commits/trees/content.
Existing capture already retains a local commit: acceptance does not invent a
second identical commit. No-change acceptance references the retained current parent.

**Rationale**: Current candidate validation requires `review_status=unreviewed`.
Approval of a later candidate cannot confer acceptance on earlier/later content.
Accepted results stay local; source/project integration is outside this slice.

Workspace creation currently derives from original `git.base`, not an integrated
accepted branch. Therefore **all dependency-bearing real task launches are blocked
with `dependency_base_unavailable` in 005**, even when predecessor phase is accepted.
Existing simulated dependency behavior remains unchanged.

**Alternatives**: Mutate old candidates (breaks history); mark predecessors accepted
and launch dependencies on original content (incorrect build); include the full
integration/scheduler now (unbounded feature).

## R6: Conservative recovery and review evidence

**Decision**: Journal file/check effects with existing repository-wide exclusion and
receipt ordering. Reconciliation attaches only conclusive matching results and never
executes missing actions. Review exact retained blobs/check digests, not mutable
worktree content or builder summaries. Persist context omissions; required material
over the bound blocks review instead of silently truncating it.

**Rationale**: Existing workspace protocol already handles uncertain cross-store
effects; retain that protection. Agent completion and process cleanup require
independent evidence. Missing final output after a launch does not prove no spend.

**Alternatives**: Automatically complete partial edits or retry inference (overwrite/
duplicate effects); trust an agent's pass statement (not observed evidence).

## Research limitations

The two planning research passes inspected local code without edits or live calls.
DevRelay tools are not available in this session; no community consensus is claimed.
Native Antigravity behavior and any future enforced check sandbox remain unverified.
These are explicit capability outcomes, not unresolved permission defaults or a
reason to weaken the design. Review the design before implementation.

# Planning CLI Contract

Implemented prototype interface. Real-account adapter verification remains separately pending.
Run from an installed Duet environment or the repository root.
All commands are thin adapters to the same planning service for future MCP reuse.

## Common Rules

Use `python -m duet.planning <command>`. Commands read structured input files with
`--input <file>` and the session location with `--session <directory>`. Every
mutation includes `operation_id` and `expected_state_version`; creation has no
expected version. Paths and textual briefs are argv/file data, never shell snippets.
Reject unknown input fields, invalid versions and inputs exceeding configured bounds
before starting processes. JSON stdout is the default; human explanations go to stderr.
A readable export is an explicit output operation.

Success returns an object containing schema_version, session_id, state_version,
plan_revision, status and result. Failure returns error.code, message, retryable,
affected_items and current_state_version when known. Do not print credentials or
private source in generic error messages. Expected failure codes remain stable.

Exit codes: 0 success; 2 invalid input; 3 missing/stale authority or readiness;
4 state busy or conflicting operation; 5 external tool/agent failure or uncertain
attempt; 6 invalid/unsupported saved state. The result body identifies the exact code.

## Commands

| Command | Required operation input | Effect |
| --- | --- | --- |
| create | brief, project_root, project_kind, selected models/efforts, effective settings | Creates private draft session; no model calls or project writes |
| show | none | Reads latest state, checklist, blockers and available usage |
| configure | operation/revision plus changed settings | Saves settings, computes invalidated consent/approval, retains used calls |
| confirm-planning | operation/revision plus displayed scope/settings digest | Records user confirmation for planning calls; cannot approve build |
| generate | operation/revision plus request intent | Reserves a lead call under valid consent and invokes scoped planning |
| answer | operation/revision plus question IDs and answers | Saves answers, invalidates affected plan approval; no implicit model call |
| revise | operation/revision plus structured requirements/task edits | Validates edits, advances content revision; no implicit model call |
| confirm-git-init | operation/revision plus project-root confirmation | Authorizes and performs only the explained local metadata setup |
| approve | operation/revision plus displayed plan/settings/context digest | Records exact plan approval when ready; no builder launch |
| export | destination outside project inputs | Writes readable current plan and machine-readable handoff with approval status |

No command assumes an AI-authored request proves user confirmation. The calling chat
or CLI client must first present the checklist and record the user's explicit choice.
This feature supports a single local user account, not remote multi-user identity.

## Readiness and Idempotency

Approval requires supported scope, complete required answers, valid task references,
acyclic dependencies, compatible effective settings and fresh recorded source context.
A model executable's presence is not proof of authentication. Availability checks
that cannot confirm authentication without spending must say unverified until an
authorized generation attempt reports its result.

Replaying an unchanged completed operation returns its saved response even if later
metadata changed. An operation cannot be reused with different inputs. A new stale
mutation is rejected. Two simultaneous approve calls cannot create conflicting
approvals. Approval can be idempotent without starting execution because start is a
later separate operation.

## Error Catalogue

- invalid_input: malformed/unknown fields, invalid IDs, duplicate tasks or invalid graph.
- scope_unavailable: absent/inaccessible/unsupported project location.
- stale_state: expected version differs from authoritative state.
- stale_context: selected project context changed since planning.
- stale_approval: displayed plan/settings digest no longer matches.
- planning_consent_required: paid call requested without current scope/allowance confirmation.
- budget_exhausted: insufficient remaining lead-call reservation allowance.
- planning_in_progress: another generation is active for this session.
- session_busy: lock unavailable, retryable without treating state as corrupt.
- operation_conflict: same operation identifier used for different contents.
- unresolved_questions: required answers prevent readiness.
- tool_unavailable/capability_unavailable: configured executable or required restriction absent.
- authentication_required/provider_limited/agent_failed: supported structured diagnosis.
- unknown_agent_error: evidence exists but the cause cannot be reliably classified.
- attempt_uncertain: no matching validated result for an interrupted reservation.
- invalid_agent_output: malformed or semantically invalid plan; saved evidence retained.
- git_init_confirmation_required/git_scope_conflict/git_init_uncertain: setup-specific failures.
- unsupported_schema/invalid_state: preserve original snapshot and give recovery instructions.

## Human Checklist Contents

Show brief/project scope, current source/dirty-state notes, lead and builder settings,
permission preset and all overrides, planning/total call allowances with used counts,
automatic local commits, lead-chosen parallelism, merge/push/deployment permissions,
platform/harness limitations and plan changes. Label future execution capability as
not yet implemented during this planning-only delivery slice.

## Implemented Prototype Checkpoint

The local CLI/service now supports create, show, configure, confirm-planning, answer,
revise, approve, explicit Git init and export. Simulated generation is exercised by
an injected lead in tests and by an explicitly labelled disposable demo. The Codex
adapter now uses a zero-tools preflight before a confirmed generation can reserve
a real call. Live-account verification is still pending.

### Exact Prototype JSON Shapes

Creation requires operation_id, brief, project_root, project_kind, selected_files
and settings. Settings require preset (basic-approvals/all-approved) and call_limits
with codex/agy integers 0..10000. Optional permissions are allow/ask/deny overrides
for read/edit/test/install/delete/commit/merge/push/deploy/lead_switch. Optional models
and efforts have codex/agy strings; existing investigation defaults are preserved.
No preset raises a budget or grants rights outside the selected project scope.

IDs use 1..128 ASCII letters/digits/underscore/hyphen, beginning with a letter/digit.
Briefs are nonempty, at most 20000 characters. Select at most 32 unique safe relative
UTF-8 files, each at most 32768 bytes and at most 128 KiB combined. Credential paths
are excluded. Source context is partial and labelled accordingly. Permission-denied
reads are not performed. Snapshot limit is 4 MiB, 1024 operations and 256 attempts.

A plan contains requirements, tasks, questions, assumptions, observed_behavior and
requested_changes. Each collection is limited to 128 records (text lists to 32).
Requirements contain id, intent, description, priority (required/optional), verification
(nonempty text list). Tasks contain id, intent, title, requirement_ids, dependency_ids
and acceptance_criteria (nonempty list). Questions contain id, text, impact, required
(boolean). Answers are separate user-supplied records; model replies cannot answer
on the user's behalf. Intent is immutable for an existing requirement/task ID.
Removed IDs are retired. Every required requirement must be covered before approval.

Mutation commands use operation_id and expected_state_version. configure carries a
full settings object; confirm-planning and approve carry confirmed_digest; revise
carries a full plan plus optional refresh_context boolean; answer carries an answers
object mapping question IDs to nonempty text. generate carries intent and optional
retry_of naming an uncertain attempt. confirm-git-init carries confirmed_project_root.
export takes only destination and is a derived output operation; it never overwrites
an existing destination. A source-stale export marks approval_current false and
retains original approval evidence for audit, not current build authority.

Canonical digest version 1 is SHA-256 over UTF-8 JSON containing digest_version=1
and content, using sorted keys, ensure_ascii=false, allow_nan=false and separators
comma/colon without spaces. Array order is preserved. Counters/events/timestamps are
excluded from plan authority. Proposed state fields not yet collected, such as
measured token totals, are reported unavailable rather than fabricated.

Additional prototype errors are readiness_blocked (including uncovered requirements)
and deadline_exceeded. Git-init interrupted intent cannot be silently replayed.
The CLI returns the documented exit-code families. There is no builder or MCP
planning tool in this feature checkpoint.

### Codex Adapter Details

The adapter is in duet/planning/codex.py, called by the planning service. It checks
the installed CLI against a bounded loopback-only fake Responses endpoint before
reserving a live attempt, with the selected model/effort and all model-facing tools
disabled. It never forwards fixture requests to another endpoint. A routing assertion
rejects a real-provider configuration in the preflight path. A changed executable
or a nonempty tool catalog rejects capability validation.

After preflight, exact session version/consent/budget checks run again. A successful
reservation stores adapter identity. Execution uses source excerpts on stdin, a
scratch directory outside project inputs, a strict output schema, bounded JSONL and
reply files, a 90-second process deadline and native process-tree cleanup. Normal
Codex authentication is reused; no credential is copied into project or state data.
Private process/prompt/usage logs remain in the session evidence tree.

One call means one CLI invocation; provider-internal retries/requests can occur
within that invocation. Known token counts and elapsed time are shown only when
all relevant attempts report them; otherwise the total remains unavailable. This
is not billing or provider-account quota enforcement. The read-only/tool-disabled
configuration assumes a trusted CLI and host and is not full host isolation.

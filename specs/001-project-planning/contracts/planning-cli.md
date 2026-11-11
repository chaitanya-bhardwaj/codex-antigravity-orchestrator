# Planning CLI Contract

Proposed interface for implementation. Commands below do not exist yet.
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

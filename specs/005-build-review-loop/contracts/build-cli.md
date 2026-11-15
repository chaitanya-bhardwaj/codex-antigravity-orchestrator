# Local Build Controls

Proposed interface schema 1; these commands are **not implemented yet**.

`python -m duet.builds <command> --session <directory> --input <request.json>`

show takes no input. Other session controls use operation_id and
expected_state_version, except observational previews/capability checks which use
expected_state_version without operation_id. Derive all paths and evidence IDs
internally; reject unknown fields. Use existing structured error envelope/exit
families. Replay exact operation result before current-version validation;
changed content under an existing ID is operation_conflict. Pending operations
never authorize a second invocation.

## Controls

| Command | Additional input | Effect |
| --- | --- | --- |
| show | none | Saved loops, tasks, blockers, proposals, evidence summaries, acceptance and shared usage |
| capabilities | roles | Offline verification for requested codex/agy roles, with private diagnostics; no account calls |
| preview | run_id, task_id, workspace_id, policy | Show exact effects, permissions, selected models/efforts, check risks, capability status and confirmation_digest |
| prepare | same fields plus confirmed_digest | Recheck summary; create loop and compatible schema-4 state; no dispatch |
| step | loop_id, purpose (build/review/escalate) | At most one reserved inference invocation; save response/proposal/review or blocker; no automatic file/check effect |
| decide | loop_id, proposal_id, proposal_digest, decision (allow/deny) | Concrete pending proposal decision; cannot override deny or unsupported capability |
| apply | loop_id, proposal_id, proposal_digest | Apply previously validated/authorized file effects once under shared journal |
| check | loop_id, check_id, confirmed_digest | Execute one registered check for the exact revision under confirmed execution policy |
| preview-check | loop_id, check_id | Display exact check, revision, effects/risks, permissions and confirmation_digest |
| capture | loop_id, confirmed_digest | Delegate existing preview-bound WorkspaceService capture, then associate exact revision; never bypass candidate consent |
| preview-capture | loop_id | Existing workspace capture display plus loop binding and no-change revision eligibility |
| reconcile | loop_id, target_kind (step/effect/acceptance), target_id | Attach conclusive internal evidence only; no calls, writes or repairs |
| retry-step | loop_id, step_id, confirmed_uncertain_effects_digest | Explicitly acknowledge unknown paid outcome after proven tool-free process cleanup; abandon only that inference, then reserve a new same-context invocation |
| resolve-escalation | loop_id, rejected_review_digest, decision (continue/block), rationale | Basic user decision or user block; all-approved continuation requires internal saved lead evidence |
| demo | separate fresh-destination request | Fixed offline actual-file journey, described below |

capabilities accepts only roles, never executable/config overrides. Local scratch
artifacts do not update session authority; include observed state version and proof
identity in output. Configuration changes or an unsupported role invalidate proof.
Prepare may record a valid scoped loop with an unavailable adapter, but it reports
dispatchable=false and never implies that a ready loop can make a live call.

`policy` accepts read_paths, checks and execution_policy plus optional
context_limit, agent_seconds and check_seconds as defined in the data model.
Criterion bindings and writable scope derive from the approved task/workspace;
callers cannot redefine them. Concrete check commands come
from a trusted built-in registry. Preview exposes truthful trusted-host risks;
the confirmation binds them. All-approved still cannot bypass this initial summary,
explicit denials, unavailable isolation or an unverified agent adapter.

step performs authority/capability/readiness/budget checks before reservation.
Its result has kind, step_id, any proposal/review_id, blockers and exact usage.
After a valid review response, internal acceptance validation/attachment may occur
without a second model call. There is no public accept/result-import endpoint.
File apply, check and capture are explicit subsequent controls, so pending consent
or a stopped CLI cannot silently run another effect. Trusted callers may automate
these controls only within actual preapproval.

Read/check response requests are saved with the step. Permitted requested reads
are resolved by the broker when constructing the next step, not by an arbitrary
public path reader. A fresh step always costs a new shared reservation; evidence
inspection/reconciliation does not.

Capture wraps existing exact candidate preview/confirmation and its separate
workspace operation ID derived from the outer operation. Save association intent
before delegation; replay finds the same child operation/evidence and cannot
recapture. All inner version changes are read/verified internally, never guessed
by a caller. A missing association result is reconciled from matching saved child
evidence without repeating the Git write. Ordinary workspace capture remains usable
but a newer candidate invalidates the loop's old checks/review eligibility.

## State, exclusion and authority

Before process launch reserve a durable shared step and register cross-interface
exclusion; release short locks while awaiting the process. Existing workspace
create/capture/remove and fixture dispatch must see active/uncertain build work.
Broker apply/check use shared repository receipts for cross-session/root exclusion.
No model/user wait holds repository/root/workspace/session locks. A question alone
does not block a different independent task. No parallel worker scheduler is added.

Only independent real tasks are initially dispatchable. Any dependency_ids produces
dependency_base_unavailable until accepted-base materialization is implemented.
Do not change existing simulated dependency behavior or confuse acceptance with
integration. All results include project_execution_complete=false and
integration_available=false. real_builder_available reflects actual verified
adapter capability, not just the existence of this interface.

Read-only show/reconcile remain usable for stale runs, subject to current read
permission and private evidence ownership. They cannot renew execution authority.
No new retry bypasses unresolved file effects or live ownership. Known saved replies
can attach without spending; uncertain replies cannot be manufactured/imported.

retry-step requires an actual explicit user decision in either preset. The digest
is shown by inspection and binds original reservation/context/capability and cleanup
proof plus possible duplicate spending. Save abandonment and terminal inference
receipt before a new reservation; retain the old charge and reject late attachment.
The new step must use the same immutable context/purpose/model/effort and current
authority. No cleanup proof, tool-free proof or unresolved broker effect means
refusal. It cannot retry a file/check effect or auto-complete a partial batch.

## Demo and error families

`python -m duet.builds demo --input <json>` accepts exactly operation_id and fresh
absolute destination, no session/model/settings/executable overrides. Parent must
exist; existing/partial output is preserved and refused. Fixed disposable source,
session, work-root and report are siblings. Fake agents return deterministic
proposals/reviews; actual filesystem, checks and Git capture execute on fixed sample
code. Mark simulated_agents=true, actual_agent_calls=0 and account fixture steps
explicitly. Demo approval applies only to that fixed sample, never another project.

Retain existing exit families: input/state 2, authority/readiness 3, conflict 4,
uncertainty/external 5, unexpected internal error 6. Add explicit reasons where
needed: dependency_base_unavailable, execution_policy_required,
required_isolation_unavailable, context_incomplete, check_content_changed,
proposal_conflict, build_uncertain. Reuse permission_denied, permission_required,
capability_unavailable, budget_exhausted, stale_approval/state/context,
workspace_uncertain and evidence_conflict rather than inventing aliases.
Generic errors expose no credentials, private content or raw provider config.

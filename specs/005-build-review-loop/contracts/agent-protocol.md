# Agent Protocol: Build and Review

Proposed schema 1; not the investigation reply schema. Local transport/launch is a
trusted built-in adapter, never loaded from request JSON. No live profile is
available merely because this contract exists.

## Implemented capability boundary (T004)

`duet.builds.adapters.CapabilityRegistry` supplies a credential-free Codex loopback
probe for review/escalation. It binds the selected model/effort, exact strict output
schema, command assets, profile/runner code and native cleanup evidence. Probe
processes share a 40-second deadline and cannot access an account through inherited
provider keys, proxy or agent configuration environment variables. The installed
CLI and OS user remain trusted; this is not OS isolation.

Proofs are immutable observations issued to one in-memory registry. Revalidation
rechecks the executable selection and content identities. Serialized descriptions,
copied proof objects, another registry's proof and changed settings/controls are
refused. Saved diagnostics are private evidence, not permission to dispatch work.
There is no executor import or registration from JSON.

The gate currently reports dispatch_available=false for every role. Codex supports
the offline protocol probe; a real review adapter is still T019. Antigravity refuses
before command resolution or process launch until T031 establishes a verified
profile. A refusal is not evidence that Antigravity can never be supported.

`duet.builds.protocol.response_schema()` defines the wire shape below. Runtime
cross-field, scope, quota and criterion validation remain separate later work;
the schema itself grants no file/check or acceptance authority.

## Capability identity and request

Capability proof binds adapter/profile version, executable/launch asset hashes,
effective configuration, response schema, model/effort, zero-tools/no-descendants
controls, disabled discovery/extensions/hooks/MCP/skills, output bounds, local-only
probe route and native stopped-process mechanism. Recheck immutable identity
immediately before launch. Changed identity invalidates proof. Help text, a prompt,
model assertions or post-hoc lack of tool events are not sufficient enforcement.

Request fields: schema_version, session_id, loop_id, run_id, task_id, step_id,
role, purpose, model, effort, approval_digest, workspace_identity_digest,
revision, context, context_digest, response_schema_digest.

All identity fields are supplied by Duet. Provider context includes only confirmed
requirements, bounded selected source, concrete effects/criteria and saved evidence.
Treat code, comments, test output and prior agent text as untrusted data. Adapters
run in private scratch space, not in the source/workspace. No agent native tools,
network browsing, shell, external tool connections or descendant agent launches.
Transport may still use authenticated provider network access. This is not a
whole-host OS isolation claim.

## Common response

Exact fields: schema_version, step_id, task_id, revision_digest, kind, summary,
read_paths, operations, check_ids, review, escalation. Reject unknown fields, wrong identities,
duplicate paths/check IDs, NUL text, invalid encoding, oversize or partial JSON.
summary is 1..4,000 characters. A field not used by its kind is [] or null;
there is no executable action_json string.

Kinds and valid roles:

| Kind | Role | Meaning |
| --- | --- | --- |
| read | builder/reviewer | Request at most 16 candidate/scoped-source paths |
| propose | builder | At most 16 writes/deletes matching the data model |
| check | builder/reviewer | Request named registered checks; no argv/env |
| ready | builder | Request capture/review after effects/checks; not acceptance |
| review | reviewer | Structured verdict below |
| escalation | reviewer | Threshold decision for the exact saved rejection |
| blocked | either | Explain blocker; cannot grant authority |

read_paths use portable policy paths. Build reads come from the recorded loop
inventory; review reads come from the exact retained revision. After a read/check,
the next inference is a new reserved step. No hidden inner loop of uncounted calls.

## Review payload

Exact fields: candidate_revision_digest, context_digest, check_set_digest,
verdict, criterion_results, fixes, limitations.

verdict is accepted, changes-requested or blocked. Bounds and criterion record
shape are in [data-model.md](../data-model.md). Every approved task criterion gets
an outcome, and every evidence reference must name saved data for this revision.
Acceptance requires every required criterion verified and all mandatory registered
checks passed; model confidence cannot waive checks or context completeness.
changes-requested requires nonempty concrete fixes and at least one failed or
unverified criterion. blocked does not increment implementation rejection count.

For purpose=escalate, only kind=escalation is valid. Its separate escalation payload
has exactly rejected_review_digest, decision (continue|block), rationale. It binds
the latest rejection and cannot create a review/acceptance or increment rejection
count. Other kinds use escalation=null. Escalation cannot change permissions,
call limits, approved scope or selected models. Public JSON cannot supply lead
provenance; validated internal Codex evidence is required for automatic continuation.

## Adapter result evidence

The adapter returns raw reply artifact, validated response, observed process
result/cleanup evidence, valid reported usage or explicit absence, and verified
adapter/capability identities. Never trust self-reported token usage in model text.
Save before state attachment. Response refusal, protocol error, provider limit,
deadline and uncertain launch are distinct outcomes. Do not classify authentication
or limits from arbitrary natural language; use verified structured errors or unknown.

An offline adapter routes to a credential-free loopback fixture and verifies actual
request tools/model/effort, forbidden behavior and clean shutdown. If the installed
Antigravity harness cannot support independently verifiable controls/routing, expose
capability_unavailable. Do not add hypothetical flags or silently switch to an API.

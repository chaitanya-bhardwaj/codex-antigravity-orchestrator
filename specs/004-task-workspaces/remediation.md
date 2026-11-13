# Task Analysis Remediation

Date: 2026-11-13. Follow-up design edits explicitly authorized by the user.
Implementation remains unstarted; passing a document review is not runtime proof.

| Finding | Severity | Concrete correction | Task coverage |
| --- | --- | --- | --- |
| A released process lock did not tell a second session about the first session's uncertain Git operation | High | Durable repository-wide receipts, foreign-session scans, stopped-process proof, session-result-before-terminal-receipt ordering; no takeover/force-clear | T008/T009/T025/T026/T029 |
| Controlled Git behavior had no complete explicit command/configuration matrix | Medium | workspace-git-v1 environment, overrides, typed command forms, preflight ordering, source-inspection boundary and capability/trap tests | T006/T007/T010/T038 |
| Reusing a previously owned work_root lacked a concrete identity/provenance schema | Medium | Immutable versioned root header, exclusive initialization, creator receipt, directory identity, slot/registration proof, root-lock order and bounded namespace validation | T005/T012/T013/T016/T030 |

Details are in [ownership-protocol.md](contracts/ownership-protocol.md) and
[git-profile.md](contracts/git-profile.md); the plan, data model, CLI contract,
validation guide and 40-task list have matching references. Source investigation
also identified that existing approval inspection calls the old Git helper; the
workspace path must use its controlled inspector from the first query, while
preserving defaults for existing services.

The exact global flag prefix was checked with local Git 2.50.1.windows.1 using
--version only. No target worktree, repository source, runtime code or live agent
was changed for this remediation. Full native behavior remains future test work.

The subsequent read-only analysis report is delivered in the chat. This record
describes the applied corrections rather than pre-asserting that analysis outcome.

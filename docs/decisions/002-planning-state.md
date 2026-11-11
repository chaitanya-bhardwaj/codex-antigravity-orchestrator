# ADR-002: Planning State and Revision-Bound Authority

Status: proposed technical design implementing accepted approval/recovery behaviour.

## Context

Legacy State requires unchanged configuration/source/tool identity. Planning needs
intentional edits, saved questions and approvals that remain meaningful across clients.

## Decision

Introduce a separate planning schema. Initially use one authoritative atomic JSON
snapshot with short exclusive lock/reload/version-check transactions. Separate
state_version, plan_revision and approval content digest. Paid-call reservations
commit before launch; late results attach only to matching current input.

## Alternatives

Extending legacy State would mix incompatible domain assumptions. A database may be
appropriate for the later scheduler, but is unnecessary for one planning owner.
Several authoritative Markdown/JSON files would make approval and usage consistency
harder to establish after partial writes.

## Consequences

Existing investigation checkpoints remain intact. Human-readable exports cannot
authorize execution. Future storage migration requires explicit schema handling.
Approval excludes volatile usage counters but binds limits/settings; consumed calls
never reset merely because a user increases a limit.

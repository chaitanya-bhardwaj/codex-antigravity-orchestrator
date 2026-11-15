# RFC-003: Whole-Project Completion and Handoff

Status: future design outline. Product requirements P15, P16, P17, P18.

The current package/MCP release requires serial accepted-base integration and
whole-project verification; it does not depend on implementing RFC-002's parallel
or detached runtime. Versioned package installation and installed MCP checks are
release gates. No app/frontend or dedicated docs website is required.

## Problem and Outcome

Accepted isolated tasks can still fail together. Check the integrated revision against
the approved requirements and deliver an understandable result with remaining limitations.

## Required Contract

Each requirement maps to verification evidence or an explicit failed/blocked/unverified
outcome. The checked integrated revision is recorded. Required gaps keep project status
incomplete. Correction work stays within approved scope and budget or needs reapproval.

Handoff includes code location/branch, accepted commit, setup/run instructions, check
results, usage availability, blocked work and continuation information. Automatic accepted
commits do not imply authority to merge, push or deploy. Publication requires approved
plan scope and effective permissions at dispatch.

## Verification

Use Python CLI and small-web fixtures with preselected checks, including one seeded
integration failure and one manual check. Reject stale report/revision mismatches.
Test required versus optional gaps, denied merge/push, lost publication response and
an entirely local delivery without remote credentials.

## Decisions Required Before Implementation

Supported check types and trust, manual evidence ownership, optional-requirement semantics,
packaged artifact checks, publication idempotency, data redaction and exact release criteria.

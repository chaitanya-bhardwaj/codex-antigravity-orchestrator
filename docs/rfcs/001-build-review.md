# RFC-001: Writable Build and Batch Review

Status: future design outline. Product requirements P06, P07, P10, P12, P14.

## Problem and Outcome

Turn an approved task graph into Antigravity changes that Codex reviews against
actual source and test evidence. Preserve the existing investigation path.

## Required Contract

A task attempt names approved plan/settings revision, accepted source base, task IDs,
workspace identity, allowed capabilities, model/effort and reserved call allowance.
The builder returns candidate revision, changed files, executed checks, results and
limitations. The lead returns per-task accepted/changes-requested/blocked outcomes
for a batch, identifying the exact reviewed candidate and corrections.

## Acceptance and Integration

Validate response schemas and side effects. Recheck source/base identity at integration.
Create local commits only for accepted work, with requirements/attempt provenance.
Partial batch acceptance must not rerun accepted work or reset rejection counts.
Infrastructure failures and rejected implementations are different counters.

## Verification

Seed a defect that local builder checks miss; require independent acceptance evidence.
Test malformed/missing replies, changed candidate after review, partial batch acceptance,
third rejection and budget exhaustion. A late result cannot overwrite a new plan.

## Decisions Required Before Implementation

Exact write-capable harness restrictions, source context retrieval, batch sizing,
reviewed revision handling, shared-interface dependency contracts and initial dirty
repo/empty-history baseline. Retain concrete evidence rather than asserting that a
review prompt inspected everything.

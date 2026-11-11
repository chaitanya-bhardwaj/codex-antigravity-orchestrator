# Quickstart Validation: Project Intake and Approved Planning

This is a proposed validation guide for the planned implementation. The commands,
fixture files and test module named below are future deliverables, not runnable
features in the current checkout. Run these scenarios after implementation.

## Prerequisites

Python 3.11+, Git, a disposable temporary directory and an installed/source Duet
checkout. Deterministic scenarios use a simulated lead selected by a test-only
injected adapter, not a hidden production model fallback. No real model account is
required for the simulated acceptance journey. Native Windows and Linux both need runs.

## Automated Acceptance Entry Points

Planned command from the repository root:

```text
python -B -m unittest tests.test_planning -v
```

The implementation must reconcile this target with the repository's existing test
discovery layout. If tests are not importable as a package, use discovery instead:

```text
python -B -m unittest discover -s tests -p test_planning.py -v
```

Then run the existing full suite and report new failures separately from the
recorded Windows newline baseline. Test logs belong in ignored private paths.

## Scenario A: Python CLI Project With Two Confirmations

1. Copy a disposable Python CLI fixture to a temporary project folder. Record the
   original contents and Git status. Put the session directory outside the project.
2. Invoke create with a brief to add a filtering option and the python-cli category.
   Expect draft state, no lead calls and unchanged source files.
3. Invoke generate before confirm-planning. Expect planning_consent_required and
   zero model launch/reservation. Show explains which confirmation is missing.
4. Inspect the setup summary and explicitly confirm its scope and allowance digest.
5. Generate with the simulated adapter. Expect one reserved lead call and a validated
   requirements/tasks draft. Original source remains unchanged; zero builder calls.
6. Answer any required questions and revise a completion criterion. Expect an updated
   plan revision. Review final effective settings and current source-context status.
7. Approve the displayed revision/digest. Expect approved-plan status, not a running
   build. Export contains requirements, task graph, settings and approval evidence.
8. Replay approve with the same operation ID. Expect the same approval outcome and
   no extra call, builder or source change.

The request files must follow contracts/planning-cli.md. The test fixture owns their
exact values so the guide does not duplicate mutable schema examples.

## Scenario B: Small Web App and Source Context

Use a tiny static small-web fixture with a documented run command. Request a new
page interaction. Verify scoped source inspection, explicit completion checks and
independent tasks. Modify one selected source file after the plan is generated.
Approval must report stale_context. Refresh context through an authorized new
planning/revision operation and require approval of the resulting current plan.
User modifications must remain intact throughout.

## Scenario C: Stale Clients and Budget Concurrency

Read one state_version into two simulated clients. Client A changes permissions;
client B submits a new approval operation with the stale version. Expect stale_state,
not acceptance or silent overwrite. Reopen the session and verify A's change persists.

Give the session one remaining lead call and force two competing generation requests.
Only one may reserve and launch. The other observes active planning or exhausted
allowance. Reopening the completed operation cannot spend another call.

## Scenario D: Uncertain Attempt and Late Response

Reserve an attempt, interrupt the disposable process at the launch/result boundary,
then reopen. The allowance remains consumed. Show identifies uncertainty; generate
with that operation must not blindly relaunch. If matching validated evidence exists,
reconcile it without another call. If the plan changed during generation, retain the
result as stale evidence and do not replace the newer plan.

## Scenario E: Local Git Initialization

Create an empty disposable folder with no enclosing repository. Decline Git setup;
verify no metadata appears. Explicitly confirm initialization; verify a local repository
exists, with no remote, staged files, commit or identity configuration introduced.
Plan an empty-history project successfully without claiming it is ready to build.
Try a folder inside an existing enclosing repository; ensure no nested metadata is
created automatically. Existing Git metadata must remain unchanged.

## Evidence to Save

Record platform/Python/Git versions, commands and exit codes, state revisions and
reservation counts, fixture checksums, sanitized structured responses and final
Git status. For deterministic tests, assert both authority decisions and absence of
unapproved effects. Passing snapshots alone are insufficient.

## Optional Real Adapter Check

After separate user authorization, show the exact Codex executable, model, effort,
restriction configuration, source scope, timeout and one-call allowance. Invoke one
planning request and validate its structured result and observed capabilities.
Do not call Antigravity for this feature. This validates a real adapter path, not
all model behaviour or every supported platform.

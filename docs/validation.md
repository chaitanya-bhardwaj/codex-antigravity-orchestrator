# Validation Checkpoint

## Antigravity Installation Diagnostic, 2026-11-19

Native Windows/Python 3.14: 10 diagnostic tests and 13 existing capability tests
passed. A freshly built wheel installed without optional dependencies; isolated
Python (-I -S) outside the checkout imported the diagnostic and verified redacted
missing-CLI output/exit 3. The first sandboxed wheel build hit cache access errors;
the native offline build/install with a workspace cache succeeded.

Installed agy 1.5.9 returned version/help with native process cleanup. All nine
inspected options were present. The report still marks effective tool restrictions,
customization isolation and credential-free inference routing unverified. No prompt,
login or account-backed model invocation occurred. This is not a passed T031 gate
or a working build/review demonstration; spec005 remains 6/32 complete.

## Build Foundation: Native Matrix, 2026-11-15

Commit 9e6a9d9 passed all four Windows/Linux Python 3.11/3.13 jobs in
[run 43684833965](https://github.com/chaitanya-bhardwaj/codex-antigravity-orchestrator/actions/runs/43684833965),
including their isolated installed-wheel workspace checks. This confirms the
exercised preparation/ownership foundation and Windows cleanup regression fix.
It does not prove actual general project building, live Antigravity controls,
expanded project-building MCP or package registry publication. Spec005 remains
6/32 tasks complete with partial T007. The later scope update changed docs only;
these results belong to that implementation commit, not a new runtime test run.

## MCP Bootstrap: Native Windows, 2026-11-11

Verified with native Windows 10.0.26300, Python 3.14.0 and the official MCP Python
SDK 2.3.0. Full suite: **55 tests, 54 passed, one POSIX-only test skipped**.
No live Codex or Antigravity inference was used. Private logs stay outside Git.

- `python -B -m unittest discover -s tests -v`: legacy and MCP tests passed.
- Real stdio SDK client: discovery, consent-bound launch, simultaneous duplicate
  starts, lost-response replay, responsive status/report, strict inputs and pagination.
- Native subprocess checks: explicit cancel and normal client EOF prevented delayed
  descendants from writing markers. No blanket guarantee for abrupt host kills.
- Manager regressions: pre/post-persistence request cancellation, normal completion
  races, cleanup timeout ownership, corrupt manifests, stale inputs, restart without
  replay, immutable Unicode report snapshots, four-version quota and size bounds.
- `python -B tests/codex_mcp_smoke.py`: Codex app-server
  **0.167.0-alpha.3.2** discovered all six tools and called list/prepare/start/status/
  report/cancel on the simulated demo. Catalog finished with its blocked task
  preserved. Zero inference turns. Normal Codex configuration remained untouched.
- The first host smoke reached the successful tool journey but failed temporary
  directory cleanup because a Codex plugin-setup child retained a file. The harness
  now contains its entire host process tree; the rerun exited cleanly.
- A standard `pip wheel --no-deps --no-build-isolation` build succeeded.
  `python -B -S -m duet --help` succeeded with site packages disabled, confirming
  the legacy entry point does not require the optional SDK.
- The imported CRLF assertion was corrected to match native line endings without
  changing raw evidence bytes. A Windows virtual-environment subprocess escape
  was repaired by gating with the native underlying interpreter before Job assignment.

The GitHub Actions matrix installs the optional MCP extra on native Windows
and Linux, Python 3.11/3.13. All four jobs passed at implementation commit aa9cdd8:
[native matrix run](https://github.com/chaitanya-bhardwaj/codex-antigravity-orchestrator/actions/runs/43070609775).
Each ran 55 tests: 54 passed and one platform-specific test skipped. Linux skipped
the Windows Job Object test; Windows skipped the POSIX process-group test.
This establishes the fake-agent MCP journeys on both native targets. The normal desktop chat UI,
live Windows CLI authentication and Windows compiler setup are still unverified.

### Bootstrap Success Criteria Review

| Criterion | Evidence and remaining limits |
| --- | --- |
| SC-001 complete simulated journey | Native Windows real stdio and installed Codex host passed |
| SC-002 single launch on replay/competition | Manager and simultaneous real stdio starts passed |
| SC-003 responsive control during work | Delayed native subprocess status/report/cancel passed |
| SC-004 descendant cleanup | Native Windows cancel and EOF marker tests passed |
| SC-005 known scope only | Alias/run traversal, extra fields and strict JSON types rejected |
| SC-006 honest blocked outcomes | Demo catalog finished while retaining its blocked task |
| SC-007 native Windows and Linux | All four native Windows/Linux Python 3.11/3.13 CI jobs passed |
| SC-008 no unconfirmed/control-only model calls | Inert preparation checks and zero-live-model fixture/host journeys passed |

Bootstrap implementation and its eight success criteria have verification evidence
within the recorded fixture/host scope. Live-agent behavior and broader production
reliability are separate claims and are not established by this checkpoint.

## Historical Prototype Checkpoint

Recorded on 2026-10-24. No GitHub repository, commits, pushes, public posts or overnight run
were created during setup.

## Verified Here

- Linux host Python 3.14.8: 33 offline tests discovered, 32 passed, 1 native-Windows-only test skipped.
- Existing Pixi Python 3.12 on the host: the same 32 passed, 1 skipped. A real inherited-pipe completion
  bug was found in this extra-version check and fixed using `SubprocessProtocol.process_exited`.
- Offline end-to-end fixture uses real child processes and fake CLI responses, no model services:
  failing check, Antigravity read request, independent Codex review, automatic next task,
  successful check, consolidated report, resume with no repeated calls.
- Offline checks also cover path traversal/Windows device paths, symlinks, invalid agent
  responses, output bounds, timeouts, cancellation, inherited pipes, locks, budgets, corrupt
  checkpoints, incomplete attempts, privacy/search opt-out and fresh candidate confirmation.
- Two supervised live adapter trials succeeded with `gpt-6.1-sol` at medium effort and
  `gemini-3.8-flash-high` at high effort. Total live calls: two to each model. The second trial
  used Antigravity plan mode without the flag that would disable it. These were no-tools
  protocol smoke tests, not discovery campaigns. The final subprocess-protocol refactor was
  subsequently checked with offline CLI doubles, not additional paid calls.
- Real Pixi/bubblewrap fixture: reference and LFortran CMake build/test passed; standalone
  isolation probe passed in GFortran and LFortran normal/fast/f23 modes. The fixture checked
  that a host-home path was not visible and a sentinel environment variable was not inherited.
- Real datetime-fortran package: both CTest targets passed with GFortran and LFortran under UTC.
  This was also rerun after separating compiler source directories during review. No new compiler issue was claimed.
- Review regressions demonstrated and repaired cached explicit reruns, stale passing evidence,
  tracked build-directory snapshot rejection, compiler module contamination, omitted error
  diagnostics in failure signatures, and malformed task-checkpoint handling. Case-insensitive
  duplicate probe filenames are also rejected.

The desktop restricted execution environment produced timeouts in two Python 3.12 descendant
cleanup tests. Both passed immediately with the same code and interpreter outside that sandbox,
and the entire host suite passed. The precise sandbox interaction is not established; running
the orchestrator inside that execution sandbox is not validated. No timeouts were increased,
checks disabled, or polling introduced to obtain the host results.

The compiler used for the Linux package checks was LFortran 0.67.0-842-geb9e29ee0c,
LLVM 11.1.0, from the pre-existing Pixi llvm11 build. Reference GFortran was 15.3.0.
Package source was snapshotted from the local tracked checkout; machine paths and raw evidence
stay in ignored local run directories, not in shared example configuration.

## Not Verified

At this historical checkpoint, native Windows execution, Windows CLI authentication, Job Object behaviour, Windows source
junction/reparse handling, compiler/CMake layout, CI on GitHub, overnight reliability,
adversarial repository isolation, aggregate disk quotas and discovery yield are not established.
The prepared Windows/Linux GitHub Actions matrix has not run yet. Read
[the Windows handoff prompt](windows-handoff.md) before claiming native Windows support.

Linux CMake/Ninja with the selected older CMake did not recognize this LFortran build correctly.
The validated Linux recipe uses its default Makefiles generator. The Windows Ninja recipe is
provisional and must not force a false compiler ID or count configure failures as compiler bugs.

The coordinator's lack of public-posting actions is not a hardened guarantee about authenticated
model CLIs. Their no-tools/read-only/plan settings are not OS-level isolation. Use only trusted
projects and appropriately constrained accounts until that boundary is strengthened.

## Recheck Commands

Run from this repository root, saving logs:

```bash
python3 -B -m unittest discover -s tests -v > tests.log 2>&1
PYTHONPATH="$PWD" pixi run --manifest-path "$LFORTRAN_ROOT/pixi.toml" -e llvm11 python -B -m unittest discover -s "$PWD/tests" -v > tests-python312.log 2>&1
PYTHONPATH="$PWD" python3 -B tests/sandbox_smoke.py /path/to/new/private/sandbox-run > sandbox.log 2>&1
PYTHONPATH="$PWD" python3 -B tests/package_smoke.py config.example.json /path/to/new/private/package-run > package.log 2>&1
```

Set `LFORTRAN_ROOT` and `PACKAGE_ROOT` first. Real sandbox checks require Linux namespace
access, and their run directories must be fresh or have exactly matching saved identities.
`tests/live_agents.py` makes real model calls and is deliberately not part of offline tests.
Do not rerun it without a new authorized call budget.

## Planning-State Prototype Checkpoint

Native Windows Python 3.14.0: 83 tests discovered, 82 passed, one POSIX-only skip.
The 28 new planning tests use injected deterministic leads and temporary projects.
All legacy and investigation MCP tests remained passing. No real model calls were made.

The prototype supports local draft/settings persistence, consent, plan validation,
questions/revisions, exact approval, safe explicit Git initialization, attempt
accounting/recovery and handoff export. The disposable planning demo is explicitly
simulated. Live Codex planning is disabled before reservation with
capability_unavailable; spec001 T014 remains unfinished. See the
[planning verification record](../specs/001-project-planning/analysis.md).

A wheel built with standard pip/setuptools was installed in a fresh environment
without MCP or Spec Kit. Embedded prompt/license loading succeeded. The optional
MCP dependency remains optional. The updated feature still needs its own native
Windows/Linux CI run; prior MCP-only CI is not evidence for planning behavior.

The first planning CI run passed on Linux but rejected equivalent Windows temporary
path spellings during explicit Git-init confirmation. The check now resolves the
confirmed absolute path before comparing it to the saved project scope, preserving
the same-directory boundary. The regression test supplies an equivalent alternative
spelling; a genuinely different location remains rejected. Native rerun is required.

## Codex Planning Adapter Checkpoint

The earlier planning-state native matrix subsequently passed all four jobs with
83 tests each (one platform-specific skip):
https://github.com/chaitanya-bhardwaj/codex-antigravity-orchestrator/actions/runs/43079207091

The new adapter passed 95 local tests on native Windows Python 3.14.0, with one
POSIX-only skip. Installed Codex CLI 0.167.0-alpha.4.1 separately passed the guarded
localhost-provider smoke check: one fixture request, zero advertised tools, zero
live inference. Two hostile-provider cases attempted exec_command and shell_command;
the CLI rejected both as unknown/unsupported tools without executing their commands.
Native adapter CI subsequently passed all four Windows/Linux Python 3.11/3.13
jobs (95 tests per job, one platform-specific skip):
https://github.com/chaitanya-bhardwaj/codex-antigravity-orchestrator/actions/runs/43175642397

The adapter preserves the selected model/effort, checks capabilities before call
reservation, rechecks state afterward, binds command identity, validates bounded
JSONL/final plans, and records available usage. Python fake-CLI tests prove failure,
recovery and call-accounting behavior without live accounts. The live-trial script
refuses to run without explicit one-call authorization and is excluded from tests.

The first factory smoke command was rejected by automatic approval review because
its localhost-only routing was not visible in the command. Static inspection plus
an explicit guarded script established the local route before the accepted rerun.
No rejected command was executed. The adapter itself now checks preflight routing
before starting the CLI. A built-in-provider override rejected by strict Codex config
was removed; the normal provider is selected without redefining it.

### Authorized live planning trial, 2026-11-12

One Codex planning invocation using gpt-6.1-sol at low effort returned a valid,
saved plan for a generated Python greeting example. The result stopped at
awaiting_approval. Original sample source stayed unchanged; no builder was called
and no build plan was approved. The 90-second deadline was not reached.

Reported usage: 12,565 input tokens, 668 output tokens, 13,233 total tokens, and
18.822 seconds for the agent invocation. This verifies the Windows live-account
planning path for this example, not project-building ability, live Linux behavior
or token savings. Raw account evidence and generated trial data remain private.


## Execution Contracts Checkpoint (spec003)

Native Windows Python 3.14: full offline suite ran 125 tests, 124 passed and one
POSIX-only skip. The 30 execution tests include fresh preparation, schema upgrade,
permission matrices, JSON CLI, shared usage, cancellation, lost writes, exact-result
fixture reviews, threshold decisions, uncertain retries and stale/conflicting evidence.
A snapshot-size regression also verifies the exact written Unicode encoding/indentation bound.
Separate native processes competed for the last Codex call across planning/execution
and across two runs; only one reservation succeeded in each scenario.

The installed wheel passed its complete offline demo and CLI help with site packages
disabled, without MCP or Spec Kit and without importing repository source. The first
installed demo in the synced workspace stopped at Windows os.replace with access
denied. Its partial output was preserved. A fresh demo in native temporary storage
passed. This is filesystem-specific evidence, not proof of the exact locking cause;
synced/multi-host storage is not a supported concurrent-state boundary. No automatic
retry or allowance refund was introduced to mask the error.

No real agent processes, builder workspaces, accepted Git commits, independent
supervisor, parallel scheduler or project-building completion are established by
these fixture results. Real executor registration remains unavailable. Existing
investigation and planning regression tests passed. Native CI for this execution
checkpoint remains pending until its committed revision is tested.


Execution matrix run 43194169082 passed all four native Windows/Linux Python
3.11/3.13 jobs, each with 125 tests and one platform-specific skip:
https://github.com/chaitanya-bhardwaj/codex-antigravity-orchestrator/actions/runs/43194169082

A final scope review added a common-store guard rejecting sessions moved into
project inputs (or containing those inputs) after their original creation. The
regression preserves the copied snapshot and original source and prevents schema
upgrade there. Final native verification of that guard is tracked separately.

The final scope-guard local Windows suite passed: 126 tests, 125 passed and one
POSIX-only skip. No live model calls were made.


Final spec003 verification:commit519dca9 passed native matrix43195052862 on all
four Windows/Linux Python3.11/3.13 jobs. Each ran126 tests with one platform skip.
https://github.com/chaitanya-bhardwaj/codex-antigravity-orchestrator/actions/runs/43195052862
All34 execution-contract tasks are complete for their fixture-only scope. Earlier
pending statements above record intermediate checkpoints. This final result adds no
claim of real builders, full OS isolation, project correctness or token savings.

## Spec004 foundation checkpoint, 2026-11-13

The first workspace checkpoint adds schema-3 backup/upgrade and validation, raw
selected-file and pure-approval helpers, repository receipt/root ownership primitives,
task exclusion and controlled read-only main-repository inspection. Public workspace
lifecycle controls and all Git mutation forms remain unavailable at this checkpoint.
Tasks T001-T004 are complete; subsequent foundation and lifecycle tasks remain open.

Native Windows, Python 3.14, project virtual environment: 140 tests ran, 139 passed,
one POSIX-only test skipped. The 14 workspace tests use disposable actual Git
repositories and a fixed separate-process contender. They cover backup failure and
conflict, preservation of approvals/usage through later execution preparation,
receipt exclusion after native lock release, terminal history protection, copied
root/unknown-entry refusal, bidirectional task exclusion and initial controlled Git
inspection against unsafe configuration. No live agent or remote repository operation
is part of these tests. Full hostile-profile, interruption and Linux evidence remain
pending; passing this foundation does not complete FR-018 or SC-006.

An earlier system-interpreter run had four MCP import errors from an incompatible
installed MCP package. The existing project environment has pinned MCP 2.3.0; the
full rerun above passed there. No dependency or regression test was weakened to
accommodate the unrelated system installation.

### Native runner follow-up

The shared runner now has opt-in stopped-process evidence and binary stdin. Existing
callers keep their previous defaults. Binary input is bounded at 8 MiB and crosses
the Windows pre-launch gate without UTF-8 conversion; legacy text payloads retain
their 1 MB envelope. A successful opted-in call checks zero active processes in its
still-owned Windows Job, or absence of its owned POSIX process group after cleanup.
An unavailable/nonempty proof is a failure, not a successful stopped receipt. No
proof survives owner loss automatically; durable workspace recovery still needs its
own saved trusted evidence and must remain blocked when evidence is missing.

Four new tests cover a byte-exact payload larger than 1 MiB, prelaunch input-bound
refusal, a forced nonempty Windows Job and timeout without a success receipt.
Native Windows Python 3.14: the full suite ran 144 tests, 143 passed and one POSIX
test skipped; all 18 workspace/runner tests passed in a separate targeted run.

The first foundation CI run 43411469594 passed both Linux jobs but failed both
Windows jobs because fixture roots used an 8.3 temporary-path alias rather than
the canonical paths required by ownership. Fixtures now resolve their temporary
root before passing it to Duet; production identity checks were not weakened.
The corrected native matrix result will be recorded after its run finishes.

The Windows proof uses the documented Job accounting in
[Microsoft's Job Objects reference](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects).
This is process cleanup evidence, not an OS sandbox or permission to run a builder.

The follow-up commit 377ce00 passed native run 43412073859 in all four Python
3.11/3.13 Windows/Linux jobs. Each ran 144 tests: Windows had 143 passes and one
POSIX-only skip; Linux had 142 passes and two Windows-only skips. Git versions were
2.56.0.windows.4 on Windows, 2.56.0 on Linux 3.11 and 2.56.1 on Linux 3.13.
https://github.com/chaitanya-bhardwaj/codex-antigravity-orchestrator/actions/runs/43412073859

### Journaled Git-write checkpoint

WorkspaceJournal now persists session intent before the shared repository receipt,
marks each command before launch, saves native cleanup evidence and attaches a
verified session result before finalizing the repository receipt. Missing receipts,
cross-store disagreement, missing/changed evidence and uncertain process outcomes
block subsequent effects. No timeout/PID-based takeover or external Git retry exists.
Current authority/profile and active-agent exclusion are rechecked before each write.

An internal typed writer registers a locked no-checkout task worktree, seeds only
its index and materializes the exact pinned bytes. Native tests compare original
files/index/starting HEAD, exclude original untracked/ignored content, verify owned
registration/ref/lock reason, trap executable checkout/reference hooks and confirm
unchanged usage. Additional cases cover parent loss with a possibly live fixture
child, a missing originating session, terminal-session/pending-receipt save loss,
policy/base conflicts, binary blobs, unsafe repository states and snapshot quotas.

Local native Windows Python 3.14: full suite 153 tests, 152 passed and one POSIX-only
skip. A final targeted run passed all 27 workspace/runner tests, including cleanup
artifact tampering and cross-store phase agreement. Public workspace commands,
complete Git capability/profile coverage, candidate capture, full reconciliation,
cleanup and the final installed/native journey remain unimplemented or unverified.
This is internal foundation evidence, not completion of 004 or a real builder run.

Commit 5eee0d7 passed native run 43431865459 in all four Windows/Linux Python
3.11/3.13 jobs, each running 153 tests. Windows had one POSIX-only skip; Linux had
two Windows-only skips. This includes actual journaled worktree materialization
with executable hook traps, cross-process exclusion and cleanup-artifact integrity.
https://github.com/chaitanya-bhardwaj/codex-antigravity-orchestrator/actions/runs/43431865459

A follow-up strict-state review added checks for saved Git executable/configuration
identities and profile version, immutable mutation-to-workspace/task/repository
associations, candidate-to-capture association, distinct evidence IDs and lifecycle
ownership. A pure structural test accepts a valid creating record and rejects
tampered fields; it does not claim that a JSON record proves native ownership.
The follow-up full local Windows suite passed: 154 tests, 153 passes and one
POSIX-only skip. Candidate association checks remain structural until the candidate
story supplies its end-to-end implementation evidence.

## Spec004 creation controls checkpoint, 2026-11-14

The prior identity fix ce874fd passed run 43433362128 in all four native Windows/Linux
Python 3.11/3.13 jobs: 154 tests per job, one POSIX-only skip on Windows and two
Windows-only skips on Linux.
https://github.com/chaitanya-bhardwaj/codex-antigravity-orchestrator/actions/runs/43433362128

WorkspaceService and python -m duet.workspaces now expose show, preview-create and
create. Preview binds the current approved run, supported committed base, canonical
source/repository/root identities, allowed paths, derived task ref/location, permissions
and exact copy/metadata effects. It creates no repository coordinator or root data and
does not change the session snapshot. Creation holds repository/root/workspace owners
through terminal attachment, with the documented intent-before-first-root exception.
It saves versioned slot proofs and creating/ready records in schema 3. The interface
remains version 1, and no command launches an agent or accepts/integrates work.

Native Windows Python 3.14.0, Git 2.50.1.windows.1: final full suite ran 168 tests,
167 passed and one POSIX-only test skipped. Cases include two independent task copies,
byte/index/branch and untracked/ignored sentinel preservation, exact replay even when
another request wins the repository lock, denied/stale/dirty/dependent/occupied scopes,
untracked selected inputs, cross-repository root initialization contention, wrong
headers, orphan slots, moved/copied roots and retained partial work. Separate-process
CLI tests verify structured errors, strict input, current version and saved status.
Directory replacement, redirected worktree common-directory configuration and an
unexpected pre-materialization task index are refused without overwriting that data.
Failed initial snapshot saves leave source and work-root content untouched.

A wheel built from this code was installed into a fresh private directory with
--no-index --no-deps. With Python site-packages disabled, an offline installed-package
journey planned/approved a deterministic fixture, prepared execution, previewed and
created a real worktree, then read it through a separate installed CLI process. MCP
was unavailable, Spec Kit was not installed there, the original index/sentinel and
usage counters were preserved, and live agent calls were zero. This is creation
packaging proof, not the complete future workspace/candidate demo.

T011-T016 cover this first story. T006/T007/T009 retain remaining operation-specific
profile/command/ownership coverage; T017 onward and final integrated verification
remain open. Capture, live diff inspection, reconciliation, removal, real builders,
accepted commits and expanded MCP are not available in this checkpoint. Native CI
for this new creation slice is recorded after its actual run; passing earlier native
foundations does not substitute for that evidence or complete spec004.

The creation commit f46803d subsequently passed all four native Windows/Linux
Python 3.11/3.13 jobs in
[run 43577271009](https://github.com/chaitanya-bhardwaj/codex-antigravity-orchestrator/actions/runs/43577271009).

## Spec004 candidate capture checkpoint, 2026-11-14

The workspace CLI adds inspect, preview-capture and capture. Inspection compares
bounded raw files with both the latest recorded parent and original base, checks
the real registration/index/slot/root provenance and labels binary or incomplete
inventories. Stale source authority does not prevent read-only task inspection.
Capture binds current permissions, scope, content, parent, index and fixed Duet
attribution. Private bytes/index produce an exact one-parent unreviewed candidate;
the expected commit is saved before commit-tree and expected-old task-ref publication.
An exclusive native index.lock prevents overwriting cooperative external staging.
Prior candidates remain immutable; no-change and completed replay create no commit.

Offline tests cover text/binary additions and edits, scoped deletions, exact parent
chaining, fixed attribution, no change, replay, staged/out-of-scope/private/ignored/
oversized data, changed confirmation/slot/ref, post-publication interruption and
external staging. Source files/index/starting HEAD and usage remain unchanged.
Reopened capture rejects a copied replacement of the original Git directory by
comparing its native identity with the durable creation intent.
Simulated execution explicitly refuses real workspace tasks before reserving calls.
The first expanded run found a test that edited settings without invalidating the
old approval. Snapshot validation correctly rejected it. The corrected test uses
configure and plan approval, and its isolated rerun passed.

A wheel built and installed offline into a fresh private directory passed an
actual-file workspace/candidate journey with site-packages disabled, MCP unavailable
and no runtime Spec Kit. Separate CLI status, original index/source/sentinel and
agent usage were preserved. Live agent calls were zero.

The native Windows Python 3.14 full suite passed: 176 tests, 175 passes and one
POSIX-only skip (519.6 seconds). The final copied-directory refusal regression
also passed after the persistent identity check was added. The final reviewed wheel
passed the installed journey above. All 69 relative links in changed Markdown files
resolved. CI's overall job allowance is now 15 minutes for the expanded native suite;
per-command and per-operation Git deadlines are unchanged.

Native CI results for this milestone are recorded after actual completion.
Reconciliation, removal and the full installed demo remain
pending; this checkpoint does not complete spec004 or implement a real builder.

The capture commit 6911cc6 passed
[native run 43580960246](https://github.com/chaitanya-bhardwaj/codex-antigravity-orchestrator/actions/runs/43580960246).
All four jobs ran 176 tests: Windows Python 3.11/3.13 had 175 passes and one
POSIX-only skip; Linux Python 3.11/3.13 had 174 passes and two Windows-only skips.

## Spec004 recovery checkpoint, 2026-11-14

WorkspaceService adds reconcile, with its own operation ID, replayable outcome and
structured classification. It acquires repository/root/workspace owners, verifies
the immutable private intent and originating session, and checks matching native
cleanup evidence before attaching a proven outcome. Raw candidate commit headers,
parent/tree/attribution and changed blob bytes are verified through controlled
read-only Git. No recovery path launches a Git write or agent, repairs an index,
deletes partial files or renews stale execution authority.

Initial targeted runs passed six recovery tests, then nine expanded cases, plus
the two CLI cases. These cover stale-source recovery, completed creation/capture,
unpublished objects retained as a failed operation, incomplete index sync, missing
receipts/evidence, no-change metadata save gaps, immutable newer candidates, replay,
conflicting request IDs and terminal-session/pending-repository splits. Native lock
contention and moved-origin exclusion retain shared uncertainty. The final full
suite also includes partial registration and session-only saved cleanup proof.

Missing, mismatched or incomplete proof returns reconciled=false and retains the
original exclusion and files. show identifies pending repository token, session,
operation and process-proof availability without reading foreign source contents.
An identical reconciliation response is historical; after another metadata save
failure, show and a new reconciliation request establish current marker status.
Worktrees still provide file separation rather than OS isolation.

Native Windows Python 3.14: the full suite passed 187 tests, with 186 passes and
one POSIX-only skip (798.3 seconds). The final two targeted interruption/history
checks passed separately. A wheel installed offline with no optional dependencies
passed an actual interrupted-capture/reconciliation journey with site-packages
disabled: MCP unavailable, no runtime Spec Kit, exact unreviewed candidate restored,
separate CLI status, preserved source/index/usage and zero live agent calls.
All 76 relative links in changed Markdown resolved. The overall CI job allowance
is now 20 minutes for the expanded Windows failure suite; Git's individual 30-second
and operation-wide 120-second deadlines remain unchanged.

Native-matrix results are recorded after completion. Safe removal, the complete
demo and final spec004 coverage remain pending.

The recovery commit 39139d8 passed
[native run 43584183441](https://github.com/chaitanya-bhardwaj/codex-antigravity-orchestrator/actions/runs/43584183441).
Each of the four jobs ran 187 tests: Windows had 186 passes and one POSIX-only skip;
Linux had 185 passes and two Windows-only skips. Git was 2.56.0.windows.4 on Windows
and 2.56.1 on both Linux jobs. No live agents were used.

## Spec004 clean teardown checkpoint, 2026-11-14

preview-remove/remove require exact concrete-resource confirmation and current
read/delete permission without renewing stale build authority. Normal no-force Git
removal targets only the owned clean working copy. Branches, candidates and root-side
tombstones are retained. Partial unlock/removal stays uncertain; proven complete
absence may be attached by reconciliation without another Git write.

Six targeted native Windows tests passed, covering retained candidate/ref/history,
source/index/sentinel preservation, dirty/staged/ignored/untracked refusal, changed
ownership/confirmation, uncertain capture exclusion, stale/cancelled task cleanup
under current delete settings, partial unlock and post-removal save loss. The two
CLI cases passed the complete create/capture/reconcile/remove/removed-inspection and
replay journey. Removed inspection reports live_working_copy=false, not a live clean
diff. No agents were called. Native full-suite results follow actual CI completion.

The cleanup commit e18b685 passed
[native run 43585488266](https://github.com/chaitanya-bhardwaj/codex-antigravity-orchestrator/actions/runs/43585488266).
Every job ran 193 tests: Windows had 192 passes and one POSIX-only skip; Linux had
191 passes and two Windows-only skips. Git was 2.56.0.windows.4 on Windows and
2.56.1 on Linux. Windows suite durations were 953.3/854.7 seconds; the final expanded
matrix allowance is 25 minutes, retaining the same per-Git safety deadlines.

## Spec004 final implementation and distribution checks, 2026-11-14

The fresh-destination demo creates a fixed committed source, approved simulated plan,
two independent real workspaces, an exact unreviewed candidate and a removed clean
second copy. It reports preserved original files/index/refs, retained task refs,
candidate run/task/base/tree/content identity, separate simulated reservations and
zero actual agent calls. Existing/partial/relative destinations and extra settings,
session or version arguments are refused; no old output is resumed or erased.

Final native Windows targets passed: two demo cases, four capability cases, the
additional controlled-inspector fixture, and the final attribute-control probe.
SHA-256 capture/removal and binary bytes were verified. A real 5,001-file base is
refused. Additional cases reject bare, linked, shallow, gitlink, conflicted, skip-flag,
partial/promisor, sparse, custom and unsupported-extension repositories. Native Git
reports system attributes disabled and the owned global file selected; an enabled
counter-probe and configured executable diff trap verify those controls. The first
capability run exposed test-fixture config contamination and stat-only Git diff noise;
the corrected fixtures restore their own config directly and compare actual raw bytes.

An optional trusted synchronous inspector now lets fixture planning/execution reuse
the same controlled profile, including async planning through a dedicated I/O worker.
Existing defaults are unchanged: all 29 planning and 28 execution regressions passed.
Old Git/source-inspection helpers are trapped in the new injected-inspector test.

A standalone wheel was built/installed without dependencies. Isolated Python with
site-packages disabled ran help and the complete actual-Git demo with MCP unavailable,
no runtime Spec Kit requirement, exact unreviewed content and preserved originals.
The reproducible checker is tests/verify_workspace_distribution.py; each native CI
job now builds and installs the wheel and runs this checker with -I -S after its suite.
Final discovery contains 200 tests. The final native matrix and FR/SC handoff review
remain pending until their actual results are recorded.

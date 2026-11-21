# Validation Guide: Build, Review and Correct a Task

Status: proposed validation scenarios. The build CLI is not implemented; do not
present the commands below as currently available or as completed evidence.

Release scope: package and local MCP server, no app/frontend. Required builder
capability research comes before further dependent implementation; it must not
invoke a model account without separate approval. See the
[release gates](../../docs/delivery-roadmap.md). This scope update does not run a demo.

Implemented foundation only: schema-4 storage envelope/migration and the shared
planning/fixture/build-step ledger (T001-T003). Prepared loop/effect records and
their repository ownership journal are implemented internally; agent steps,
proposals, check results, reviews and acceptances still reject populated maps.
The storage targeted check is
`python -B -m unittest discover -s tests -p test_build_state.py -v` from the checkout;
no build CLI/demo or live-agent capability is available yet. T004 also implements
the closed registry and credential-free Codex protocol probe; its offline tests
run with `python -B -m unittest discover -s tests -p test_build_adapters.py -v`.
This does not enable a live reviewer or verified Antigravity builder.
Preparation/ownership regression checks run with
`python -B -m unittest discover -s tests -p 'test_build_*.py' -v`.
These use disposable repositories and deterministic processes; no account calls.

## Prerequisites and execution policies

### Installation inspection available now

With the trusted Antigravity CLI on PATH, run:

```text
python -B -m duet.builds.diagnostics
```

This checks only CLI version/help in temporary scratch storage. It sends no prompt,
does not log in, and does not change project/session/account settings. Its JSON
reports observed options separately from unverified restrictions. Exit 3 is expected:
there is no verified build adapter, even if all inspected flags are available.
Missing agy is a setup blocker; reopen a terminal if an installation changed PATH.
This is not the proposed build CLI/demo or a live capability probe. On native Windows
agy 1.5.9, version/help succeeded; effective tool/customization controls remain unverified.

A separately approved 2026-11-22 empty-input startup echoed a custom agent and
reported 60 catalog entries despite tools: []. This does not establish the actual
model tool set; the zero-tools profile remains unverified. See research.md. There is no automatic startup/model test in
this diagnostic. The approval for that one startup invocation is consumed; do not
repeat it as an ordinary offline installation check.

### Execution requirements

Python >=3.11, supported native Git, a local disposable output parent and no model
account for the offline suite/demo. Required adapters must verify their effective
controls before any live call. The offline suite requires no Antigravity login,
installation or provider invocation. An installed CLI alone does not prove its
effective controls or enable live dispatch.

Static profiles parse files without importing project code. Project-code tests need
separately explained trusted-host consent or a verified required-isolation runner.
Worktrees, fixed argv, process groups/Jobs and Python -I/-S are not host sandboxes.
Refuse unsupported required isolation. Demo executes only its fixed harmless sample.

## Offline checks after implementation

From the repository root, use its development Python environment:

```powershell
.venv/Scripts/python.exe -B -m unittest discover -s tests -p 'test_build_*.py' -v
.venv/Scripts/python.exe -B -m unittest discover -s tests -v
.venv/Scripts/python.exe -B -m duet.builds --help
```

Targeted tests prove feature boundaries; the existing suite checks compatibility.
Native Windows and Linux runs are separate proofs. Long native Windows process
tests must have sufficient CI job time without increasing runtime safety deadlines.

Create a JSON input file with only operation_id and a fresh absolute destination
under a disposable local parent. Use forward slashes in Windows JSON paths.

```json
{"operation_id":"sample-build-005","destination":"<fresh absolute output path>"}
```

```powershell
.venv/Scripts/python.exe -B -m duet.builds demo --input <input-file.json>
```

Expected: real sample edit, captured defective candidate, specific rejection,
corrected second candidate, observed checks and exact acceptance receipt.
simulated_agents=true, actual_agent_calls=0, project_execution_complete=false,
unchanged source/index, preserved history and fixture-accounted usage. An existing
destination fails without replacement. Inspect saved results; do not delete failure
evidence or resume a partial demo into another target.

## Required validation matrix

| Journey | Required observation |
| --- | --- |
| Permitted build | Exact allowed bytes in owned copy; original source untouched |
| Denied/stale/capability/limit preflight | No reservation, launch or target mutation |
| Post-call permission request | Saved exact proposal, call charged, zero early effect |
| Full-batch invalid proposal | All validation precedes effects; no partial application |
| Mid-batch interruption | Proven partial state retained; no blind completion/rollback |
| Source/path replacement | Conflict preserves observed user work under cooperative-host assumptions |
| Check policy | Unsupported isolation refused; truthful trusted-host consent bound |
| Check changes content/leaves children | No valid passing evidence or acceptance |
| Review planted defect | Builder pass assertion cannot bypass reviewer rejection |
| Correction | New retained revision, fixes/history preserved, new accounted steps |
| Incomplete/old review | Exact candidate/evidence/criteria mismatch blocks acceptance |
| Third rejection | Basic asks; all-approved requires matching lead evidence |
| Lost reply or owner | Reservation retained, zero automatic relaunch |
| Cross-session uncertainty | All workspace/build mutation interfaces block consistently |
| Independent task selection | Pending input does not block eligible independent task |
| Dependent task selection | Missing integrated base blocks despite accepted metadata |
| Existing fixtures/investigations | No behavior/model/effort regression |
| Schema migration/quota | Backups/counters retained, unknown/dangling records refused |

Install a built wheel without optional MCP dependencies and run help/demo from
outside the checkout under isolated Python, as in the workspace distribution proof.
Report simulated inference separately from real filesystem/Git/check behavior.

## Live verification is a separate gate

First verify a supported installed adapter offline using only a local fixture.
If the harness cannot enforce required controls, report capability_unavailable;
do not reserve a live call or weaken permissions. Help/schema docs are insufficient.

Any later live experiment requires fresh explicit approval naming disposable
target, model/effort for each role, allowed invocation counts, deadline, permitted
effects and execution-policy risks. Each follow-up inference is another invocation.
Stop at the approved boundary. A single successful example is a case study, not
proof of general correctness, lower cost or broad platform support. Feature 005
cannot be described as fully live-verified while this gate remains unproven.

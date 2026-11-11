# Prototype Audit and Reuse Assessment

Reviewed 2026-11-11. This is a source-grounded assessment of the imported prototype,
not a claim that future capabilities work. Source baseline is commit
1c75a9d3a0fdb55af54de9e17ed5235f60d76a37. Planning documents are local changes.

## Current Entry Point and Execution Flow

`python -m duet <config> --run-dir <directory>` calls coordinator.main, loads a
version-1 configuration, fingerprints the engine/platform/tools/sources, opens a
locked State, locks selected inputs and runs Coordinator under an overall deadline.
Each configured task runs baseline checks, investigator/reviewer rounds, bounded
actions and evidence-based finalization. A finally block writes morning.md.

The queue is an ordered catalog of independent investigations. It is not yet a
project task graph. A completed catalog can contain blocked investigations and
still end with the stop reason `catalog completed`. That meaning cannot stand in
for the future product's verified project-completion status.

## Reuse Matrix

| Existing component | What source implements | Reuse recommendation | Required evidence before expanding it |
| --- | --- | --- | --- |
| state.atomic_json | Temporary write, flush/fsync, replacement; directory fsync on POSIX | Retain atomic-write primitive | Crash and concurrent-writer tests for the chosen new ownership model |
| State and FileLock | One owner, validated phase data, immutable identity match | Retain locking/validation ideas; redesign project state schema | Explicit version handling; interrupted and concurrent transition verification |
| State.reserve | Persisted per-agent call count before launch | Retain reservation semantics | Atomic shared budget reservation across parallel workers |
| Agents.call | Request fingerprint, saved validated reply, refusal of uncertain paid retries | Retain evidence and deduplication concepts | Model/tool identity, revision and idempotent retry behaviour for new roles |
| run_process and Capture | Event-driven capture, time/output bounds, process-tree cleanup | Reuse through a defined execution interface | Native platform lifecycle checks and actual adapter compatibility |
| WindowsJob/windows_gate | Gate command start until containment assignment | Retain Windows containment path | Assignment failure, nested processes, abrupt supervisor exit and path cases |
| safe_path/source_files | Bounded tracked-source snapshots and unsafe-path rejection | Retain investigation path protections | New writable worktree paths, symlinks and permissions need their own design |
| Actions.execute | Bounded action types, committed evidence, result reuse | Preserve investigation behaviour | Explicit write-action authorization and partial-side-effect recovery |
| ChecksProfile/LFortranProfile | Domain-specific passing/candidate evidence rules | Preserve existing investigation profiles | Keep compiler-specific rules out of generic build success criteria |
| report | Consolidated local investigation summary | Retain local report availability | New run outcomes, usage completeness and requirement-level handoff |
| fake CLI and portable tests | Offline adapter/queue/resume examples | Extend as deterministic fixtures | Simulate writes, reviews, denial, approval, provider errors and task conflicts |

## Concrete Gaps and Design Consequences

### A1. Agent output describes investigation recommendations

Evidence: duet/agents.py SCHEMA and RULES. Fields include validity, issue_title and
issue_body; all fields are strings, and action_json is another serialized object.
RULES explicitly forbids tools, subagents, file changes, installation and commits.
The Antigravity invocation selects plan mode; Codex selects read-only operation.

Consequence: a build workflow needs versioned role-specific inputs and outputs,
capability checks, permitted tools, edits and review evidence. Changing only the
prompt would leave execution, permissions and state semantics undefined.

### A2. Queue and locks assume serial investigation

Evidence: Coordinator.run awaits task() within a for loop. run() locks every
selected project/toolchain for the complete run. State mutates one in-memory dict.

Consequence: calling the same State from concurrent processes risks lost updates.
Use one authoritative transition/budget owner or an equivalently transactional
model. Keep source locks from accidentally forbidding all workers in one project.
The current config `jobs` field supplies compiler build parallelism; it does not
represent concurrent agent workers.

### A3. Identity and resume deliberately reject changes

Evidence: State.__init__ rejects a different identity. coordinator.run identity
includes configuration, tool, engine, platform and source fingerprints.

Consequence: requirement edits, policy changes and evolving source cannot be
implemented by simply mutating the old checkpoint. Define project identity,
plan/settings revisions, accepted source revisions and per-attempt identities
separately. Specify legacy compatibility before introducing schema changes.

### A4. Approval records and permission presets do not exist

Evidence: config.load_config accepts only the existing profile/models/agents/limits/
tasks fields. Actions validates bounded investigation requests rather than editable
project operations. No user approval record appears in State.

Consequence: an action must be bound to effective permissions and the approved
revision at dispatch. Test commands can run code with side effects; a test label
cannot prove the operation only tests. Define actual execution boundaries and
harness enforcement. Do not claim arbitrary command permissions are enforceable
from a prompt alone.

### A5. Workspace copies cannot provide local branches and undo

Evidence: Actions.snapshot copies source files, Actions.checks creates fresh source
copies, and the coordinator has no commit/merge actions.

Consequence: retain source-copy semantics for investigations. Define task worktree
ownership, task/base/accepted revisions, user dirty-work handling, reviewed commit
identity, integration checks and undo protection for building. Approving one diff
must not authorize a different change introduced during integration.

### A6. No independent supervisor or MCP control surface

Evidence: duet/__main__.py invokes coordinator.main. Signals cancel that run.
The current files contain no MCP server or reconnectable supervisor interface.

Consequence: a chat-launched server cannot by itself guarantee work outlives chat
shutdown. Define the worker lifetime, local discovery, ownership and reconnection
protocol, including multiple chat clients and graceful/abrupt worker termination.
MCP disconnect and intentional user cancellation need distinct meanings.

### A7. Usage is incomplete and failures are not classified for recovery

Evidence: report explicitly says token totals are not aggregated. Agents.call
persists process metadata but returns a parsed role reply without normalized usage.
Nonzero CLI exits generally become StopRun with an exit and log path.

Consequence: normalize available usage and explicitly mark unavailable values.
Detect supported provider-limit/authentication outcomes using documented structured
signals; retain unknown failures as unknown. Never infer a reset time from an
arbitrary error string. Retries and fallback must reserve calls under policy.

### A8. Source context is bounded but reviews need retrieval

Evidence: compact_history truncates log/file content, file_catalog is limited to 80
entries, prompts are bounded and oversized history stops the run.

Consequence: retain bounded initial context and evidence files. Add deliberate
retrieval of relevant source/diffs/results and indicate omitted content. Measure
cost and review quality together. A small summary is not evidence that a reviewer
inspected the corresponding change.

### A9. Batch reviews and retry counts need distinct identities

Evidence: entry.rounds increments for investigator and reviewer calls alike;
rounds_per_package limits these combined turns.

Consequence: define builder attempts, rejected task attempts, batch review calls,
replans and infrastructure failures independently. The agreed three rejections
cannot be implemented by renaming rounds_per_package. A partially accepted batch
must preserve accepted work without relaunching it along with rejected tasks.

## Existing Test Evidence and Limits

Previously run native Windows Python 3.14 baseline: 33 tests, 31 passed, one failure,
one POSIX-only skip. The current audit did not rerun unchanged application tests.
Evidence log is local .spec-kit-cache/import-tests-native.log.

The failure at tests/test_duet.py ProcessTests.test_exit_event_and_pipes expects LF
strings from print(), while run_process decodes captured bytes without newline
normalization and Windows prints CRLF. Raw bytes are also hashed for evidence.
A blanket output-normalization change could alter investigation signatures. Decide
whether the test should use platform-correct expectations or a new documented text
contract before changing it. This is a focused portability task.

The CI matrix declares Ubuntu/Windows and Python 3.11/3.13. A local Python 3.14 run
is useful evidence but does not establish that entire matrix passed. Source review
alone does not establish abrupt-crash recovery or every containment scenario.

Existing tests cover schema/action validation, fingerprints and locking, deadlines,
output bounds, process cleanup, fake-agent queue/resume, stale evidence handling,
malformed checkpoints and latest-check precedence. They do not demonstrate the new
project-building, planning approval, parallel workspace integration or MCP features.

## Recommended First Technical Decisions

1. Specify planning and approval as a bounded user-facing feature.
2. Define typed project/attempt/approval/usage contracts before concurrent builders.
3. Keep a single authoritative state and budget owner as a candidate architecture.
4. Preserve investigation entry points while adding explicit build workflow routing.
5. Validate write-capable adapter permissions before allowing unattended builds.
6. Prove one build/review/integration path before increasing concurrent work.

Items 3 and 6 are implementation recommendations for review, not user-ratified
architecture choices or reductions of accepted parallel-builder scope.

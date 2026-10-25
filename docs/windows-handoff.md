# Prompt For Windows Codex

Use this prompt after cloning the private repository on the Windows machine:

```text
Continue native Windows validation of this Codex + Antigravity coordinator.

Work in the cloned repository. Implement and test any necessary portability fixes locally.
Do not stop at a plan. Finish all checks that available prerequisites allow, and report specific
blockers for the rest. No prior chat history is needed to execute this handoff.

Current baseline:
- The completed Linux review fixed explicit rerun caching, stale passing evidence, tracked
  snapshot files, compiler working-directory contamination, stderr comparison and malformed
  checkpoint handling. Preserve these fixes and the tests in tests/test_review.py.
- Latest Linux suite: 33 discovered, 32 passed, one Windows-only skip on Python 3.12 and 3.14.
  Two Python 3.12 descendant-cleanup tests failed inside the desktop execution sandbox but
  passed on the host. If this occurs on Windows, distinguish desktop restrictions from native
  host behavior. Do not weaken tests or increase deadlines just to make them pass.
- Saved runs are machine-specific evidence, not portable Windows resume state. Start fresh
  Windows run directories. Read docs/validation.md for scope and remaining limitations.

Initial commands (PowerShell, repository root):
  New-Item -ItemType Directory -Force runs/windows-validation | Out-Null
  python --version
  Get-Command python,git,pixi,codex,agy -ErrorAction SilentlyContinue | Select-Object Name,Source
  python -B -m unittest discover -s tests -v *> runs/windows-validation/offline-before.log
  $testExit = $LASTEXITCODE
  Get-Content runs/windows-validation/offline-before.log
  Write-Output "Offline exit: $testExit"

Python must be native Windows Python 3.11 or newer. Confirm with:
  python -c "import os,sys,platform; print(sys.executable); print(sys.version); print(os.name); print(platform.platform())"
Expected os.name: nt. If Python or Git is missing, report the prerequisite instead of silently
installing tools. Missing model CLIs must not prevent running the offline suite.

Requirements:
- Native Windows is mandatory. Do not use WSL/WSL2, a Linux VM, or a POSIX shell as a workaround
  for coordinator portability. Native Windows compiler toolchains are fine.
- Read AGENTS.md, README.md, duet/platform.py, duet/process.py, duet/windows_gate.py,
  duet/agents.py, duet/config.py, and tests before editing. Keep the shared core and project
  profiles on the same main branch; use a normal temporary feature branch for fixes.
- Linux offline tests, two live agent handoff trials, the Linux Pixi compiler fixture and a
  real datetime-fortran build/test passed before this handoff. Native Windows has NOT been
  tested. Do not repeat the live trials just to reconstruct context.
- Windows code already includes msvcrt file locks, atomic checkpoint handling, signal fallbacks,
  UTF-8 file I/O, executable checks and a Job Object process tree with a gated launcher. Review
  and validate it. Do not assume code presence or mocked tests prove Windows support.

Local verification:
1. Record Python, Windows and native CLI versions and paths. Do not read or print credential
   files. Run python -B -m unittest discover -s tests -v with output saved to a log.
2. Verify Job Object assignment on this machine, including nested-job restrictions. A setup
   failure must stop before the real child command starts. Never silently replace tree
   containment with killing only the immediate process.
3. Verify the offline fake-agent end-to-end test: failing task, investigation/read, independent
   review, automatic next task, passing check, report, and resume without extra agent calls.
4. Test stdout/stderr drainage, output caps, timeout/cancellation cleanup, descendants holding
   inherited pipes, abrupt parent exit, unicode paths and spaces, Windows traversal/alternate
   streams/device paths, source junctions/reparse points, invalid JSON, budgets, corrupt state,
   and recovery after an interrupted command. Add focused regressions for defects you find.
5. Verify command quoting without a shell. Native .exe or node.exe + fixed entry-script argv
   prefixes are supported. Do not interpolate model prompts into cmd.exe, PowerShell, .cmd or
   .bat. Long prompt/argv handling must fail clearly or use a documented stdin protocol.
6. Keep examples portable with environment variables and ignored *.local.json configuration.
   Never commit local paths, tokens, credentials, run logs, reports, or model conversation IDs.

Concrete test acceptance:
- Run the real subprocess tests natively. The POSIX fork-specific test may skip on Windows;
  the Windows Job Object test and portable descendant-cleanup test must actually run.
- Use harmless fixture descendants that write a marker after a delay. After timeout,
  cancellation, leader exit and abrupt coordinator exit, verify the descendant cannot write
  that marker. For abrupt exit, use a disposable outer test process, never kill the working
  Codex session. Test delays are allowed; production completion-status polling is not.
- Inject Job assignment failure and verify the supplied command never starts, using a marker.
- Test a temporary directory with spaces and non-ASCII characters. Pass prompt-like text
  containing quotes, ampersands and dollar signs through the fake CLI; assert exact receipt.
- Where Windows permissions prevent a junction/symlink test, record the precise skipped case
  and privilege requirement. Do not silently count it as passed.
- Reopen a completed fake-agent run and assert call counts do not increase. Verify malformed
  checkpoints remain intact and interrupted attempts do not trigger blind paid retries.
- Add regression tests for actual portability defects. Preserve process-event completion,
  Job containment, output bounds and global/per-task call budgets.

Agent integration:
- Defaults are Codex gpt-6.1-sol at medium effort and Antigravity gemini-3.8-flash-high at high
  effort, with no silent fallback. Both CLIs authenticate independently on Windows.
- After offline checks, ask the user before spending additional live model calls. A bounded
  one-call-per-agent no-tools round trip is sufficient to validate adapters initially.
  The previous Linux allowance is exhausted and does not authorize Windows calls. Complete
  offline work first, then show the exact selected executable prefixes, model names, efforts
  and proposed one-call-per-agent test for approval. Never silently choose another model.
- Do not call criu-agy. Do not inspect its implementation or make it a dependency.
- Agent completions trigger immediate subprocess-event handoffs. Do not introduce timers
  that poll task status, scheduled heartbeats, or repeated agent status prompts.

LFortran profile:
- Validate general project checks first. Then inspect the native Pixi llvm11 environment and
  profiles/lfortran.windows.example.json. The compiler, Python, GFortran, CMake, Ninja and
  runtime layout need real target-machine validation.
- Use only the selected Pixi environment for compiler work. Do not install global compiler
  dependencies or substitute a host compiler. If llvm11/native GFortran/CMake support is
  unavailable, report that profile-specific blocker without calling the shared core broken.
- Check actual LFortran --version/LLVM identity, not just a build-directory name. Do not force
  a fake CMake compiler ID, suppress failed checks, or report an infrastructure issue as a new
  compiler defect. Native LFortran CMake/Ninja support is not proven by the Linux Makefiles run.
- trusted-host execution is an explicit trust decision, not Windows filesystem/network
  isolation. Preserve that distinction in docs and reports. Do not weaken bubblewrap on Linux.

Finish and deliver:
1. Run the full offline suite again after the final code change, saving offline-after.log and
   its exit code under runs/windows-validation. Inspect the log; do not infer success from
   the process starting. Run on another available supported Python version if one is already
   installed, without installing one just for this check.
2. Update docs/validation.md and Windows README instructions with verified commands and limits.
   Keep machine-specific paths and raw logs only under ignored runs/windows-validation.
3. Save runs/windows-validation/report.md with OS/Python identities, exact check commands,
   exit codes, passed/failed/skipped checks, evidence paths, repairs and remaining blockers.
4. Report three separate outcomes: native core, live CLI adapters, and LFortran profile.
   An unavailable compiler profile does not erase a passing core result; offline fake CLIs
   do not establish live adapter success. Missing live approval means adapters are unverified.
5. Stop with the reviewed local changes and report. Do not launch an overnight campaign.
   A brief supervised test alone does not prove prolonged overnight reliability.

Do not post, create issues/PRs, commit or push without current user authorization. Show exact
public text before publication and verify the user's configured human Git identity before
any authorized commit. Do not add AI attribution or claim the human ran agent-executed tests.
No em dashes. Keep the user updated while working. End with exact commands, passed/failed/
skipped checks, logs, changes and remaining limitations. Do not claim overnight readiness
until the native checks and supervised run establish it.
```

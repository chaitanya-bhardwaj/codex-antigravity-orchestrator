# Validation Checkpoint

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

Native Windows execution, Windows CLI authentication, Job Object behaviour, Windows source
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

# Planning Prototype Quickstart

Implemented local planning state, CLI and Codex adapter. Live-account verification
is pending; a confirmed generation can now spend a call after passing its offline
zero-tools capability preflight. This checkpoint can save, edit and approve plans,
and also demonstrate generation with an explicitly simulated lead.
It cannot build projects. Expanded MCP planning and an app come later.

## Try the Simulated Demo

From the repository root, using the environment where Duet is installed:

```powershell
.venv\Scripts\python.exe -B -m duet.planning.demo --directory .duet-local\planning-demo
```

On Linux use `.venv/bin/python`. The directory must be new. This command creates
only a disposable sample project, private session and handoff. It uses zero real
model calls and zero builder calls. Approval is automatic only for this generated
simulated example, not for the user's real project. It does not change an existing
project. Open `handoff/plan.md` and `handoff/plan.json` under the printed location.

To inspect that saved sample:

```powershell
.venv\Scripts\python.exe -B -m duet.planning show --session .duet-local\planning-demo\session
```

## Local Commands

`python -m duet.planning <command> --session <private-directory> --input <request.json>`

`show` needs no input file. See [JSON contract](contracts/planning-cli.md) for the
implemented fields and bounds. create saves a brief with explicit call limits and
selected source files. confirm-planning records consent for the displayed scope;
revise supplies a structured plan; answer resolves a question; approve binds the
exact displayed plan/settings/context digest. export writes a new handoff directory
outside project inputs and session storage. None starts a builder.

Changed source can be reread with an explicit revise request containing
refresh_context=true and the revised plan. Changed plan/settings require new plan
approval. Changing planning model/effort/allowances also invalidates planning consent.
configure never refunds used reservations. generate first checks the installed CLI
against a local fake provider; unsupported restrictions return capability_unavailable
before reserving or launching a real model call. Missing Codex returns tool_unavailable.

## Checks

```text
python -B -m unittest discover -s tests -p test_planning.py -v
python -B -m unittest discover -s tests -v
```

Tests use injected deterministic leads and temporary Python CLI/small-web projects.
They check approval freshness, denied reads, graph validity, immutable/retired IDs,
shared reservations, concurrent generation, late output, interrupted attempts,
evidence reconciliation, dirty-source preservation and Git-init boundaries.
No test grants a general-purpose adapter permission to run real model calls.

Native test and packaging results are recorded in [validation](../../docs/validation.md).
The adapter's real-account trial remains pending. No savings or production reliability
claim follows from simulated or transport-only checks.

## Codex Adapter and Live Generation

The adapter is implemented. `generate` can now invoke the authenticated Codex CLI
once planning scope and call limits have been confirmed. It first runs a bounded
localhost fake-provider preflight with the same model, effort, schema and tool-
disabling configuration. The preflight checks that Codex advertises no tools and
returns the expected fixture reply. It spends no real model calls. A failed,
unsupported or changed CLI fails before the live call reservation.

After preflight, Duet reloads the session and rechecks the expected version and
consent. It reserves the call before starting the real process. Source excerpts
are supplied on stdin; Codex runs in temporary scratch storage outside the target
project with read-only sandbox settings and model-facing tool features disabled.
It ignores user config for a controlled adapter invocation but retains normal CLI
authentication and managed restrictions. The initial adapter selects the built-in
OpenAI provider; custom providers are not a supported configuration in this slice.
No Antigravity process or builder is launched. Requests for tools, malformed plans,
missing final replies and unsupported event shapes fail validation and preserve
the reservation. The CLI binary/entry-file identity and policy are recorded.

The preflight proves model-facing tool suppression for the tested CLI/configuration.
This is not a hardened boundary against a malicious CLI, compromised host, or all
trusted CLI startup behavior. A prompt alone is not relied on for tool restrictions.
A call allowance counts one CLI invocation. Provider-internal requests/retries may
occur within it; they are not separate Duet reservations or a hard currency/token
cap. The process has a 90-second deadline. Available reported token totals and
elapsed time are saved, including failures where available; unknown values stay
explicit. No savings claim follows from these measurements.

Installed-CLI transport checks make no real model calls:

```text
python -B tests/codex_planning_smoke.py
python -B tests/codex_planning_smoke.py --attack-tool exec_command
python -B tests/codex_planning_smoke.py --attack-tool shell_command
```

These create an isolated Codex home, start a loopback-only fake model, assert the
fake provider before launching, and use fixture credentials. Hostile tool replies
must be rejected as unknown/unsupported without executing the fixture command.
They verify the real CLI transport; they do not verify account/model availability.

A separate live-account trial is prepared in `tests/live_planning.py`. Only after
explicit approval of one invocation, model/effort and sample scope, run:

```text
python -B tests/live_planning.py --directory <new-private-trial-directory> --authorize-one-call
```

This makes at most one Duet planning invocation with gpt-6.1-sol at medium effort,
using only a generated greeting source. Antigravity allowance is zero. It refuses
existing directories, never retries a consumed operation, does not approve the
build plan, and does not build anything. Without the authorization flag it refuses
to create a trial or call a model. Do not run it as part of the offline test suite.

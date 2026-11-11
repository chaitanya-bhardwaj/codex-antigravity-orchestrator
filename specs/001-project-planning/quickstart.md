# Planning Prototype Quickstart

Implemented local planning state and CLI. **Live Codex generation is not enabled**;
its enforceable tool restrictions remain T014. This checkpoint can save, edit and
approve plans, and demonstrate generation with an explicitly simulated lead.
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
configure never refunds used reservations. Calls to generate without a live adapter
return capability_unavailable before reserving or launching a model call.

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
001 remains in progress until its real Codex planning adapter and associated
capability/acceptance proof are finished. No savings or production reliability
claim follows from the simulated demo.

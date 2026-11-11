# MCP Bootstrap Validation Guide

The server and offline demo are implemented. Native Windows SDK and Codex host
results are recorded in [validation](../../docs/validation.md). Linux MCP verification
is still required. See the [setup guide](../../docs/guides/mcp-usage.md) first.

## Automated Checks

From the repository root, after installing the optional MCP extra, use the same
Python environment for these commands:

```text
python -B -m unittest discover -s tests -p test_mcp_control.py -v
python -B -m unittest discover -s tests -p test_mcp_stdio.py -v
python -B -m unittest discover -s tests -v
```

The stdio tests use the real official SDK client and simulated subprocesses. They
skip explicitly when the optional SDK is absent; that skip is not MCP verification.

For the separate installed-Codex host check:

```text
python -B tests/codex_mcp_smoke.py
```

This needs the native Codex executable in PATH. It creates a temporary isolated
CODEX_HOME and ephemeral host session, discovers all six tools and calls them on
the generated demo. It never invokes turn/start or a model inference method. Host
startup can still access Codex's plugin/catalog services; this is not an offline
network guarantee. It does not alter normal Codex registration or authentication.

## Acceptance Evidence

- Discover and prepare without launches, show summary, confirm, start and finish.
- Concurrent same-operation requests and discarded-response retries launch once.
- A distinct start while active returns busy.
- Status/report remain available while a real check subprocess is delayed.
- Reports preserve blocked and passed task outcomes, byte bounds and immutable pages.
- Cancel and normal EOF stop descendants before a delayed marker can be written.
- A cancel/completion race retains the actual completed outcome.
- Control-request cancellation before persistence consumes nothing; cancellation
  after persistence still registers exactly one owned run.
- A second owner is rejected. Corrupt manifests remain unchanged. Recovery marks
  abandoned executions interrupted without replaying consumed operations.
- Unknown IDs, traversal, extra arguments, wrong JSON types, changed inputs,
  oversized/invalid/changing reports and stale versions are rejected.

## Remaining Release Evidence

Run the updated native Windows/Linux GitHub Actions matrix. Linux prototype results
from before MCP implementation do not establish Linux MCP compatibility. Exercise
the normal desktop chat UI separately if claiming that specific interaction.

No live Codex or Antigravity calls are part of these checks. Real-agent adapter
trials require their own authorized scope and budgets. Abrupt host kill remains an
interruption limitation and must not be counted as graceful cancellation evidence.

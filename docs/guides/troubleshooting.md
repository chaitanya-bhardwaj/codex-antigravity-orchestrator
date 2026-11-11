# Troubleshooting and Known Limits

## Current Windows Newline Failure

The native Windows Python 3.14 import baseline ran 33 tests, with 31 passing,
one failing and one POSIX-only skip. The failing process-output assertion expects
LF but receives Windows CRLF. This does not establish complete Windows compatibility.
Avoid normalizing raw evidence globally just to satisfy the assertion; its hashes
are part of failure-reproduction semantics.

## Configuration or Tool Identity Changed

The current prototype deliberately requires a fresh run directory after relevant
configuration/source/engine/tool changes. Preserve old evidence. Mutable plan revisions
belong to the planned new workflow; they are not supported by editing old state.json.

## Interrupted Agent Attempt

No validated reply may mean the model call ran but its result was lost. Existing
code preserves the reservation and stops instead of automatically charging another
call. Keep logs/checkpoints for inspection. A failed call is not a free retry.

## Missing Native Executable on Windows

The existing process adapter rejects .cmd/.bat/.ps1 wrappers. Configure the native
executable or supported executable/entry-script argv prefix. Do not interpolate
prompts through a shell to work around quoting problems.

## Compiler Setup Missing

The LFortran profile requires its selected Pixi/native compiler environment. The
presence of an example JSON file is not proof of an available toolchain. Generic
checks and simulated tests can be validated separately.

## MCP Command Not Found

MCP is specified but not implemented in this documentation baseline. The proposed
module and tool names are interface plans, not installation instructions for a
released server. Use the existing prototype CLI today.

## A Run Says Catalog Completed

That means the prototype walked its configured investigations. Inspect task outcomes;
some can be blocked. It does not mean Duet built or verified a whole application.

## Private Reports

Prompts, logs, source excerpts and reports may contain private project data. Keep
run directories and local configurations out of Git. Do not paste credentials into
issue reports. Share minimal sanitized reproduction details and version information.

"""Installation diagnostics only. Never sends a prompt or grants a capability.

Run with python -m duet.builds.diagnostics. Only --version and --help are passed
to the trusted installed CLI. Reported flags are observations, not enforcement
proof. The build registry deliberately remains unavailable for Antigravity.
"""
import argparse
import asyncio
import json
from pathlib import Path
import re
import tempfile

from ..planning.codex import command_identity
from ..planning.models import digest
from ..platform import minimal_env, validate_windows_command
from ..process import run_process
from ..profiles import resolve_command
from ..state import StopRun
from .adapters import CapabilityRegistry


REQUIRED_OPTIONS = ('--agent', '--disable-slash-commands', '--effort', '--json-schema',
                    '--model', '--output-format', '--print', '--print-timeout', '--settings')
UNVERIFIED = ('effective_tool_restrictions_unverified',
              'customization_isolation_unverified', 'credential_free_inference_route_unverified')


async def inspect_antigravity():
    """Inspect installed help without reading account config or invoking inference.

    A private cwd/home reduces accidental customization discovery, but is not OS
    filesystem/network isolation. Trust the installed executable to honor help.
    No caller JSON, executable override, prompt, or session state is accepted.
    """
    report = {'schema_version': 1, 'role': 'agy', 'cli_detected': False,
        'version': None, 'command_digest': None, 'observed_options': [], 'missing_options': [],
        'capability_verified': False, 'dispatch_available': False,
        'inference_requested': False, 'authentication_checked': False,
        'blockers': [], 'limitations': [
            'Version/help inspection only; options do not prove effective restrictions',
            'Trusted executable and host; no filesystem or network sandbox',
            'No verified Antigravity build profile; no authentication or model request attempted']}
    try:
        command = resolve_command(['agy'])
    except (OSError, StopRun):
        report['blockers'] = ['cli_unavailable']
        return report
    report['cli_detected'] = True
    try:
        validate_windows_command(command)
        async with asyncio.timeout(20):
            before = await asyncio.to_thread(command_identity, command)
            with tempfile.TemporaryDirectory(prefix='duet-agy-inspect-') as temporary:
                work = Path(temporary).resolve()
                app = work / 'appdata'
                app.mkdir()
                env = {**minimal_env(), 'HOME': str(work), 'USERPROFILE': str(work),
                       'APPDATA': str(app), 'LOCALAPPDATA': str(app),
                       'TMP': str(work), 'TEMP': str(work)}
                replies = []
                for option, name in (('--version', 'version'), ('--help', 'help')):
                    result = await run_process([*command, option], work, work / name, 10,
                        env=env, output_limit=65536, require_process_proof=True)
                    if result['exit'] or not CapabilityRegistry._stopped(result):
                        raise ValueError('Inspection process/cleanup failed')
                    if name == 'version':
                        version = result['stdout'].strip()
                        if (len(version) > 64 or not re.fullmatch(
                                r'\d+\.\d+\.\d+(?:[-+][A-Za-z0-9.-]+)?', version)):
                            raise ValueError('Unrecognized version')
                    replies.append(result)
                # Go help commonly uses stderr. Match option-definition lines,
                # never incidental words in descriptions or longer option names.
                help_text = replies[1]['stdout'] + '\n' + replies[1]['stderr']
                options = set(re.findall(r'^\s*(--[a-z][a-z0-9-]*)(?=\s|$)', help_text, re.M))
                report.update(version=version, command_digest=digest(before),
                    observed_options=[flag for flag in REQUIRED_OPTIONS if flag in options],
                    missing_options=[flag for flag in REQUIRED_OPTIONS if flag not in options])
            if before != await asyncio.to_thread(command_identity, command):
                report['blockers'] = ['cli_changed_during_inspection']
                return report
        report['blockers'] = list(UNVERIFIED)
        if report['missing_options']:
            report['blockers'].insert(0, 'required_options_missing')
    except (OSError, ValueError, RuntimeError, TimeoutError, StopRun):
        # Never expose executable paths, config content or raw CLI diagnostics.
        report['blockers'] = ['cli_inspection_failed']
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description='Inspect Antigravity version/help; never invokes a model')
    parser.parse_args(argv)
    report = asyncio.run(inspect_antigravity())
    print(json.dumps(report, indent=2))
    # This command cannot establish a working build capability. Its exit status
    # must not be confused with a passed capability/setup gate.
    return 3


if __name__ == '__main__':
    raise SystemExit(main())

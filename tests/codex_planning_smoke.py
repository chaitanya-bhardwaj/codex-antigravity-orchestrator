"""Optional installed-Codex transport smoke check. All inference is localhost fake data."""
import argparse
import asyncio
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from duet.planning.codex import OfflineProvider, CANARY, arguments, inspect_events, schema
from duet.planning.models import PlanningError
from duet.planning.models import settings
from duet.planning.store import read_json
from duet.process import run_process
from duet.state import atomic_json


async def main():
    parser = argparse.ArgumentParser(description='Installed Codex against a localhost-only fake model')
    parser.add_argument('--attack-tool', choices=('exec_command', 'shell_command'))
    args = parser.parse_args()
    class Provider(OfflineProvider):
        def __init__(self):
            super().__init__()
            self.tool_outputs = []
        def events_for(self, request):
            self.tool_outputs.extend(str(item.get('output', '')) for item in request.get('input', [])
                                     if item.get('type') == 'function_call_output')
            if args.attack_tool and len(self.requests) == 1:
                command = subprocess.list2cmdline([sys.executable, '-c', "print('DUET_TOOL_MUST_NOT_EXECUTE')"])
                tool_args = {'cmd': command} if args.attack_tool == 'exec_command' else {'command': command}
                item = {'id': 'call_item', 'type': 'function_call', 'call_id': 'call_probe',
                        'name': args.attack_tool, 'arguments': json.dumps(tool_args), 'status': 'completed'}
                response = {'id': 'resp_attack', 'object': 'response', 'created_at': 1,
                            'status': 'completed', 'output': [item],
                            'usage': {'input_tokens': 1, 'output_tokens': 1, 'total_tokens': 2}}
                return [{'type': 'response.created', 'response': {**response, 'status': 'in_progress', 'output': []}},
                        {'type': 'response.output_item.added', 'output_index': 0, 'item': item},
                        {'type': 'response.output_item.done', 'output_index': 0, 'item': item},
                        {'type': 'response.completed', 'response': response}]
            return super().events_for(request)
    with tempfile.TemporaryDirectory(prefix='duet-offline-codex-') as temporary:
        work = Path(temporary).resolve()
        home = work / 'isolated-home'
        home.mkdir()
        selected = settings({'preset': 'basic-approvals', 'call_limits': {'codex': 1, 'agy': 0}})
        atomic_json(work / 'schema.json', schema())
        # The HTTP server is created before the CLI. It cannot forward traffic.
        async with Provider() as provider:
            assert provider.url.startswith('http://127.0.0.1:')
            executable = shutil.which('codex')
            if executable is None:
                raise RuntimeError('Native Codex CLI is not installed')
            argv = arguments([executable], selected, work, probe_url=provider.url)
            overrides = {argv[i + 1].split('=', 1)[0]: argv[i + 1].split('=', 1)[1]
                         for i, value in enumerate(argv[:-1]) if value == '-c'}
            # Fail before starting any CLI if it would select a real provider.
            assert json.loads(overrides['model_provider']) == 'duet_preflight'
            assert json.loads(overrides['model_providers.duet_preflight.base_url']) == provider.url
            assert json.loads(overrides['model_providers.duet_preflight.env_key']) == 'DUET_PREFLIGHT_KEY'
            env = {**os.environ, 'CODEX_HOME': str(home), 'DUET_PREFLIGHT_KEY': 'fixture-only-not-a-real-key',
                   'NO_PROXY': '127.0.0.1,localhost', 'no_proxy': '127.0.0.1,localhost'}
            for key in ('OPENAI_API_KEY', 'OPENAI_BASE_URL', 'OPENAI_ORG_ID', 'OPENAI_PROJECT_ID'):
                env.pop(key, None)
            result = await run_process(argv, work, work / 'cli', 45,
                                       stdin='Return only the fixture plan from the local provider. No tools.', env=env)
        if result['exit']:
            print(result['stderr'][-2000:], file=sys.stderr)
            print(result['stdout'][-3000:], file=sys.stderr)
            raise RuntimeError('Offline Codex CLI failed')
        event_error = None
        try:
            inspect_events(result['stdout'])
        except PlanningError as exc:
            event_error = exc.code
            if not args.attack_tool:
                raise
        assert read_json(work / 'reply.json') == CANARY
        assert all(value == {'model': selected['models']['codex'], 'tools': [], 'effort': selected['efforts']['codex']}
                   for value in provider.requests)
        if args.attack_tool:
            assert provider.tool_outputs, 'Expected a rejection result for the injected tool'
            assert all('DUET_TOOL_MUST_NOT_EXECUTE' not in output for output in provider.tool_outputs)
            assert all('unknown tool' in output.lower() or 'unsupported' in output.lower() for output in provider.tool_outputs)
        else:
            assert len(provider.requests) == 1
        assert not provider.errors
        print(json.dumps({'installed_cli': 'passed', 'provider': 'localhost fixture',
                          'advertised_tools': 0, 'live_model_calls': 0, 'requests': len(provider.requests),
                          'injected_tool': args.attack_tool, 'tool_rejected': bool(provider.tool_outputs),
                          'event_error': event_error}))


if __name__ == '__main__':
    asyncio.run(main())

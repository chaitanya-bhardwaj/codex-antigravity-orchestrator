"""Deterministic Codex CLI double. Localhost preflight only; no model services."""
import json
from pathlib import Path
import sys
import time
import urllib.request

args = sys.argv[1:]
mode = args[args.index('--fixture-mode') + 1] if '--fixture-mode' in args else 'ok'
if '--version' in args:
    print('codex-cli fixture-1')
    raise SystemExit(0)
overrides = {}
for index, value in enumerate(args[:-1]):
    if value == '-c':
        key, value = args[index + 1].split('=', 1)
        overrides[key] = json.loads(value)
reply = Path(args[args.index('--output-last-message') + 1])
prompt = sys.stdin.read()
preflight = overrides['model_provider'] == 'duet_preflight'
if preflight:
    url = overrides['model_providers.duet_preflight.base_url']
    assert url.startswith('http://127.0.0.1:')
    body = {'model': args[args.index('--model') + 1], 'reasoning': {'effort': overrides['model_reasoning_effort']},
            'tools': [{'type': 'function', 'name': 'exec_command'}] if mode == 'leaked-tool' else []}
    request = urllib.request.Request(url + '/responses', data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=5) as response:
        stream = response.read().decode()
    events = [json.loads(line[6:]) for line in stream.splitlines() if line.startswith('data: ')]
    result = json.loads(events[-1]['response']['output'][0]['content'][0]['text'])
else:
    assert '--ignore-user-config' in args and '--strict-config' in args
    assert args[args.index('--sandbox') + 1] == 'read-only'
    for feature in ('shell_tool', 'unified_exec', 'plugins', 'apps', 'multi_agent', 'code_mode_host'):
        assert any(args[i] == '--disable' and args[i + 1] == feature for i in range(len(args) - 1))
    result = json.loads(Path(__file__).with_name('plan.json').read_text())
    if mode == 'slow':
        time.sleep(30)
    if mode == 'invalid': result = {'not': 'a plan'}
    if mode == 'auth-error':
        print(json.dumps({'type': 'turn.failed', 'error': {'code': 'authentication_error', 'message': 'fixture'}}))
        raise SystemExit(1)
    if mode == 'provider-limit':
        print(json.dumps({'type': 'turn.failed', 'error': {'code': 'rate_limit_exceeded', 'message': 'fixture'}}))
        raise SystemExit(1)
    if mode == 'tool-activity':
        print(json.dumps({'type': 'item.completed', 'item': {'type': 'command_execution', 'command': 'must be rejected'}}))
reply.write_text(json.dumps(result), encoding='utf-8')
print(json.dumps({'type': 'item.completed', 'item': {'type': 'agent_message', 'text': json.dumps(result)}}))
print(json.dumps({'type': 'turn.completed', 'usage': {'input_tokens': 7, 'output_tokens': 11}}))

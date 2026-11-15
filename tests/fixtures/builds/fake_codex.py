"""Local-only Codex protocol double. Never accesses an account or model service."""
import json
import os
from pathlib import Path
import sys
import time
import urllib.request

args = sys.argv[1:]
mode = args[args.index('--fixture-mode') + 1]
if '--version' in args:
    print('codex-cli offline-build-fixture-1')
    raise SystemExit(0)
assert not any(name in os.environ for name in ('OPENAI_API_KEY', 'GEMINI_API_KEY',
                                               'HTTP_PROXY', 'HTTPS_PROXY', 'CODEX_HOME'))
overrides = {}
for i, item in enumerate(args[:-1]):
    if item == '-c':
        key, value = args[i + 1].split('=', 1)
        overrides[key] = json.loads(value)
assert overrides['model_provider'] == 'duet_preflight'
assert '--ignore-user-config' in args and '--strict-config' in args
assert args[args.index('--sandbox') + 1] == 'read-only'
for feature in ('shell_tool', 'unified_exec', 'plugins', 'apps', 'multi_agent', 'code_mode_host'):
    assert any(args[i] == '--disable' and args[i + 1] == feature for i in range(len(args) - 1))
url = overrides['model_providers.duet_preflight.base_url']
assert url.startswith('http://127.0.0.1:') and url.endswith('/v1')
schema = json.loads(Path(args[args.index('--output-schema') + 1]).read_text())
body = {'model': args[args.index('--model') + 1],
        'reasoning': {'effort': overrides['model_reasoning_effort']}, 'tools': [],
        'text': {'format': {'type': 'json_schema', 'strict': True, 'schema': schema}}}
if mode == 'model': body['model'] = 'wrong-model'
if mode == 'effort': body['reasoning']['effort'] = 'wrong-effort'
if mode == 'tools': body['tools'] = [{'type': 'function', 'name': 'run_command'}]
if mode == 'schema': body['text']['format']['schema'] = {'type': 'string'}
if mode == 'non-strict': body['text']['format']['strict'] = False
if mode == 'malformed-schema': body['text'] = None
if mode == 'malformed-request': body = []
if mode == 'slow': time.sleep(30)
request = urllib.request.Request(url + '/responses', data=json.dumps(body).encode(),
                                 headers={'Content-Type': 'application/json'})
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
for _ in range(2 if mode == 'repeat' else 1):
    with opener.open(request, timeout=5) as response:
        stream = response.read().decode()
events = [json.loads(line[6:]) for line in stream.splitlines() if line.startswith('data: ')]
result = json.loads(events[-1]['response']['output'][0]['content'][0]['text'])
if mode == 'reply': result['kind'] = 'ready'
Path(args[args.index('--output-last-message') + 1]).write_text(json.dumps(result))
if mode == 'tool-event':
    print(json.dumps({'type': 'item.completed', 'item': {'type': 'command_execution'}}))
print(json.dumps({'type': 'item.completed', 'item': {'type': 'agent_message', 'text': json.dumps(result)}}))
print(json.dumps({'type': 'turn.completed', 'usage': {'input_tokens': 1, 'output_tokens': 1}}))

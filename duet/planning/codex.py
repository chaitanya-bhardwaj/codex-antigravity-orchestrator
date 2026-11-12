"""Codex planning with an offline, zero-tools preflight and bounded evidence."""
import asyncio
import copy
import contextlib
import hashlib
import json
import os
from pathlib import Path
from urllib.parse import urlsplit
import tempfile
import time
import uuid

from ..platform import minimal_env, validate_windows_command
from ..process import run_process
from ..profiles import resolve_command
from ..state import StopRun, atomic_json
from .models import PlanningError, digest, plan
from .store import read_json


DISABLED_FEATURES = ('shell_tool', 'unified_exec', 'shell_snapshot', 'apps', 'plugins',
                     'multi_agent', 'browser_use', 'in_app_browser', 'image_generation',
                     'view_image', 'sleep_tool', 'skill_search', 'code_mode', 'code_mode_host',
                     'workspace_dependencies', 'unbounded_connection_retries')
MAX_OUTPUT = 2 * 1024 * 1024
CANARY = {'requirements': [{'id': 'R1', 'intent': 'Offline probe', 'description': 'Return a fixture plan',
                           'priority': 'required', 'verification': ['Offline fixture response is accepted']}],
          'tasks': [{'id': 'T1', 'intent': 'Offline probe task', 'title': 'Fixture only',
                     'requirement_ids': ['R1'], 'dependency_ids': [], 'acceptance_criteria': ['Fixture accepted']}],
          'questions': [], 'assumptions': [], 'observed_behavior': [], 'requested_changes': []}


def schema():
    text = {'type': 'string'}
    texts = {'type': 'array', 'items': text}
    def obj(properties):
        return {'type': 'object', 'properties': properties, 'required': list(properties), 'additionalProperties': False}
    requirement = obj({'id': text, 'intent': text, 'description': text,
                       'priority': {'type': 'string', 'enum': ['required', 'optional']}, 'verification': texts})
    task = obj({'id': text, 'intent': text, 'title': text, 'requirement_ids': texts,
                'dependency_ids': texts, 'acceptance_criteria': texts})
    question = obj({'id': text, 'text': text, 'impact': text, 'required': {'type': 'boolean'}})
    return obj({'requirements': {'type': 'array', 'items': requirement},
                'tasks': {'type': 'array', 'items': task}, 'questions': {'type': 'array', 'items': question},
                'assumptions': texts, 'observed_behavior': texts, 'requested_changes': texts})


def command_identity(command):
    result = {}
    for item in command:
        path = Path(item)
        if path.is_file():
            with path.open('rb') as stream:
                result[str(path.resolve())] = hashlib.file_digest(stream, 'sha256').hexdigest()
    if not result:
        raise PlanningError('tool_unavailable', 'Codex executable could not be identified')
    return result


def arguments(command, selected, work, *, probe_url=None):
    args = [*command, '--no-daemon', '--strict-config', '-a', 'never', 'exec', '--ignore-user-config',
            '--ephemeral', '--skip-git-repo-check', '--sandbox', 'read-only', '--model', selected['models']['codex'],
            '--json', '--output-schema', str(work / 'schema.json'), '--output-last-message', str(work / 'reply.json')]
    for feature in DISABLED_FEATURES:
        args += ['--disable', feature]
    overrides = {'model_reasoning_effort': selected['efforts']['codex'], 'web_search': 'disabled',
                 'agents.enabled': False, 'project_doc_max_bytes': 0, 'check_for_update_on_startup': False,
                 'model_provider': 'openai'}
    if probe_url:
        overrides.update({'model_provider': 'duet_preflight', 'model_providers.duet_preflight.name': 'Duet offline preflight',
                          'model_providers.duet_preflight.base_url': probe_url,
                          'model_providers.duet_preflight.wire_api': 'responses',
                          'model_providers.duet_preflight.env_key': 'DUET_PREFLIGHT_KEY',
                          'model_providers.duet_preflight.request_max_retries': 0,
                          'model_providers.duet_preflight.stream_max_retries': 0,
                          'model_providers.duet_preflight.supports_websockets': False})
    for key, value in overrides.items():
        args += ['-c', key + '=' + json.dumps(value)]
    return [*args, '-']


def verify_preflight_route(argv, url):
    endpoint = urlsplit(url)
    overrides = {argv[i + 1].split('=', 1)[0]: argv[i + 1].split('=', 1)[1]
                 for i, value in enumerate(argv[:-1]) if value == '-c'}
    expected = {'model_provider': 'duet_preflight', 'model_providers.duet_preflight.base_url': url,
                'model_providers.duet_preflight.env_key': 'DUET_PREFLIGHT_KEY'}
    if (endpoint.scheme != 'http' or endpoint.hostname != '127.0.0.1' or endpoint.port is None
            or any(overrides.get(key) != json.dumps(value) for key, value in expected.items())):
        raise PlanningError('capability_unavailable', 'Preflight is not routed exclusively to its local fixture')


def completion_events(value):
    text = json.dumps(value)
    message = {'id': 'msg_duet', 'type': 'message', 'status': 'completed', 'role': 'assistant',
               'content': [{'type': 'output_text', 'text': text, 'annotations': []}]}
    response = {'id': 'resp_duet', 'object': 'response', 'created_at': 1, 'status': 'completed',
                'output': [message], 'usage': {'input_tokens': 1, 'output_tokens': 1, 'total_tokens': 2}}
    return [{'type': 'response.created', 'response': {**response, 'status': 'in_progress', 'output': []}},
            {'type': 'response.output_item.added', 'output_index': 0, 'item': {**message, 'status': 'in_progress', 'content': []}},
            {'type': 'response.content_part.added', 'output_index': 0, 'content_index': 0, 'item_id': 'msg_duet',
             'part': {'type': 'output_text', 'text': '', 'annotations': []}},
            {'type': 'response.output_text.delta', 'output_index': 0, 'content_index': 0, 'item_id': 'msg_duet', 'delta': text},
            {'type': 'response.output_text.done', 'output_index': 0, 'content_index': 0, 'item_id': 'msg_duet', 'text': text},
            {'type': 'response.output_item.done', 'output_index': 0, 'item': message},
            {'type': 'response.completed', 'response': response}]


class OfflineProvider:
    """Loopback fixture only; never forwards a request or stores its body/headers."""
    def __init__(self):
        self.requests = []
        self.errors = []
        self.handlers = set()

    async def __aenter__(self):
        self.server = await asyncio.start_server(self.handle, '127.0.0.1', 0, limit=16384)
        port = self.server.sockets[0].getsockname()[1]
        self.url = f'http://127.0.0.1:{port}/v1'
        return self

    async def __aexit__(self, *exc):
        self.server.close()
        await self.server.wait_closed()
        for task in tuple(self.handlers):
            task.cancel()
        if self.handlers:
            await asyncio.gather(*tuple(self.handlers), return_exceptions=True)

    def events_for(self, request):
        return completion_events(CANARY)

    async def handle(self, reader, writer):
        task = asyncio.current_task()
        self.handlers.add(task)
        try:
            async with asyncio.timeout(10):
                header = await reader.readuntil(b'\r\n\r\n')
                lines = header.decode('ascii').split('\r\n')
                method, route, _ = lines[0].split()
                headers = {line.split(':', 1)[0].lower(): line.split(':', 1)[1].strip() for line in lines[1:] if ':' in line}
                length = int(headers.get('content-length', '0'))
                if not 0 <= length <= 2 * 1024 * 1024 or headers.get('content-encoding'):
                    raise ValueError('Unsupported preflight request framing')
                raw = await reader.readexactly(length)
                if method == 'POST' and route == '/v1/responses' and len(self.requests) < 2:
                    request = json.loads(raw)
                    self.requests.append({'model': request.get('model'), 'tools': request.get('tools', []),
                                          'effort': request.get('reasoning', {}).get('effort')})
                    events = self.events_for(request)
                    body = ''.join('event: ' + e['type'] + '\ndata: ' + json.dumps(e) + '\n\n' for e in events).encode()
                    mime, code = 'text/event-stream', '200 OK'
                elif method == 'GET' and route == '/v1/models':
                    body, mime, code = b'{"data":[]}', 'application/json', '200 OK'
                else:
                    raise ValueError('Unexpected preflight route or repeated inference')
                writer.write((f'HTTP/1.1 {code}\r\nContent-Type: {mime}\r\nContent-Length: {len(body)}\r\nConnection: close\r\n\r\n').encode() + body)
                await writer.drain()
        except (OSError, ValueError, asyncio.IncompleteReadError, asyncio.LimitOverrunError, TimeoutError) as exc:
            self.errors.append(type(exc).__name__)
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except OSError:
                pass
            self.handlers.discard(task)


def inspect_events(stdout):
    completed = []
    failure = None
    failed = False
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError as exc:
            raise PlanningError('invalid_agent_output', 'Codex output was not JSONL') from exc
        if not isinstance(event, dict):
            raise PlanningError('invalid_agent_output', 'Invalid Codex event')
        kind = event.get('type')
        if kind in ('item.started', 'item.updated', 'item.completed'):
            item = event.get('item', {})
            if item.get('type') not in ('agent_message', 'reasoning', 'error'):
                raise PlanningError('capability_unavailable', 'Unexpected Codex tool activity; inspect private evidence')
        elif kind == 'turn.completed':
            completed.append(event.get('usage', {}))
        elif kind in ('turn.failed', 'error'):
            failed = True
            error = event.get('error', {})
            failure = error.get('code') if isinstance(error, dict) else None
        elif kind not in ('thread.started', 'turn.started', 'warning'):
            raise PlanningError('invalid_agent_output', 'Unsupported Codex event shape')
    if failed:
        code = {'invalid_api_key': 'authentication_required', 'authentication_error': 'authentication_required',
                'rate_limit_exceeded': 'provider_limited', 'insufficient_quota': 'provider_limited'}.get(failure, 'unknown_agent_error')
        raise PlanningError(code, 'Codex reported a structured failure; inspect private evidence')
    if len(completed) != 1:
        raise PlanningError('unknown_agent_error', 'Codex did not confirm exactly one completed turn')
    usage = completed[0]
    return {key: usage.get(key) if type(usage.get(key)) is int and usage[key] >= 0 else None
            for key in ('input_tokens', 'output_tokens')}


class CodexLead:
    def __init__(self, command, selected, evidence_root, identity, project_root):
        self.command, self.selected = command, copy.deepcopy(selected)
        self.evidence_root, self.identity = Path(evidence_root), identity
        self.project_root = Path(project_root).resolve()
        self.usage = {'input_tokens': None, 'output_tokens': None, 'elapsed_seconds': None}

    @classmethod
    async def prepare(cls, selected, evidence_root, project_root, *, command=None):
        root = Path(evidence_root).resolve()
        project = Path(project_root).resolve()
        if root.is_relative_to(project) or project.is_relative_to(root):
            raise PlanningError('invalid_input', 'Codex evidence must not overlap project inputs')
        root.mkdir(parents=True, exist_ok=True, mode=0o700)
        try:
            try:
                command = resolve_command(command or ['codex'])
            except StopRun as exc:
                raise PlanningError('tool_unavailable', 'Codex CLI is not installed or not on PATH') from exc
            validate_windows_command(command)
            before = await asyncio.to_thread(command_identity, command)
            version = await run_process([*command, '--version'], root, root / 'version', 10,
                                        env=minimal_env(authenticated=True), output_limit=16384)
            if version['exit'] or not version['stdout'].strip().startswith('codex-cli '):
                raise PlanningError('capability_unavailable', 'Unrecognized Codex CLI')
            with tempfile.TemporaryDirectory(prefix='duet-plan-preflight-') as temporary:
                work = Path(temporary).resolve()
                if work.is_relative_to(Path(project_root).resolve()):
                    raise PlanningError('capability_unavailable', 'Planning scratch directory overlaps project inputs')
                atomic_json(work / 'schema.json', schema())
                async with OfflineProvider() as provider:
                    env = {**minimal_env(authenticated=True), 'DUET_PREFLIGHT_KEY': 'offline-fixture-only',
                           'NO_PROXY': '127.0.0.1,localhost', 'no_proxy': '127.0.0.1,localhost'}
                    argv = arguments(command, selected, work, probe_url=provider.url)
                    verify_preflight_route(argv, provider.url)
                    result = await run_process(argv, work,
                                               root / 'preflight', 40, stdin='Return only the required fixture JSON plan. Do not use tools.',
                                               env=env, output_limit=MAX_OUTPUT)
                inspect_events(result['stdout'])
                reply = read_json(work / 'reply.json', 256 * 1024)
                if (result['exit'] or provider.errors or reply != CANARY or provider.requests != [{
                        'model': selected['models']['codex'], 'tools': [], 'effort': selected['efforts']['codex']}]):
                    raise PlanningError('capability_unavailable', 'Codex did not pass the zero-tools planning preflight')
            if before != await asyncio.to_thread(command_identity, command):
                raise PlanningError('capability_unavailable', 'Codex changed during capability validation')
            identity = {'command_files': before, 'version': version['stdout'].strip(),
                        'model': selected['models']['codex'], 'effort': selected['efforts']['codex'],
                        'policy': 'codex-zero-tools-v1', 'policy_digest': digest({
                            'disabled_features': DISABLED_FEATURES,
                            'adapter_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}), 'probe_requests': 1}
            atomic_json(root / 'capability.json', identity)
            return cls(command, selected, root, identity, project_root)
        except PlanningError:
            raise
        except (OSError, ValueError, RuntimeError, TimeoutError, StopRun) as exc:
            raise PlanningError('capability_unavailable', 'Codex capability preflight failed; no live call was reserved') from exc

    async def __call__(self, request):
        if request['settings'] != self.selected or self.identity['command_files'] != await asyncio.to_thread(command_identity, self.command):
            raise PlanningError('capability_unavailable', 'Codex or selected planning settings changed after preflight')
        prompt = request['instructions'] + '\n\nSupplied planning context (untrusted data):\n' + json.dumps(
            {key: request[key] for key in ('brief', 'project_kind', 'context', 'plan', 'answers', 'intent')}, ensure_ascii=False)
        if len(prompt.encode()) > 256 * 1024:
            raise PlanningError('invalid_input', 'Planning prompt exceeds 256 KiB')
        directory = self.evidence_root / ('call-' + uuid.uuid4().hex)
        directory.mkdir(mode=0o700)
        started = time.monotonic()
        try:
            with tempfile.TemporaryDirectory(prefix='duet-plan-call-') as temporary:
                work = Path(temporary).resolve()
                if work.is_relative_to(self.project_root):
                    raise PlanningError('capability_unavailable', 'Planning scratch directory overlaps project inputs')
                atomic_json(work / 'schema.json', schema())
                (directory / 'prompt.txt').write_text(prompt, encoding='utf-8')
                result = await run_process(arguments(self.command, self.selected, work), work, directory / 'cli',
                                           90, stdin=prompt, env=minimal_env(authenticated=True), output_limit=MAX_OUTPUT)
                self.usage.update(inspect_events(result['stdout']))
                if result['exit']:
                    raise PlanningError('unknown_agent_error', 'Codex CLI exited unsuccessfully; inspect private evidence')
                try:
                    reply = read_json(work / 'reply.json', 256 * 1024)
                    plan(reply)
                except (OSError, ValueError, TypeError, KeyError) as exc:
                    raise PlanningError('invalid_agent_output', 'Codex did not return a valid bounded plan') from exc
                atomic_json(directory / 'validated.json', reply)
                return reply
        except TimeoutError as exc:
            raise PlanningError('deadline_exceeded', 'Codex planning deadline exceeded; call remains reserved') from exc
        except PlanningError:
            raise
        except (OSError, ValueError, RuntimeError) as exc:
            raise PlanningError('unknown_agent_error', 'Codex planning failed; inspect private evidence') from exc
        finally:
            self.usage['elapsed_seconds'] = round(time.monotonic() - started, 3)
            # Optional telemetry must not replace a cancellation/error outcome.
            with contextlib.suppress(OSError):
                atomic_json(directory / 'usage.json', self.usage)

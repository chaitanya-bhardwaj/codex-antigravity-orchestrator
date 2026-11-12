"""Planning service shared by local CLI and later MCP access."""
import asyncio
import copy
from datetime import datetime, timezone
import hashlib
import json
import os
import re
from pathlib import Path
import subprocess
import tempfile
import uuid

from ..actions import safe_path
from ..platform import FileLock, minimal_env
from ..state import atomic_json
from .models import (PlanningError, consent_digest, content, digest, fail, fields, identifier,
                     install_plan, integer, readiness, revise, settings, status, string, unresolved_attempts)
from .store import Store, read_json


def now():
    return datetime.now(timezone.utc).isoformat()


def git(project, *args):
    try:
        with tempfile.TemporaryFile() as output:
            result = subprocess.run(['git', '--no-optional-locks', '-c', 'core.fsmonitor=false', '-C', str(project), *args],
                                    stdout=output, stderr=subprocess.DEVNULL, timeout=10, env=minimal_env())
            output.seek(0)
            raw = output.read(131073)
        if len(raw) > 131072:
            fail('scope_unavailable', 'Git context exceeds its bound')
        return result.returncode, raw.decode('utf-8', errors='replace').strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise PlanningError('tool_unavailable', 'Git is unavailable or did not complete') from exc


def inspect_source(project, selected_files):
    root = Path(project)
    if not root.is_dir() or str(root.resolve()) != project:
        fail('scope_unavailable', 'Project directory is unavailable or changed')
    if (not isinstance(selected_files, list) or len(selected_files) > 32
            or any(not isinstance(item, str) for item in selected_files)
            or len(set(selected_files)) != len(selected_files)):
        fail('invalid_input', 'Select at most 32 unique relative source paths')
    files, total = {}, 0
    for name in selected_files:
        string(name, 512)
        if any(part.startswith('.env') or part.casefold() in ('credentials', 'secrets', 'id_rsa', 'id_ed25519')
               for part in Path(name).parts):
            fail('invalid_input', 'Credential files are not planning context')
        try:
            path = safe_path(root, name)
            with path.open('rb') as stream:
                before = os.fstat(stream.fileno())
                raw = stream.read(32769)
                after = os.fstat(stream.fileno())
            if len(raw) > 32768:
                fail('invalid_input', 'Selected file exceeds 32768 bytes')
            current = path.stat()
            if (before.st_mtime_ns, before.st_size, before.st_ino) != (after.st_mtime_ns, after.st_size, after.st_ino) or (
                    after.st_mtime_ns, after.st_size, after.st_ino) != (current.st_mtime_ns, current.st_size, current.st_ino):
                fail('stale_context', 'Selected source changed during inspection')
            total += len(raw)
            if total > 131072:
                fail('invalid_input', 'Selected context exceeds 128 KiB')
            files[name] = {'sha256': hashlib.sha256(raw).hexdigest(), 'text': raw.decode('utf-8')}
        except (OSError, UnicodeError, ValueError) as exc:
            if isinstance(exc, PlanningError):
                raise
            raise PlanningError('scope_unavailable', 'A selected source is unsafe, inaccessible or not UTF-8') from exc
    repository = {'root': None, 'head': None, 'dirty': None, 'available': True}
    try:
        code, git_root = git(root, 'rev-parse', '--show-toplevel')
        if code == 0:
            repository['root'] = str(Path(git_root).resolve())
            _, head = git(root, 'rev-parse', '--verify', 'HEAD')
            _, dirty = git(root, 'status', '--porcelain=v1', '--untracked-files=no', '--', '.')
            repository.update(head=head or None, dirty=dirty)
    except PlanningError as exc:
        if exc.code != 'tool_unavailable':
            raise
        repository['available'] = False
    return {'files': files, 'git': repository, 'limitations': 'Selected files only; not a complete source audit'}


class PlanningService:
    def __init__(self, directory):
        self.store = Store(directory)

    def envelope(self, state, result):
        return {'schema_version': 1, 'session_id': state['session_id'], 'state_version': state['state_version'],
                'plan_revision': state['plan_revision'], 'status': status(state), 'result': result}

    def _replay(self, state, operation, request_digest):
        previous = state['operations'].get(operation)
        if previous is None:
            return None
        if previous['request_digest'] != request_digest:
            fail('operation_conflict', 'Operation ID was already used for a different request')
        response = previous['response']
        if response is None:
            fail('attempt_uncertain', 'Operation is active or interrupted; inspect its saved evidence')
        if isinstance(response.get('result'), dict) and response['result'].get('git_init_requested'):
            fail('git_init_uncertain', 'Git initialization was requested; inspect metadata before another operation')
        if 'error' in response:
            raise PlanningError(response['error']['code'], response['error']['message'],
                                current_state_version=response['state_version'])
        return copy.deepcopy(response)

    def _request(self, command, request, required=(), optional=()):
        fields(request, ('operation_id', 'expected_state_version', *required), optional)
        identifier(request['operation_id'])
        integer(request['expected_state_version'], 0, 1000000)
        if 'confirmed_digest' in request and (not isinstance(request['confirmed_digest'], str)
                or not re.fullmatch('[a-f0-9]{64}', request['confirmed_digest'])):
            fail('invalid_input', 'Confirmation must contain the displayed SHA-256 digest')
        if 'retry_of' in request:
            identifier(request['retry_of'])
        return digest({'command': command, 'request': request})

    def _mutate(self, command, request, change, required=(), optional=()):
        request_digest = self._request(command, request, required, optional)
        with self.store.transaction() as state:
            replay = self._replay(state, request['operation_id'], request_digest)
            if replay is not None:
                return replay
            if request['expected_state_version'] != state['state_version']:
                raise PlanningError('stale_state', 'Session changed; inspect the current version',
                                    current_state_version=state['state_version'])
            result = change(state)
            state['state_version'] += 1
            state['events'].append({'kind': command, 'operation_id': request['operation_id'], 'time': now(),
                                    'state_version': state['state_version']})
            response = self.envelope(state, result)
            state['operations'][request['operation_id']] = {'request_digest': request_digest, 'response': response}
            self.store.save(state)
            return response

    def create(self, request):
        fields(request, ('operation_id', 'brief', 'project_root', 'project_kind', 'selected_files', 'settings'))
        identifier(request['operation_id'])
        string(request['brief'])
        string(request['project_kind'], 128)
        string(request['project_root'], 4096)
        project = str(Path(request['project_root']).resolve())
        if self.store.root.is_relative_to(project) or Path(project).is_relative_to(self.store.root):
            fail('invalid_input', 'Session storage must not overlap project inputs')
        effective = settings(request['settings'])
        if (not isinstance(request['selected_files'], list) or len(request['selected_files']) > 32
                or any(not isinstance(item, str) for item in request['selected_files'])):
            fail('invalid_input', 'Invalid selected-file list')
        context = (inspect_source(project, request['selected_files']) if effective['permissions']['read'] == 'allow'
                   else {'files': {}, 'git': {'root': None, 'head': None, 'dirty': None},
                         'limitations': 'Source inspection blocked by read permission'})
        with self.store.transaction(create=True) as state:
            identity = digest({'command': 'create', 'request': request})
            if state is not None:
                replay = self._replay(state, request['operation_id'], identity)
                if replay is not None:
                    return replay
                fail('operation_conflict', 'Session already exists; use a new private directory')
            state = {'schema_version': 1, 'session_id': uuid.uuid4().hex, 'project_id': uuid.uuid4().hex,
                     'state_version': 0, 'plan_revision': 0, 'brief': request['brief'], 'project_root': project,
                     'project_kind': request['project_kind'], 'selected_files': list(request['selected_files']),
                     'settings': effective, 'source_context': context, 'planning_consent': None, 'plan': None,
                     'answers': {}, 'attempts': {}, 'usage': {'codex': 0, 'agy': 0}, 'retired_ids': [],
                     'plan_approval': None, 'approval_history': [], 'operations': {}, 'events': [], 'created_at': now()}
            response = self.envelope(state, {'created': True})
            state['operations'][request['operation_id']] = {'request_digest': identity, 'response': response}
            self.store.save(state)
            return response

    def _current(self):
        with self.store.transaction() as state:
            return state

    def _usage_summary(self, state, role):
        records = [attempt.get('usage') for attempt in state['attempts'].values()] if role == 'codex' else []
        complete = bool(records) and len(records) == state['usage'][role] and all(isinstance(item, dict) for item in records)
        tokens = None
        elapsed = None
        if complete and all(type(item.get(key)) is int and item[key] >= 0 for item in records for key in ('input_tokens', 'output_tokens')):
            tokens = {key: sum(item[key] for item in records) for key in ('input_tokens', 'output_tokens')}
            tokens['total_tokens'] = tokens['input_tokens'] + tokens['output_tokens']
        if complete and all(type(item.get('elapsed_seconds')) in (int, float) and item['elapsed_seconds'] >= 0 for item in records):
            elapsed = round(sum(item['elapsed_seconds'] for item in records), 3)
        return {'reserved_calls': state['usage'][role], 'remaining_calls': state['settings']['call_limits'][role] - state['usage'][role],
                'tokens': tokens, 'elapsed_seconds': elapsed,
                'call_unit': 'One agent CLI invocation; provider-internal requests are not separate Duet reservations'}

    def show(self):
        self.recover()
        state = self._current()
        checklist = {'scope': state['project_root'], 'brief': state['brief'], 'settings': state['settings'],
                     'lead': 'codex', 'builder': 'antigravity', 'authentication': 'unverified',
                     'planning_digest': consent_digest(state), 'plan_digest': digest(content(state)),
                     'usage': {role: self._usage_summary(state, role) for role in state['usage']},
                     'automatic_local_commits': 'Accepted build work will create local commits; building is not implemented here',
                     'parallelism': 'Lead decides useful concurrency within dependencies, resources and budgets',
                     'harness': 'Each real generation requires a zero-tools Codex preflight; CLI/host remain trusted and read-only settings are not full host isolation',
                     'blockers': readiness(state), 'source_context': state['source_context'],
                     'plan': state['plan'], 'answers': state['answers'], 'attempts': state['attempts'],
                     'plan_approval': state['plan_approval'], 'execution': 'Planning only; never starts a builder'}
        return self.envelope(state, checklist)

    def configure(self, request):
        def change(state):
            effective = settings(request['settings'])
            if any(effective['call_limits'][role] < used for role, used in state['usage'].items()):
                fail('invalid_input', 'Allowances cannot discard already reserved calls')
            previous = consent_digest(state)
            state['settings'] = effective
            if consent_digest(state) != previous:
                state['planning_consent'] = None
            revise(state)
            return {'settings': effective}
        return self._mutate('configure', request, change, ('settings',))

    def confirm_planning(self, request):
        def change(state):
            if request['confirmed_digest'] != consent_digest(state):
                fail('stale_approval', 'Displayed planning settings changed')
            state['planning_consent'] = {'digest': request['confirmed_digest'], 'operation_id': request['operation_id'], 'time': now()}
            return {'planning_confirmed': True, 'build_authorized': False}
        return self._mutate('confirm-planning', request, change, ('confirmed_digest',))

    def revise(self, request):
        def change(state):
            if 'refresh_context' in request:
                if type(request['refresh_context']) is not bool:
                    fail('invalid_input', 'refresh_context must be boolean')
                if request['refresh_context']:
                    if state['settings']['permissions']['read'] != 'allow':
                        fail('capability_unavailable', 'Context refresh requires scoped read permission')
                    state['source_context'] = inspect_source(state['project_root'], state['selected_files'])
            install_plan(state, copy.deepcopy(request['plan']))
            revise(state)
            return {'plan': state['plan']}
        return self._mutate('revise', request, change, ('plan',), ('refresh_context',))

    def answer(self, request):
        def change(state):
            answers = request['answers']
            if not isinstance(answers, dict) or not answers:
                fail('invalid_input', 'Expected question answers')
            questions = {q['id']: q for q in state['plan']['questions']} if state['plan'] else {}
            for key, value in answers.items():
                if key not in questions:
                    fail('invalid_input', 'Unknown question ID')
                state['answers'][key] = {'text': string(value, 4000), 'question_digest': digest(questions[key]), 'time': now()}
            revise(state)
            return {'answers': state['answers']}
        return self._mutate('answer', request, change, ('answers',))

    def approve(self, request):
        def change(state):
            blockers = readiness(state)
            if blockers:
                fail('unresolved_questions' if 'unresolved_questions' in blockers else 'readiness_blocked', ', '.join(blockers))
            if state['source_context'] != inspect_source(state['project_root'], state['selected_files']):
                fail('stale_context', 'Selected source context changed; generate a fresh plan')
            if request['confirmed_digest'] != digest(content(state)):
                fail('stale_approval', 'Displayed plan/settings digest changed')
            if state['plan_approval'] is None:
                state['plan_approval'] = {'approval_id': uuid.uuid4().hex, 'operation_id': request['operation_id'],
                                          'plan_revision': state['plan_revision'], 'digest': request['confirmed_digest'],
                                          'digest_version': 1, 'approved_at': now(), 'remaining_calls': {
                                              role: state['settings']['call_limits'][role] - count for role, count in state['usage'].items()}}
            return {'approval': state['plan_approval'], 'build_started': False}
        return self._mutate('approve', request, change, ('confirmed_digest',))

    async def generate(self, request, *, lead=None):
        from .lead import prompt_identity, load_prompt
        identity = self._request('generate', request, ('intent',), ('retry_of',))
        string(request['intent'], 4000)
        self.recover()
        current = self._current()
        replay = self._replay(current, request['operation_id'], identity)
        if replay is not None:
            return replay
        try:
            owner = FileLock(self.store.root / 'generation.lock')
        except OSError as exc:
            raise PlanningError('planning_in_progress', 'Another planning attempt owns this session') from exc
        attempt_id = None
        try:
            if lead is None:
                # No transaction lock is held across the offline capability check.
                self._generation_authority(current, request)
                from .codex import CodexLead
                lead = await CodexLead.prepare(current['settings'], self.store.root / 'preflights' / uuid.uuid4().hex,
                                               current['project_root'])
            with self.store.transaction() as state:
                replay = self._replay(state, request['operation_id'], identity)
                if replay is not None:
                    return replay
                self._generation_authority(state, request)
                uncertain = unresolved_attempts(state)
                instructions, prompt_digest = load_prompt(), prompt_identity()
                context = inspect_source(state['project_root'], state['selected_files'])
                if context != state['source_context']:
                    state['source_context'] = context
                    revise(state)
                attempt_id = uuid.uuid4().hex
                state['usage']['codex'] += 1
                input_digest = digest(content(state))
                attempt = {'id': attempt_id, 'operation_id': request['operation_id'], 'request_digest': identity,
                           'input_digest': input_digest, 'input_revision': state['plan_revision'], 'status': 'running',
                           'reservation': state['usage']['codex'], 'created_at': now()}
                attempt['prompt_identity'] = prompt_digest
                if hasattr(lead, 'identity'):
                    attempt['adapter_identity'] = copy.deepcopy(lead.identity)
                if 'retry_of' in request:
                    if request['retry_of'] not in uncertain:
                        fail('invalid_input', 'Retry must name an unresolved uncertain attempt')
                    attempt['retry_of'] = request['retry_of']
                state['attempts'][attempt_id] = attempt
                state['operations'][request['operation_id']] = {'request_digest': identity, 'response': None}
                state['state_version'] += 1
                self.store.save(state)
                supplied = {'brief': state['brief'], 'project_kind': state['project_kind'], 'context': context,
                            'plan': state['plan'], 'answers': state['answers'], 'settings': state['settings'],
                            'intent': request['intent'], 'prompt_identity': prompt_digest, 'instructions': instructions}
            try:
                result = await asyncio.wait_for(lead(copy.deepcopy(supplied)), timeout=120)
                from .models import plan
                try:
                    plan(result)
                except (PlanningError, TypeError, KeyError) as exc:
                    raise PlanningError('invalid_agent_output', 'Lead returned an invalid plan') from exc
                evidence = {'attempt_id': attempt_id, 'request_digest': identity, 'input_digest': input_digest, 'plan': result}
                directory = self.store.root / 'attempts'
                directory.mkdir(exist_ok=True, mode=0o700)
                evidence['usage'] = copy.deepcopy(getattr(lead, 'usage', None))
                atomic_json(directory / (attempt_id + '.json'), evidence)
                return self._finish(attempt_id, evidence)
            except BaseException as exc:
                if attempt_id:
                    with self.store.transaction() as state:
                        attempt = state['attempts'][attempt_id]
                        if attempt['status'] == 'running':
                            attempt['status'] = 'uncertain' if isinstance(exc, asyncio.CancelledError) else 'failed'
                            attempt['reason'] = ('attempt_uncertain' if isinstance(exc, asyncio.CancelledError) else
                                                 exc.code if isinstance(exc, PlanningError) else
                                                 'deadline_exceeded' if isinstance(exc, TimeoutError) else 'unknown_agent_error')
                            attempt['completed_at'] = now()
                            if hasattr(lead, 'usage'):
                                attempt['usage'] = copy.deepcopy(lead.usage)
                            state['state_version'] += 1
                            error = {'code': attempt['reason'], 'message': 'Planning did not produce an attachable result; inspect attempt evidence'}
                            state['operations'][request['operation_id']]['response'] = {**self.envelope(state, None), 'error': error}
                            self.store.save(state)
                if isinstance(exc, (asyncio.CancelledError, KeyboardInterrupt, SystemExit)):
                    raise
                raise PlanningError(exc.code if isinstance(exc, PlanningError) else 'unknown_agent_error',
                                    'Planning failed; reserved call and evidence were preserved') from exc
        finally:
            owner.close()

    def _finish(self, attempt_id, evidence):
        with self.store.transaction() as state:
            attempt = state['attempts'][attempt_id]
            if any(evidence[key] != attempt[key] for key in ('request_digest', 'input_digest')) or evidence['attempt_id'] != attempt_id:
                fail('invalid_state', 'Attempt evidence does not match its reservation')
            fresh = inspect_source(state['project_root'], state['selected_files'])
            stale = attempt['input_digest'] != digest(content(state)) or fresh != state['source_context']
            if not stale:
                install_plan(state, copy.deepcopy(evidence['plan']))
                revise(state)
            attempt.update(status='completed-stale' if stale else 'completed', completed_at=now())
            if evidence.get('usage') is not None:
                attempt['usage'] = evidence['usage']
            state['state_version'] += 1
            response = self.envelope(state, {'attempt_id': attempt_id, 'attached': not stale})
            state['operations'][attempt['operation_id']]['response'] = response
            self.store.save(state)
            return response

    def _generation_authority(self, state, request):
        if request['expected_state_version'] != state['state_version']:
            raise PlanningError('stale_state', 'Session changed', current_state_version=state['state_version'])
        if not state['planning_consent'] or state['planning_consent']['digest'] != consent_digest(state):
            fail('planning_consent_required', 'Confirm displayed planning scope and call limits first')
        if state['settings']['permissions']['read'] != 'allow':
            fail('capability_unavailable', 'Planning requires scoped read permission')
        uncertain = unresolved_attempts(state)
        if uncertain and request.get('retry_of') not in uncertain:
            fail('attempt_uncertain', 'Explicitly name the uncertain attempt before reserving a retry')
        if state['usage']['codex'] >= state['settings']['call_limits']['codex']:
            fail('budget_exhausted', 'Codex planning call allowance is exhausted')

    def recover(self):
        if not self.store.path.exists():
            return
        try:
            lock = FileLock(self.store.root / 'generation.lock')
        except OSError:
            return  # An active owner is not an interrupted attempt.
        try:
            state = self._current()
            for attempt_id, attempt in state['attempts'].items():
                if attempt['status'] not in ('reserved', 'running'):
                    continue
                evidence_path = self.store.root / 'attempts' / (identifier(attempt_id) + '.json')
                if evidence_path.exists():
                    self._finish(attempt_id, read_json(evidence_path))
                else:
                    with self.store.transaction() as latest:
                        latest['attempts'][attempt_id]['status'] = 'uncertain'
                        latest['attempts'][attempt_id]['reason'] = 'owner_lost'
                        latest['state_version'] += 1
                        self.store.save(latest)
        finally:
            lock.close()

    def confirm_git_init(self, request):
        def reserve(state):
            confirmed = Path(string(request['confirmed_project_root'], 4096))
            if not confirmed.is_absolute() or confirmed.resolve() != Path(state['project_root']):
                fail('git_init_confirmation_required', 'Confirm the exact displayed project root')
            code, enclosing = git(state['project_root'], 'rev-parse', '--show-toplevel')
            if code == 0:
                fail('git_scope_conflict', 'A repository already exists at or above this directory')
            return {'git_init_requested': True}
        identity = self._request('confirm-git-init', request, ('confirmed_project_root',))
        old = self._current()
        replay = self._replay(old, request['operation_id'], identity)
        if replay is not None:
            return replay
        result = self._mutate('confirm-git-init', request, reserve, ('confirmed_project_root',))
        # Durable intent prevents retry from silently repeating this non-atomic side effect.
        code, _ = git(old['project_root'], 'rev-parse', '--show-toplevel')
        if code == 0:
            fail('git_scope_conflict', 'Repository appeared before initialization')
        code, _ = git(old['project_root'], 'init', '--quiet')
        if code:
            fail('git_init_uncertain', 'Git init did not confirm success; inspect local metadata')
        with self.store.transaction() as latest:
            latest['source_context'] = inspect_source(latest['project_root'], latest['selected_files'])
            revise(latest)
            latest['state_version'] += 1
            result = self.envelope(latest, {'git_initialized': True, 'created_commit': False, 'created_remote': False})
            latest['operations'][request['operation_id']]['response'] = result
            self.store.save(latest)
        return result

    def export(self, request):
        fields(request, ('destination',))
        self.recover()
        state = self._current()
        target = Path(string(request['destination'], 4096)).resolve()
        project = Path(state['project_root'])
        if target.is_relative_to(project) or project.is_relative_to(target) or target.is_relative_to(self.store.root) or self.store.root.is_relative_to(target):
            fail('invalid_input', 'Export must be separate from project and authoritative session storage')
        target.mkdir(parents=True, exist_ok=False, mode=0o700)
        context_current = (state['settings']['permissions']['read'] == 'allow' and
                           state['source_context'] == inspect_source(state['project_root'], state['selected_files']))
        approved = state['plan_approval'] is not None and context_current
        handoff = {'schema_version': 1, 'session_id': state['session_id'], 'plan_revision': state['plan_revision'],
                   'content_digest': digest(content(state)), 'content': content(state), 'approval': state['plan_approval'],
                   'approval_current': approved, 'context_current': context_current, 'blockers': readiness(state),
                   'usage': state['usage'], 'execution': 'No build has started; runtime must revalidate authority and context'}
        atomic_json(target / 'plan.json', handoff)
        lines = ['# Duet Planning Handoff', '', 'Status: ' + (status(state) if context_current else 'stale_context'), 'Brief: ' + state['brief'],
                 '', 'This is a project plan, not a completed build.', '', '## Requirements and tasks',
                 json.dumps(state['plan'], ensure_ascii=False, indent=2), '', '## Settings and usage',
                 json.dumps({'settings': state['settings'], 'reserved_calls': state['usage'], 'tokens': None}, indent=2)]
        (target / 'plan.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
        return self.envelope(state, {'exported': True, 'approved': approved, 'context_current': context_current})

"""Workspace controls and durable ownership. Native locks do not erase uncertainty."""
import json
import copy
import os
from pathlib import Path
import stat
import uuid

from ..platform import FileLock
from ..planning.models import PlanningError, digest, fail
from ..planning.models import fields, identifier, integer
from ..planning.service import PlanningService
from ..planning.service import now
from ..planning.store import atomic_bytes, read_json
from .models import (TERMINAL, absolute, object_id, policy, root_header, repository_header,
                     repository_receipt, slot_record, uuid_hex, task_exclusion, agent_exclusion)


def native_path(path, *, directory=True):
    """Reject replaced, linked or ambiguous ancestors, including Windows junctions."""
    path = Path(path)
    if not path.is_absolute() or str(path) != str(path.resolve()):
        fail('ownership_mismatch', 'Location is not its canonical native path')
    for part in (path, *path.parents):
        info = part.lstat()
        if (stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400):
            fail('ownership_mismatch', 'Linked or reparse-point ownership is unsupported')
    info = path.stat()
    if directory and not stat.S_ISDIR(info.st_mode):
        fail('ownership_mismatch', 'Expected a native directory')
    if not directory and not stat.S_ISREG(info.st_mode):
        fail('ownership_mismatch', 'Expected a native regular file')
    if not info.st_ino:
        fail('capability_unavailable', 'Native file identity unavailable')
    return {'device': info.st_dev, 'inode': info.st_ino}


def bounded_json(path, limit):
    try:
        native_path(path, directory=False)
        return read_json(path, limit)
    except (PlanningError, OSError) as exc:
        raise PlanningError('ownership_mismatch', 'Invalid ownership record') from exc


def save_control(path, value, limit, *, exclusive=False):
    raw = (json.dumps(value, indent=2, allow_nan=False) + '\n').encode('utf-8')
    if len(raw) > limit:
        fail('quota_exceeded', 'Ownership record exceeds its byte bound')
    if exclusive:
        # No temporary-file replacement may overwrite an existing foreign header.
        with Path(path).open('xb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    else:
        native_path(path, directory=False)
        atomic_bytes(Path(path), raw)


class RepositoryCoordinator:
    """Internal helper; the caller must first verify the common Git directory."""
    def __init__(self, common, object_format, session_id, operation_id, *, initialize=False):
        self.common = Path(common)
        self.object_format, self.session_id, self.operation_id = object_format, session_id, operation_id
        self.initialize = initialize
        self.lock = None
        self.control = self.common / 'duet-workspaces'

    def __enter__(self):
        native_path(self.common)
        lock_path = self.common / 'duet-workspaces.lock'
        if lock_path.exists() or lock_path.is_symlink():
            native_path(lock_path, directory=False)
        try:
            self.lock = FileLock(lock_path)
        except OSError as exc:
            raise PlanningError('repository_busy', 'Another control owns repository metadata') from exc
        try:
            if not self.control.exists():
                if not self.initialize:
                    fail('ownership_mismatch', 'Repository ownership has not been initialized')
                self.control.mkdir(mode=0o700)
                self.header = {'version': 1, 'kind': 'duet-repository', 'repository_id': uuid.uuid4().hex,
                    'common_git_dir': str(self.common), 'object_format': self.object_format,
                    'created_at': now(), 'created_by_session': self.session_id,
                    'created_by_operation': self.operation_id}
                save_control(self.control / 'repository.json', self.header, 4096, exclusive=True)
                (self.control / 'mutations').mkdir(mode=0o700)
            native_path(self.control)
            if set(p.name for p in self.control.iterdir()) != {'repository.json', 'mutations'}:
                fail('ownership_mismatch', 'Unknown or incomplete repository ownership namespace')
            self.header = repository_header(bounded_json(self.control / 'repository.json', 4096))
            if self.header['common_git_dir'] != str(self.common) or self.header['object_format'] != self.object_format:
                fail('ownership_mismatch', 'Repository header identity mismatch')
            native_path(self.control / 'mutations')
            self.receipts()  # Reject malformed namespaces even for read-only recovery.
            return self
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def __exit__(self, *args):
        if self.lock:
            self.lock.close()
            self.lock = None

    def receipts(self):
        paths = []
        for path in (self.control / 'mutations').iterdir():
            paths.append(path)
            if len(paths) > 1024:
                fail('quota_exceeded', 'Repository receipt quota exceeded')
        result = {}
        for path in paths:
            receipt = repository_receipt(bounded_json(path, 16 * 1024))
            if path.name != receipt['token'] + '.json' or receipt['repository_id'] != self.header['repository_id']:
                fail('ownership_mismatch', 'Repository receipt identity mismatch')
            result[receipt['token']] = receipt
        return result

    def receipt(self, token):
        from ..execution.models import sha
        sha(token)
        if token not in self.receipts():
            fail('ownership_mismatch', 'Repository receipt missing')
        return self.receipts()[token]

    def require_clear(self):
        if any(r['status'] not in TERMINAL for r in self.receipts().values()):
            fail('repository_uncertain', 'Repository has unresolved mutation receipts; reconcile the originating session')

    def begin(self, *, session_id, session_root, operation_id, workspace_id, request_digest,
              intent_digest, kind, expected_resources):
        self.require_clear()
        if len(self.receipts()) >= 1024:
            fail('quota_exceeded', 'Repository receipt quota reached')
        token = digest({'session_id': session_id, 'operation_id': operation_id, 'request_digest': request_digest})
        receipt = {'version': 1, 'repository_id': self.header['repository_id'], 'token': token,
            'session_id': session_id, 'session_root': session_root, 'workspace_id': workspace_id,
            'operation_id': operation_id, 'request_digest': request_digest, 'intent_digest': intent_digest,
            'kind': kind, 'phase': 'intent', 'status': 'pending', 'expected_resources': expected_resources,
            'process_state': 'not_started', 'process_evidence': {}, 'result_digest': None, 'updated_at': now()}
        repository_receipt(receipt)
        save_control(self.control / 'mutations' / (token + '.json'), receipt, 16 * 1024, exclusive=True)
        return token

    def save_receipt(self, value):
        if value.get('status') in TERMINAL and value.get('process_state') not in ('not_started', 'stopped'):
            fail('repository_uncertain', 'Stopped-process proof is required')
        repository_receipt(value)
        old = self.receipt(value['token'])
        if any(old[k] != value[k] for k in ('repository_id', 'token', 'session_id', 'session_root',
                'workspace_id', 'operation_id', 'request_digest', 'intent_digest', 'kind')):
            fail('evidence_conflict', 'Immutable repository receipt changed')
        if old['status'] in TERMINAL and old != value:
            fail('evidence_conflict', 'Terminal repository receipt is immutable')
        if value['status'] in TERMINAL and value['process_state'] not in ('not_started', 'stopped'):
            fail('repository_uncertain', 'Stopped-process proof is required')
        save_control(self.control / 'mutations' / (value['token'] + '.json'), value, 16 * 1024)


class RootOwnership:
    """Immutable root identity and bounded namespace validation, never adoption."""
    def __init__(self, root):
        self.root = Path(root)

    def preview(self):
        identity = native_path(self.root)
        entries = []
        for path in self.root.iterdir():
            entries.append(path)
            if len(entries) > 1027:
                fail('quota_exceeded', 'Work-root namespace exceeds its bound')
        if not entries:
            return {'directory_identity': identity, 'header': None}
        header = root_header(bounded_json(self.root / '.duet-root.json', 4096))
        if header['canonical_root'] != str(self.root) or header['directory_identity'] != identity:
            fail('ownership_mismatch', 'Work-root location or directory identity changed')
        creator = Path(header['creator_common_git_dir']) / 'duet-workspaces'
        repo = repository_header(bounded_json(creator / 'repository.json', 4096))
        receipt = repository_receipt(bounded_json(creator / 'mutations' / (header['creation_token'] + '.json'), 16384))
        if (repo['repository_id'] != header['creator_repository_id']
                or repo['common_git_dir'] != header['creator_common_git_dir']
                or receipt['repository_id'] != repo['repository_id'] or receipt['status'] not in TERMINAL
                or receipt['token'] != header['creation_token']
                or receipt['operation_id'] != header['created_by_operation']
                or receipt['session_id'] != header['created_by_session']
                or receipt['expected_resources'].get('root_header') != header):
            fail('ownership_mismatch', 'Work-root creator proof unavailable or conflicting')
        slots = self.root / '.duet-ownership'
        known = {'.duet-root.json', '.duet-root.lock', '.duet-ownership'}
        if slots.exists():
            native_path(slots)
            count = 0
            for path in slots.iterdir():
                count += 1
                if count > 1024:
                    fail('quota_exceeded', 'Work-root slot quota exceeded')
                slot = slot_record(bounded_json(path, 8192))
                if (path.name != slot['workspace_id'] + '.json' or slot['root_id'] != header['root_id']
                        or slot['header_digest'] != digest(header)
                        or slot['path'] != str(self.root / ('w-' + slot['workspace_id']))):
                    fail('ownership_mismatch', 'Work-root slot identity mismatch')
                worktree = Path(slot['path'])
                if worktree.exists():
                    native_path(worktree)
                elif not slot.get('removed', False):
                    fail('ownership_mismatch', 'Unproven missing workspace directory')
                known.add('w-' + slot['workspace_id'])
        for path in entries:
            if path.name not in known:
                fail('ownership_mismatch', 'Unknown work-root entry')
            native_path(path, directory=path.is_dir())
        return {'directory_identity': identity, 'header': header}

    def initialize(self, preview, root_id, repository, session_id, operation_id, token):
        # Only called after the matching session intent and repository receipt exist.
        if self.preview() != preview or preview['header'] is not None:
            fail('ownership_mismatch', 'Empty-root confirmation changed')
        header = {'version': 1, 'kind': 'duet-work-root', 'root_id': root_id,
            'canonical_root': str(self.root), 'directory_identity': preview['directory_identity'],
            'created_by_session': session_id, 'created_by_operation': operation_id,
            'creator_repository_id': repository['repository_id'],
            'creator_common_git_dir': repository['common_git_dir'], 'creation_token': token, 'created_at': now()}
        root_header(header)
        try:
            save_control(self.root / '.duet-root.json', header, 4096, exclusive=True)
        except FileExistsError as exc:
            raise PlanningError('ownership_mismatch', 'Another operation initialized this root') from exc
        return header


class WorkspaceService(PlanningService):
    """Real agent dispatch and accepted-work integration are deliberately absent."""

    def envelope(self, state, result):
        return {'schema_version': 1, 'session_id': state['session_id'],
                'state_version': state['state_version'], 'result': result,
                'real_builder_available': False, 'project_execution_complete': False,
                'limitations': ['Trusted local host; worktrees are not OS sandboxes']}

    def authorized(self, state, run_id, task_id, git, *, owning_operation=None):
        """Use ONLY the controlled handle for approval's source observation."""
        from ..execution.models import approved
        identifier(run_id)
        identifier(task_id)
        try:
            run = state['execution']['runs'][run_id]
            task = run['tasks'][task_id]
        except KeyError as exc:
            raise PlanningError('invalid_input', 'Unknown execution run/task') from exc
        if not state['plan_approval']:
            fail('plan_approval_required', 'Approve the project plan first')
        if state['settings']['permissions']['read'] != 'allow':
            fail('permission_denied', 'Current source read permission is required')
        approved(state, run, git.source_context(state['selected_files']))
        if owning_operation is not None:
            mutation = state.get('workspace_state', {}).get('mutations', {}).get(owning_operation)
            if (not mutation or mutation['run_id'] != run_id or mutation['task_id'] != task_id
                    or mutation['status'] in TERMINAL):
                fail('workspace_uncertain', 'Operation does not own the current task')
        task_exclusion(state, run_id, task_id, owning_operation=owning_operation)
        agent_exclusion(state, run_id, task_id)
        if task['phase'] in ('accepted', 'cancelled'):
            fail('task_terminal', 'Task is terminal')
        if any(run['tasks'][tid]['phase'] != 'accepted' for tid in task['dependency_ids']):
            fail('dependency_waiting', 'Dependencies are not accepted')
        if task['rejection_count'] >= task['next_escalation']:
            fail('escalation_required', 'Task awaits an escalation decision')
        return run, task


class WorkspaceJournal:
    """Internal two-store protocol. The service verifies scope/authority and holds owners.

    No remote control accepts these callbacks or process receipts. Missing proof
    always leaves durable exclusion; this helper never retries an external effect.
    """
    def __init__(self, store, repository):
        self.store, self.repository = store, repository
        self.operation_id = self.token = None
        self.command = None

    def start(self, request, *, kind, workspace_id, run_id, task_id, root_id,
              authority_digest, policy_digest, preconditions, categories=('read', 'edit')):
        from ..execution.models import sha
        fields(request, ('operation_id', 'expected_state_version', 'confirmed_digest'))
        identifier(request['operation_id'])
        integer(request['expected_state_version'], 0, 1000000)
        sha(request['confirmed_digest'])
        for value in (workspace_id, root_id):
            uuid_hex(value)
        for value in (authority_digest, policy_digest):
            sha(value)
        if kind not in ('create', 'capture', 'remove') or not self.repository.lock:
            fail('invalid_input', 'Journal requires verified repository ownership and a typed operation')
        self.repository.require_clear()
        self.operation_id = request['operation_id']
        identity = digest({'command': 'workspace.' + kind, 'request': request, 'preconditions': preconditions})
        with self.store.transaction() as state:
            if self.operation_id in state['operations']:
                fail('operation_conflict', 'Journal already exists; use saved-operation replay or reconciliation')
            if state['state_version'] != request['expected_state_version']:
                fail('stale_state', 'Session changed before saving workspace intent')
            task_exclusion(state, run_id, task_id)
            agent_exclusion(state, run_id, task_id)
            if len(state['operations']) >= 1024 or len(state.get('workspace_state', {}).get('mutations', {})) >= 256:
                fail('quota_exceeded', 'Session workspace operation quota reached')
            self.store.upgrade_workspaces(state)
            self.token = digest({'session_id': state['session_id'], 'operation_id': self.operation_id,
                                 'request_digest': identity})
            mutation = {'operation_id': self.operation_id, 'request_digest': identity, 'kind': kind,
                'workspace_id': workspace_id, 'run_id': run_id, 'task_id': task_id,
                'authority_digest': authority_digest, 'policy_digest': policy_digest,
                'permission_categories': list(categories), 'resource_preconditions': copy.deepcopy(preconditions),
                'confirmed_digest': request['confirmed_digest'], 'status': 'pending', 'phase': 'intent',
                'started_at': now(), 'evidence_ids': [], 'result_digest': None, 'completed_at': None,
                'reason': None, 'repository_token': self.token,
                'repository_id': self.repository.header['repository_id'], 'root_id': root_id, 'process_evidence': {}}
            self.artifacts = self.store.root / 'workspace-operations' / self.operation_id
            self.artifacts.mkdir(parents=True, exist_ok=False, mode=0o700)
            save_control(self.artifacts / 'intent.json', mutation, 128 * 1024, exclusive=True)
            self.intent_digest = digest(mutation)
            state['workspace_state']['mutations'][self.operation_id] = mutation
            state['operations'][self.operation_id] = {'request_digest': identity, 'response': None}
            state['state_version'] += 1
            self.store.save(state)
        # Session intent must already exist if this save fails. No Git has launched.
        token = self.repository.begin(session_id=state['session_id'], session_root=str(self.store.root),
            operation_id=self.operation_id, workspace_id=workspace_id, request_digest=identity,
            intent_digest=self.intent_digest, kind=kind, expected_resources={})
        if token != self.token:
            fail('evidence_conflict', 'Repository token differs from session intent')
        return copy.deepcopy(mutation)

    def _matching(self, state):
        if not self.repository.lock or self.token is None:
            fail('workspace_uncertain', 'Journal has no held repository owner')
        mutation = state['workspace_state']['mutations'][self.operation_id]
        receipt = self.repository.receipt(self.token)
        if (mutation['repository_token'] != self.token or receipt['intent_digest'] != self.intent_digest
                or any(mutation[k] != receipt[k] for k in ('operation_id', 'request_digest', 'kind', 'workspace_id', 'repository_id'))
                or any(mutation[k] != receipt[k] for k in ('status', 'phase', 'process_evidence'))
                or receipt['session_id'] != state['session_id'] or receipt['session_root'] != str(self.store.root)
                or mutation['status'] in TERMINAL or receipt['status'] in TERMINAL):
            fail('workspace_uncertain', 'Journal is terminal or its two stores disagree')
        return mutation, receipt

    def _cleanup(self, mutation):
        evidence_id = mutation['process_evidence'].get('cleanup_receipt_digest')
        if evidence_id is None:
            fail('workspace_uncertain', 'Saved cleanup evidence is missing')
        evidence = bounded_json(self.artifacts / (evidence_id + '.json'), 16384)
        if (digest(evidence) != evidence_id or evidence['process_proof']['stopped'] is not True
                or evidence['command_id'] != mutation['process_evidence']['command_id']):
            fail('evidence_conflict', 'Saved cleanup evidence differs from its recorded identity')

    def before(self, phase, command_digest, executable_digest):
        from ..execution.models import sha
        identifier(phase)
        sha(command_digest)
        sha(executable_digest)
        with self.store.transaction() as state:
            mutation, receipt = self._matching(state)
            if receipt['process_state'] not in ('not_started', 'stopped'):
                fail('workspace_uncertain', 'Previous command has no stopped-process evidence')
            if receipt['process_state'] == 'stopped':
                self._cleanup(mutation)
            from ..execution.models import approved
            run = state['execution']['runs'][mutation['run_id']]
            approved(state, run, state['source_context'])
            agent_exclusion(state, mutation['run_id'], mutation['task_id'])
            if any(state['settings']['permissions'][category] == 'deny' for category in mutation['permission_categories']):
                fail('permission_denied', 'Current settings deny this workspace operation')
            self.command = {'command_id': uuid.uuid4().hex, 'command_digest': command_digest,
                'runner': 'duet-native-v1', 'profile': 'workspace-git-v1', 'executable_digest': executable_digest}
            mutation.update(status='running', phase=phase, process_evidence=copy.deepcopy(self.command))
            state['state_version'] += 1
            self.store.save(state)
        receipt.update(status='running', phase=phase, process_state='may_run',
                       process_evidence=copy.deepcopy(self.command), updated_at=now())
        self.repository.save_receipt(receipt)

    def claim_root(self, header):
        """Record an already exclusively created root; never grant task authority."""
        root_header(header)
        with self.store.transaction() as state:
            mutation, receipt = self._matching(state)
            if (mutation['kind'] != 'create' or mutation['root_id'] != header['root_id']
                    or receipt['process_state'] != 'not_started'
                    or header['creation_token'] != self.token or header['created_by_session'] != state['session_id']
                    or header['created_by_operation'] != self.operation_id
                    or header['creator_repository_id'] != self.repository.header['repository_id']
                    or header['creator_common_git_dir'] != str(self.repository.common)
                    or native_path(Path(header['canonical_root'])) != header['directory_identity']):
                fail('ownership_mismatch', 'Root claim differs from its durable intent')
        receipt['expected_resources']['root_header'] = copy.deepcopy(header)
        self.repository.save_receipt(receipt)

    def after(self, result):
        proof = result.get('process_proof', {})
        if (not self.command or self.command['executable_digest'] is None or proof.get('stopped') is not True
                or proof.get('mechanism') not in ('windows-job-empty', 'posix-group-absent')
                or type(proof.get('native_identity')) is not int or proof['native_identity'] <= 0
                or type(result.get('exit')) is not int):
            fail('evidence_conflict', 'Trusted runner stopped-process evidence is missing')
        uuid_hex(proof.get('owner_nonce'))
        evidence = {**self.command, 'process_proof': copy.deepcopy(proof), 'exit': result['exit'],
            'stdout_sha256': result['stdout_sha256'], 'stderr_sha256': result['stderr_sha256'],
            'elapsed_seconds': result['seconds']}
        evidence_id = digest(evidence)
        with self.store.transaction() as state:
            mutation, receipt = self._matching(state)
            if (receipt['process_state'] != 'may_run' or receipt['process_evidence'] != self.command
                    or mutation['process_evidence'] != self.command):
                fail('evidence_conflict', 'Process result does not match its pending command')
            save_control(self.artifacts / (evidence_id + '.json'), evidence, 16384, exclusive=True)
            mutation['evidence_ids'].append(evidence_id)
            mutation['process_evidence'] = {**self.command, 'cleanup_receipt_digest': evidence_id}
            state['state_version'] += 1
            self.store.save(state)
        receipt.update(process_state='stopped', process_evidence=copy.deepcopy(mutation['process_evidence']), updated_at=now())
        self.repository.save_receipt(receipt)
        self.command = None

    def finish(self, result, *, status='completed', attach=None):
        if status not in TERMINAL:
            fail('invalid_input', 'Expected verified terminal status')
        with self.store.transaction() as state:
            mutation, receipt = self._matching(state)
            if receipt['process_state'] not in ('not_started', 'stopped'):
                fail('workspace_uncertain', 'Cannot finish without stopped-process proof')
            if status == 'completed' and receipt['process_state'] == 'not_started':
                fail('workspace_uncertain', 'No external effect was established for a completed operation')
            if receipt['process_state'] == 'stopped':
                self._cleanup(mutation)
            if receipt['process_state'] == 'stopped' and mutation['process_evidence'] != receipt['process_evidence']:
                fail('evidence_conflict', 'Cleanup proof differs across stores')
            result_digest = digest(result)
            if attach is not None:
                attach(state)
            mutation.update(status=status, result_digest=result_digest, completed_at=now(), phase='finished')
            state['state_version'] += 1
            response = WorkspaceService(self.store.root).envelope(state, result)
            state['operations'][self.operation_id]['response'] = response
            self.store.save(state)
        # A failure here intentionally leaves a terminal-session/pending-receipt split.
        receipt.update(status=status, phase='finished', result_digest=result_digest, updated_at=now())
        self.repository.save_receipt(receipt)
        return response

    def uncertain(self, reason):
        identifier(reason)
        with self.store.transaction() as state:
            mutation, receipt = self._matching(state)
            mutation.update(status='uncertain', reason=reason)
            state['state_version'] += 1
            self.store.save(state)
        receipt.update(status='uncertain', updated_at=now())
        self.repository.save_receipt(receipt)

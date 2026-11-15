"""Workspace controls and durable ownership. Native locks do not erase uncertainty."""
import json
import copy
import hashlib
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
                     repository_receipt, slot_record, uuid_hex, task_exclusion, agent_exclusion, policy_base)
from .capture import CaptureControls
from .recovery import RecoveryControls
from .cleanup import CleanupControls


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
                self.header = {'version': 2, 'receipt_tokens': [], 'kind': 'duet-repository', 'repository_id': uuid.uuid4().hex,
                    'common_git_dir': str(self.common), 'object_format': self.object_format,
                    'created_at': now(), 'created_by_session': self.session_id,
                    'created_by_operation': self.operation_id}
                save_control(self.control / 'repository.json', self.header, 128 * 1024, exclusive=True)
                (self.control / 'mutations').mkdir(mode=0o700)
            native_path(self.control)
            if set(p.name for p in self.control.iterdir()) != {'repository.json', 'mutations'}:
                fail('ownership_mismatch', 'Unknown or incomplete repository ownership namespace')
            self.header = repository_header(bounded_json(self.control / 'repository.json', 128 * 1024))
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

    @classmethod
    def execution_gate(cls, project):
        """Observe existing main-repository ownership without adopting/creating it.

        Legacy deterministic execution also supports non-Git projects. It must
        nevertheless respect build receipts from another session when present.
        This is a read-only gate, never a launch/cleanup or isolation proof.
        """
        common = Path(project) / '.git'
        control = common / 'duet-workspaces'
        if not control.exists() and not control.is_symlink():
            return
        native_path(common)
        header = repository_header(bounded_json(control / 'repository.json', 128 * 1024))
        cls.peek(common, header['object_format'])

    @classmethod
    def observation(cls, common, object_format):
        """Bounded observation for previews; creates no locks or control records."""
        coordinator = cls(common, object_format, 'preview', 'preview')
        if not coordinator.control.exists():
            if coordinator.control.is_symlink():
                fail('ownership_mismatch', 'Invalid repository coordinator path')
            return None
        native_path(coordinator.control)
        names = set()
        for path in coordinator.control.iterdir():
            names.add(path.name)
            if len(names) > 2:
                fail('ownership_mismatch', 'Unknown repository coordinator entries')
        if names != {'repository.json', 'mutations'}:
            fail('ownership_mismatch', 'Incomplete repository coordinator')
        coordinator.header = repository_header(bounded_json(coordinator.control / 'repository.json', 128 * 1024))
        if (coordinator.header['common_git_dir'] != str(common)
                or coordinator.header['object_format'] != object_format):
            fail('ownership_mismatch', 'Repository coordinator identity mismatch')
        native_path(coordinator.control / 'mutations')
        coordinator.receipts()
        return coordinator

    @classmethod
    def peek(cls, common, object_format):
        coordinator = cls.observation(common, object_format)
        if coordinator is None:
            return None
        coordinator.require_clear()
        return coordinator.header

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
        if self.header['version'] == 2 and set(result) != set(self.header['receipt_tokens']):
            fail('repository_uncertain', 'Repository receipt index has a missing or unregistered entry')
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
        if kind in ('inference', 'apply', 'check'):
            from ..builds.ownership import verify_saved_intent
            verify_saved_intent(session_root, session_id, operation_id, workspace_id,
                                request_digest, intent_digest, kind, expected_resources, self.common)
        if len(self.receipts()) >= 1024:
            fail('quota_exceeded', 'Repository receipt quota reached')
        token = digest({'session_id': session_id, 'operation_id': operation_id, 'request_digest': request_digest})
        receipt = {'version': 1, 'repository_id': self.header['repository_id'], 'token': token,
            'session_id': session_id, 'session_root': session_root, 'workspace_id': workspace_id,
            'operation_id': operation_id, 'request_digest': request_digest, 'intent_digest': intent_digest,
            'kind': kind, 'phase': 'intent', 'status': 'pending', 'expected_resources': expected_resources,
            'process_state': 'not_started', 'process_evidence': {}, 'result_digest': None, 'updated_at': now()}
        repository_receipt(receipt)
        # Registration is durable before receipt creation and every external effect.
        # A failed/missing receipt therefore blocks other sessions and work roots.
        tokens = list(self.header.get('receipt_tokens', self.receipts().keys()))
        if token in tokens:
            fail('operation_conflict', 'Repository token was already registered')
        indexed = {**self.header, 'version': 2, 'receipt_tokens': [*tokens, token]}
        save_control(self.control / 'repository.json', indexed, 128 * 1024)
        self.header = indexed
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
        if old['kind'] in ('inference', 'apply', 'check') and old['expected_resources'] != value['expected_resources']:
            fail('evidence_conflict', 'Immutable build resources changed')
        if old['status'] in TERMINAL and old != value:
            fail('evidence_conflict', 'Terminal repository receipt is immutable')
        if value['status'] in TERMINAL and value['process_state'] not in ('not_started', 'stopped'):
            fail('repository_uncertain', 'Stopped-process proof is required')
        save_control(self.control / 'mutations' / (value['token'] + '.json'), value, 16 * 1024)


class RootOwnership:
    """Immutable root identity and bounded namespace validation, never adoption."""
    def __init__(self, root):
        self.root = Path(root)

    def preview(self, *, recovering_receipt=None, removed_workspace=None):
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
        repo = repository_header(bounded_json(creator / 'repository.json', 128 * 1024))
        receipt = repository_receipt(bounded_json(creator / 'mutations' / (header['creation_token'] + '.json'), 16384))
        if (repo['repository_id'] != header['creator_repository_id']
                or repo['common_git_dir'] != header['creator_common_git_dir']
                or receipt['repository_id'] != repo['repository_id']
                or receipt['status'] not in TERMINAL and receipt != recovering_receipt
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
                elif not slot.get('removed', False) and slot['workspace_id'] != removed_workspace:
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


class WorkspaceOwners:
    """Repository owner is already held; acquire root/workspace before session state."""
    def __init__(self, repository, root, workspace_id):
        self.repository, self.root, self.workspace_id = repository, Path(root), workspace_id
        self.root_lock = self.workspace_lock = None

    def __enter__(self):
        if not self.repository.lock:
            fail('ownership_mismatch', 'Repository must be owned before the work root')
        native_path(self.root)
        uuid_hex(self.workspace_id)
        try:
            for key, path in (
                    ('root_lock', self.root / '.duet-root.lock'),
                    ('workspace_lock', self.repository.common / ('duet-workspace-' + self.workspace_id + '.lock'))):
                if path.exists() or path.is_symlink():
                    native_path(path, directory=False)
                setattr(self, key, FileLock(path))
            return self
        except OSError as exc:
            self.__exit__(None, None, None)
            raise PlanningError('workspace_busy', 'Work root or workspace has another owner') from exc
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def __exit__(self, *args):
        for key in ('workspace_lock', 'root_lock'):
            lock = getattr(self, key)
            if lock is not None:
                lock.close()
                setattr(self, key, None)


class WorkspaceService(CleanupControls, RecoveryControls, CaptureControls, PlanningService):
    """Real agent dispatch and accepted-work integration are deliberately absent."""

    def envelope(self, state, result):
        return {'schema_version': 1, 'session_id': state['session_id'],
                'state_version': state['state_version'], 'result': result,
                'real_builder_available': False, 'project_execution_complete': False,
                'limitations': ['Trusted local host; worktrees are not OS sandboxes']}

    def show(self):
        from ..session import usage_summary
        state = self._current()
        workspace = copy.deepcopy(state.get('workspace_state', {'records': {}, 'candidates': {}, 'mutations': {}}))
        blockers, seen = [], set()
        for mutation in workspace['mutations'].values():
            if mutation['status'] not in TERMINAL:
                blockers.append({'code': 'workspace_uncertain', 'operation_id': mutation['operation_id'],
                    'workspace_id': mutation['workspace_id'], 'repository_token': mutation['repository_token'],
                    'cleanup_recorded': bool(mutation['process_evidence'].get('cleanup_receipt_digest'))})
        repositories = [(r['id'], r['repository']) for r in workspace['records'].values()]
        for mutation in workspace['mutations'].values():
            preconditions = mutation['resource_preconditions']
            if mutation['kind'] == 'create' and {'common_git_dir', 'object_format'} <= preconditions.keys():
                repositories.append((mutation['workspace_id'], preconditions))
        for workspace_id, repository in repositories:
            common = repository['common_git_dir']
            if common in seen:
                continue
            seen.add(common)
            try:
                observed = RepositoryCoordinator.observation(Path(common), repository['object_format'])
                if observed is not None:
                    for receipt in observed.receipts().values():
                        if receipt['status'] not in TERMINAL:
                            blockers.append({'code': 'repository_uncertain', 'repository_token': receipt['token'],
                                'session_id': receipt['session_id'], 'operation_id': receipt['operation_id'],
                                'workspace_id': receipt['workspace_id'], 'process_state': receipt['process_state'],
                                'cleanup_recorded': bool(receipt['process_evidence'].get('cleanup_receipt_digest'))})
            except (PlanningError, OSError) as exc:
                blockers.append({'code': exc.code if isinstance(exc, PlanningError) else 'ownership_mismatch',
                                 'workspace_id': workspace_id})
        history = []
        for operation_id, operation in state['operations'].items():
            response = operation['response']
            result = response.get('result') if isinstance(response, dict) else None
            if isinstance(result, dict) and {'reconciled', 'classification', 'mutation_operation_id'} <= result.keys():
                history.append({'operation_id': operation_id, 'state_version': response['state_version'],
                                **copy.deepcopy(result)})
        return self.envelope(state, {**workspace, 'blockers': blockers, 'live_inspection': False,
            'recovery': self.recovery_projection(state), 'reconciliations': history,
            'usage': {role: usage_summary(state, role) for role in ('codex', 'agy')}})

    def _create_gate(self, state, request):
        if request['expected_state_version'] != state['state_version']:
            raise PlanningError('stale_state', 'Inspect the current session version', current_state_version=state['state_version'])
        if not state['plan_approval']:
            fail('plan_approval_required', 'Approve the project plan first')
        if state['settings']['permissions']['read'] != 'allow' or state['settings']['permissions']['edit'] == 'deny':
            fail('permission_denied', 'Creation requires current read/edit permission')

    def _creation_preview(self, state, request, git):
        self._create_gate(state, request)
        run, _ = self.authorized(state, request['run_id'], request['task_id'], git)
        wid = uuid_hex(request['workspace_id'])
        normalized = policy_base(request['policy'], git.tree)
        root = Path(normalized['work_root'])
        for other in (self.store.root, git.project):
            if root.is_relative_to(other) or other.is_relative_to(root):
                fail('scope_unavailable', 'Work root must not overlap source or session storage')
        RepositoryCoordinator.peek(git.common, git.object_format)
        snapshot = RootOwnership(root).preview()
        normalized['work_root'] = str(root)
        records = state.get('workspace_state', {}).get('records', {})
        if wid in records or any(r['run_id'] == run['id'] and r['task_id'] == request['task_id']
                                and r['lifecycle'] != 'removed' for r in records.values()):
            fail('workspace_exists', 'This task or workspace identifier already has a retained workspace')
        if len(records) >= 32:
            fail('quota_exceeded', 'Workspace record quota reached')
        slots = root / '.duet-ownership'
        if slots.exists() and sum(1 for _ in slots.iterdir()) >= 1024:
            fail('quota_exceeded', 'Work-root slot quota reached')
        target = root / ('w-' + wid)
        ref = 'refs/heads/duet/' + state['session_id'] + '/' + wid
        if target.exists() or target.is_symlink() or ref in git.refs() or (slots / (wid + '.json')).exists():
            fail('resource_conflict', 'Proposed task path, ref or slot is already occupied')
        summary = {'session_id': state['session_id'], 'run_id': run['id'], 'task_id': request['task_id'],
            'workspace_id': wid, 'policy': normalized, 'root': snapshot, 'path': str(target), 'task_ref': ref,
            'project_root': str(git.project), 'common_git_dir': str(git.common),
            'repository_directory_identity': native_path(git.common), 'base_commit': git.base,
            'project_directory_identity': native_path(git.project),
            'starting_ref': git.starting_ref, 'object_format': git.object_format,
            'profile_version': 'workspace-git-v1', 'git_executable_identity': git.executable_digest,
            'configuration_digest': git.configuration_digest, 'approval_id': run['approval_id'],
            'approved_digest': run['approved_digest'], 'settings_digest': digest(state['settings']),
            'context_digest': digest(state['source_context']), 'tracked_file_count': len(git.tree),
            'permissions': {category: state['settings']['permissions'][category] for category in ('read', 'edit')},
            'effects': ['Copy the entire committed base into a separate task working copy',
                        'Create the named task branch, Git registration and Duet coordination metadata',
                        'Retain the working copy and branch; no agent, acceptance, integration or remote operation']}
        return {'summary': summary, 'confirmation_digest': digest(summary),
                'required_categories': ['read', 'edit'], 'blockers': []}

    def preview_create(self, request):
        fields(request, ('expected_state_version', 'run_id', 'task_id', 'workspace_id', 'policy'))
        integer(request['expected_state_version'], 0, 1000000)
        from .git import GitRepository
        state = self._current()
        self._create_gate(state, request)
        with GitRepository(Path(state['project_root'])) as git:
            return self.envelope(state, self._creation_preview(state, request, git))

    def create(self, request):
        identity = self._request('workspace.create', request,
            ('run_id', 'task_id', 'workspace_id', 'policy', 'confirmed_digest'))
        state = self._current()
        replayed = self._creation_replay(state, request, identity)
        if replayed is not None:
            return replayed
        self._create_gate(state, request)
        from .git import GitRepository
        with GitRepository(Path(state['project_root'])) as git:
            preview = self._creation_preview(state, request, git)
            if request['confirmed_digest'] != preview['confirmation_digest']:
                fail('stale_approval', 'Displayed workspace preparation changed')
            with RepositoryCoordinator(git.common, git.object_format, state['session_id'],
                    request['operation_id'], initialize=True) as repository:
                fresh = self._current()
                replayed = self._creation_replay(fresh, request, identity)
                if replayed is not None:
                    return replayed
                repository.require_clear()
                git._preflight()
                checked = self._creation_preview(fresh, request, git)
                if checked['confirmation_digest'] != request['confirmed_digest']:
                    fail('stale_approval', 'Workspace inputs changed while acquiring the repository')
                return self._create_owned(fresh, request, identity, checked, git, repository)

    @staticmethod
    def _creation_replay(state, request, identity):
        previous = state['operations'].get(request['operation_id'])
        if previous is not None:
            if previous['request_digest'] != identity:
                fail('operation_conflict', 'Operation ID was used for a different request')
            if previous['response'] is None:
                fail('workspace_uncertain', 'Operation is active or interrupted; inspect saved evidence')
            return copy.deepcopy(previous['response'])
        return None

    def _create_owned(self, state, request, identity, preview, git, repository):
        from .git import GitWorkspaceWriter
        summary = preview['summary']
        root = RootOwnership(Path(summary['policy']['work_root']))
        header = summary['root']['header']
        root_id = header['root_id'] if header else uuid.uuid4().hex
        journal = WorkspaceJournal(self.store, repository)
        stripped = {key: request[key] for key in ('operation_id', 'expected_state_version', 'confirmed_digest')}
        start_args = {'kind': 'create', 'workspace_id': request['workspace_id'], 'run_id': request['run_id'],
            'task_id': request['task_id'], 'root_id': root_id,
            'authority_digest': digest({'approval': summary['approval_id'], 'plan': summary['approved_digest'],
                                        'manifest': state['execution']['runs'][request['run_id']]['manifest_digest']}),
            'policy_digest': digest(summary['policy']), 'preconditions': summary, 'request_digest': identity}
        def build(owners, claimed_header):
            with GitWorkspaceWriter(git, journal, root.root, state['session_id'], request['workspace_id'], owners=owners) as writer:
                self._allocate_record(state, request, summary, claimed_header, repository, journal, writer)
                writer.create()
                writer.materialize()
                proof = writer.ownership()
                index_path = Path(proof['git_dir']) / 'index'
                native_path(index_path, directory=False)
                with index_path.open('rb') as stream:
                    raw = stream.read(4 * 1024 * 1024 + 1)
                if len(raw) > 4 * 1024 * 1024:
                    fail('workspace_uncertain', 'Owned index exceeds its bound')
                def attach(current):
                    record = current['workspace_state']['records'][request['workspace_id']]
                    record.update(lifecycle='ready', active_mutation_id=None,
                        worktree_git_dir=proof['git_dir'], registration_digest=digest(proof),
                        last_known_index_digest=hashlib.sha256(raw).hexdigest())
                return journal.finish({'workspace_id': request['workspace_id'], 'path': str(writer.path),
                    'task_ref': writer.ref, 'base_commit': git.base, 'root_id': root_id,
                    'repository_token': journal.token, 'lifecycle': 'ready'}, attach=attach)
        try:
            if header is None:
                # Root initialization has the documented repository->session exception.
                journal.start(stripped, **start_args)
                header = root.initialize(summary['root'], root_id, repository.header, state['session_id'],
                                         request['operation_id'], journal.token)
                journal.claim_root(header)
                with WorkspaceOwners(repository, root.root, request['workspace_id']) as owners:
                    return build(owners, header)
            with WorkspaceOwners(repository, root.root, request['workspace_id']) as owners:
                if root.preview() != summary['root']:
                    fail('stale_approval', 'Work-root identity changed')
                journal.start(stripped, **start_args)
                return build(owners, header)
        except BaseException as exc:
            saved = journal.saved_intent
            if journal.token is not None and not saved:
                try:
                    current = self._current()
                    saved = request['operation_id'] in current.get('workspace_state', {}).get('mutations', {})
                except (PlanningError, OSError):
                    saved = True
            if saved:
                try:
                    journal.uncertain('creation_interrupted')
                except (PlanningError, OSError, KeyError):
                    pass  # A split or failed save remains excluded; never erase it.
                if not isinstance(exc, (KeyboardInterrupt, SystemExit)):
                    raise PlanningError('workspace_uncertain', 'Creation did not finish; retain files and inspect saved state') from exc
            raise

    def _allocate_record(self, state, request, summary, header, repository, journal, writer):
        wid = request['workspace_id']
        slots = writer.root / '.duet-ownership'
        slots.mkdir(exist_ok=True, mode=0o700)
        native_path(slots)
        if sum(1 for _ in slots.iterdir()) >= 1024:
            fail('quota_exceeded', 'Work-root slot quota reached')
        git_common = repository.common
        slot = {'version': 1, 'root_id': header['root_id'], 'header_digest': digest(header),
            'workspace_id': wid, 'session_id': state['session_id'], 'run_id': request['run_id'],
            'task_id': request['task_id'], 'repository_id': repository.header['repository_id'],
            'common_git_dir': str(git_common), 'task_ref': writer.ref,
            'path': str(writer.path), 'creation_token': journal.token, 'nonce': uuid.uuid4().hex}
        slot_record(slot)
        with self.store.transaction() as current:
            mutation, _ = journal._matching(current)
            if len(current['workspace_state']['records']) >= 32 or wid in current['workspace_state']['records']:
                fail('quota_exceeded', 'Workspace record quota reached')
            save_control(slots / (wid + '.json'), slot, 8192, exclusive=True)
            repository_identity = {key: summary[key] for key in ('project_root', 'common_git_dir',
                'starting_ref', 'base_commit', 'object_format', 'git_executable_identity', 'profile_version', 'configuration_digest')}
            repository_identity.update(original_git_dir=str(git_common), repository_id=repository.header['repository_id'])
            record = {'id': wid, 'session_id': state['session_id'], 'run_id': request['run_id'], 'task_id': request['task_id'],
                'repository': repository_identity, 'policy': summary['policy'], 'policy_digest': mutation['policy_digest'],
                'authority_digest': mutation['authority_digest'], 'base_commit': summary['base_commit'],
                'current_parent': summary['base_commit'], 'task_ref': writer.ref, 'work_root': str(writer.root),
                'path': str(writer.path), 'worktree_git_dir': str(git_common / 'worktrees' / ('w-' + wid)),
                'registration_digest': '0'*64, 'ownership_digest': digest(slot),
                'created_operation_id': request['operation_id'], 'created_at': mutation['started_at'],
                'lifecycle': 'creating', 'candidate_ids': [], 'active_mutation_id': request['operation_id'],
                'last_known_index_digest': '0'*64, 'blockers': [], 'root_id': header['root_id'],
                'root_header_digest': digest(header), 'root_directory_identity': header['directory_identity']}
            current['workspace_state']['records'][wid] = record
            current['state_version'] += 1
            self.store.save(current)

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
        self.saved_intent = False

    def start(self, request, *, kind, workspace_id, run_id, task_id, root_id,
              authority_digest, policy_digest, preconditions, categories=('read', 'edit'), request_digest=None):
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
        identity = (digest({'command': 'workspace.' + kind, 'request': request, 'preconditions': preconditions})
                    if request_digest is None else request_digest)
        sha(identity)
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
            self.saved_intent = True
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
            if mutation['kind'] != 'remove':
                approved(state, run, state['source_context'])
            elif state['settings']['permissions']['read'] != 'allow':
                fail('permission_denied', 'Cleanup requires current read permission')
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

    def checkpoint(self, phase, **expected):
        """Persist known identities/phases without claiming a new process effect."""
        identifier(phase)
        if not set(expected) <= {'expected_tree', 'expected_commit', 'index_digest', 'index_synced'}:
            fail('invalid_input', 'Unknown workspace checkpoint identity')
        with self.store.transaction() as state:
            mutation, receipt = self._matching(state)
            if receipt['process_state'] not in ('not_started', 'stopped'):
                fail('workspace_uncertain', 'Cannot checkpoint an unresolved process')
            if receipt['process_state'] == 'stopped':
                self._cleanup(mutation)
            for key, value in expected.items():
                if key in ('expected_tree', 'expected_commit'):
                    record = state['workspace_state']['records'][mutation['workspace_id']]
                    object_id(value, record['repository']['object_format'])
                    if key in mutation and mutation[key] != value:
                        fail('evidence_conflict', 'Expected object identity is immutable')
                    mutation[key] = value
                receipt['expected_resources'][key] = value
            mutation['phase'] = phase
            state['state_version'] += 1
            self.store.save(state)
        receipt.update(phase=phase, updated_at=now())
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
            record = state['workspace_state']['records'].get(mutation['workspace_id'])
            if record and record['active_mutation_id'] == self.operation_id:
                record.update(lifecycle='uncertain', blockers=['workspace_uncertain'])
            state['state_version'] += 1
            self.store.save(state)
        receipt.update(status='uncertain', updated_at=now())
        self.repository.save_receipt(receipt)

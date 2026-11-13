"""Workspace controls and durable ownership. Native locks do not erase uncertainty."""
import json
import os
from pathlib import Path
import stat
import uuid

from ..platform import FileLock
from ..planning.models import PlanningError, digest, fail
from ..planning.service import PlanningService
from ..planning.service import now
from ..planning.store import atomic_bytes, read_json
from .models import (TERMINAL, absolute, object_id, policy, root_header, repository_header,
                     repository_receipt, slot_record, uuid_hex)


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

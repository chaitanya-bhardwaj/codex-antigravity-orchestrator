"""Short, nonblocking transactions over a private planning snapshot."""
import copy
import json
import os
import tempfile
from pathlib import Path
from contextlib import contextmanager

from ..platform import FileLock
from ..state import atomic_json
from .models import PlanningError, content, digest, fields, identifier, integer, plan, settings, string


MAX_STATE = 4 * 1024 * 1024


def read_json(path, limit=MAX_STATE):
    with Path(path).open('rb') as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise PlanningError('invalid_input', 'JSON exceeds its size limit')
    try:
        return json.loads(raw.decode('utf-8-sig'), parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
    except (ValueError, UnicodeError) as exc:
        raise PlanningError('invalid_input', 'Invalid JSON text') from exc


def validate(value):
    try:
        if not isinstance(value, dict) or value.get('schema_version') not in (1, 2, 3, 4) or type(value['schema_version']) is not int:
            raise PlanningError('unsupported_schema', 'Unsupported planning snapshot schema')
        fields(value, ('schema_version', 'session_id', 'project_id', 'state_version', 'plan_revision',
                       'brief', 'project_root', 'project_kind', 'selected_files', 'settings', 'source_context',
                       'planning_consent', 'plan', 'answers', 'attempts', 'usage', 'retired_ids',
                       'plan_approval', 'approval_history', 'operations', 'events', 'created_at',
                       *(('execution',) if value['schema_version'] >= 2 else ()),
                       *(('workspace_state',) if value['schema_version'] >= 3 else ()),
                       *(('build_state',) if value['schema_version'] == 4 else ())))
        integer(value['state_version'], 0, 1000000)
        integer(value['plan_revision'], 0, 1000000)
        for key in ('session_id', 'project_id'):
            identifier(value[key])
        string(value['project_root'], 4096)
        string(value['brief'])
        string(value['project_kind'], 128)
        if not isinstance(value['source_context'], dict):
            raise ValueError('Invalid context')
        if settings(value['settings']) != value['settings']:
            raise ValueError('Unresolved settings')
        if value['plan'] is not None:
            plan(value['plan'])
        if not all(isinstance(value[key], dict) for key in ('answers', 'attempts', 'usage', 'operations')):
            raise ValueError('Invalid snapshot collections')
        if not all(isinstance(value[key], list) for key in ('selected_files', 'retired_ids', 'approval_history', 'events')):
            raise ValueError('Invalid snapshot collections')
        for role in ('codex', 'agy'):
            integer(value['usage'][role], 0, 10000)
        fields(value['usage'], ('codex', 'agy'))
        if len(value['operations']) > 1024 or len(value['attempts']) > 256:
            raise ValueError('Session record quota reached')
        for key, operation in value['operations'].items():
            identifier(key)
            fields(operation, ('request_digest', 'response'))
        for key, attempt in value['attempts'].items():
            identifier(key)
            fields(attempt, ('id', 'operation_id', 'request_digest', 'input_digest', 'input_revision',
                             'status', 'reservation', 'created_at'), ('completed_at', 'reason', 'usage', 'retry_of', 'prompt_identity', 'adapter_identity'))
            if attempt['id'] != key or attempt['operation_id'] not in value['operations']:
                raise ValueError('Invalid attempt ownership')
            if attempt['status'] not in ('reserved', 'running', 'completed', 'completed-stale', 'failed', 'uncertain'):
                raise ValueError('Invalid attempt status')
        if value['schema_version'] >= 2:
            from ..execution.models import validate_execution
            validate_execution(value)
        if value['schema_version'] >= 3:
            from ..workspaces.models import validate_workspaces
            validate_workspaces(value)
        if value['schema_version'] == 4:
            from ..builds.models import validate_builds
            validate_builds(value)
        from ..session import validate_accounting
        validate_accounting(value)
        approval = value['plan_approval']
        if approval is not None and (approval['digest'] != digest(content(value)) or approval['plan_revision'] != value['plan_revision']):
            raise ValueError('Approval does not bind current content')
    except (KeyError, TypeError, ValueError) as exc:
        if isinstance(exc, PlanningError) and exc.code == 'unsupported_schema':
            raise
        raise PlanningError('invalid_state', 'Malformed planning snapshot; preserve it for inspection') from exc
    return value


class Store:
    def __init__(self, directory):
        self.root = Path(directory).resolve()
        self.path = self.root / 'state.json'

    @contextmanager
    def transaction(self, *, create=False):
        if create:
            self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        try:
            lock = FileLock(self.root / 'session.lock')
        except OSError as exc:
            raise PlanningError('session_busy', 'Session lock unavailable') from exc
        try:
            if self.path.exists():
                try:
                    value = validate(read_json(self.path))
                except PlanningError as exc:
                    if exc.code == 'invalid_input':
                        raise PlanningError('invalid_state', 'Unreadable snapshot; preserve it for inspection') from exc
                    raise
            elif create:
                value = None
            else:
                raise PlanningError('invalid_state', 'Planning session does not exist')
            if value is not None:
                project = Path(value['project_root']).resolve()
                if self.root.is_relative_to(project) or project.is_relative_to(self.root):
                    raise PlanningError('scope_unavailable', 'Session storage must not overlap project inputs')
            yield copy.deepcopy(value)
        finally:
            lock.close()

    def save(self, value):
        validate(value)
        # Match atomic_json's actual encoding/indentation, including escaped Unicode.
        if len((json.dumps(value, indent=2) + '\n').encode('utf-8')) > MAX_STATE:
            raise PlanningError('invalid_input', 'Session snapshot exceeds its size limit')
        atomic_json(self.path, value)

    def upgrade(self, state):
        """Called under session.lock, before the single upgraded snapshot save."""
        if state['schema_version'] in (2, 3, 4):
            return
        original = self.path.read_bytes()
        backup = self.root / 'state.schema1.backup.json'
        if backup.exists():
            if backup.read_bytes() != original:
                raise PlanningError('upgrade_conflict', 'Schema backup differs; preserve for inspection')
        else:
            atomic_bytes(backup, original)
        state['schema_version'] = 2
        state['execution'] = {'runs': {}, 'actions': {}, 'attempts': {}}

    def upgrade_workspaces(self, state):
        """Caller holds session.lock; backup precedes the single schema-3 save."""
        if state['schema_version'] in (3, 4):
            return
        if state['schema_version'] != 2:
            raise PlanningError('invalid_state', 'Workspace creation needs an execution run')
        original = self.path.read_bytes()
        backup = self.root / 'state.schema2.backup.json'
        if backup.exists():
            if backup.read_bytes() != original:
                raise PlanningError('upgrade_conflict', 'Schema backup differs; preserve for inspection')
        else:
            atomic_bytes(backup, original)
        state['schema_version'] = 3
        state['workspace_state'] = {'records': {}, 'candidates': {}, 'mutations': {}}

    def upgrade_builds(self, state):
        """Caller holds session.lock; preserve a schema-3 snapshot before upgrade."""
        if state['schema_version'] == 4:
            return
        if state['schema_version'] != 3:
            raise PlanningError('invalid_state', 'Build storage requires workspace schema 3')
        original = self.path.read_bytes()
        # Upgrades are distinct saved boundaries. Do not label an on-disk schema-1
        # or schema-2 snapshot as a schema-3 backup after in-memory-only upgrades.
        if validate(read_json(self.path))['schema_version'] != 3:
            raise PlanningError('invalid_state', 'Save the workspace upgrade before build upgrade')
        backup = self.root / 'state.schema3.backup.json'
        if backup.exists():
            if backup.read_bytes() != original:
                raise PlanningError('upgrade_conflict', 'Schema backup differs; preserve for inspection')
        else:
            atomic_bytes(backup, original)
        from ..builds.models import empty_build_state
        state['schema_version'] = 4
        state['build_state'] = empty_build_state()


def atomic_bytes(path, raw):
    fd, name = tempfile.mkstemp(prefix='.backup-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
        if os.name != 'nt':
            directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
    finally:
        if os.path.exists(name):
            os.unlink(name)

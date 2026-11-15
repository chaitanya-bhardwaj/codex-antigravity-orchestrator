"""Exact local candidate controls; no acceptance, agents or integration."""
import copy
import hashlib
import os
from pathlib import Path
import time
import uuid

from ..planning.models import PlanningError, digest, fail, fields, integer
from ..planning.service import now
from .models import portable_path, slot_record, uuid_hex


class CaptureControls:
    def _workspace(self, state, workspace_id):
        uuid_hex(workspace_id)
        try:
            return state['workspace_state']['records'][workspace_id]
        except KeyError as exc:
            raise PlanningError('invalid_input', 'Unknown task workspace') from exc

    def _workspace_proof(self, state, record, git, *, recovering_receipt=None):
        from .service import RootOwnership, RepositoryCoordinator, bounded_json, native_path
        origin = state['workspace_state']['mutations'][record['created_operation_id']]['resource_preconditions']
        if (origin.get('repository_directory_identity') != native_path(git.common)
                or origin.get('project_directory_identity') != native_path(git.project)):
            fail('ownership_mismatch', 'Original repository directory identity changed')
        root = Path(record['work_root'])
        snapshot = RootOwnership(root).preview(recovering_receipt=recovering_receipt)
        header = snapshot['header']
        if (header is None or header['root_id'] != record['root_id']
                or digest(header) != record['root_header_digest']
                or snapshot['directory_identity'] != record['root_directory_identity']):
            fail('ownership_mismatch', 'Task work root differs from its saved identity')
        slot = slot_record(bounded_json(root / '.duet-ownership' / (record['id'] + '.json'), 8192))
        repository = RepositoryCoordinator(git.common, git.object_format, state['session_id'], 'inspect')
        from .models import repository_header
        repository.header = repository_header(bounded_json(repository.control / 'repository.json', 128 * 1024))
        receipt = repository.receipt(slot['creation_token'])
        if (digest(slot) != record['ownership_digest'] or slot.get('removed', False)
                or any(slot[key] != record[key] for key in ('session_id', 'run_id', 'task_id', 'task_ref', 'path'))
                or slot['repository_id'] != record['repository']['repository_id']
                or slot['common_git_dir'] != str(git.common)
                or repository.header['repository_id'] != slot['repository_id']
                or repository.header['common_git_dir'] != str(git.common)
                or repository.header['object_format'] != git.object_format
                or receipt['kind'] != 'create'
                or receipt['status'] != 'completed' and receipt != recovering_receipt
                or receipt['session_id'] != state['session_id'] or receipt['session_root'] != str(self.store.root)
                or receipt['workspace_id'] != record['id']
                or receipt['operation_id'] != record['created_operation_id']):
            fail('ownership_mismatch', 'Task slot or originating session receipt differs')
        if (str(git.common) != record['repository']['common_git_dir']
                or git.object_format != record['repository']['object_format']
                or git.configuration_digest != record['repository']['configuration_digest']
                or git.executable_digest != record['repository']['git_executable_identity']):
            fail('ownership_mismatch', 'Repository or controlled profile differs from the saved task')
        return {'root_header_digest': digest(header), 'slot_digest': digest(slot)}

    def inspect(self, request):
        fields(request, ('workspace_id',))
        state = self._current()
        record = self._workspace(state, request['workspace_id'])
        result = {'workspace_id': record['id'], 'base_commit': record['base_commit'],
            'current_parent': record['current_parent'], 'path': record['path'], 'task_ref': record['task_ref'],
            'lifecycle': record['lifecycle'], 'candidates': [copy.deepcopy(state['workspace_state']['candidates'][cid])
                for cid in record['candidate_ids']], 'inspection_complete': False,
            'active_mutation_id': record['active_mutation_id'],
            'recovery': self.recovery_projection(state, record['id']),
            'authority_current': False, 'owner_status': 'unverified', 'changed_paths': None,
            'changes_from_base': None, 'blockers': []}
        if state['settings']['permissions']['read'] != 'allow':
            fail('permission_denied', 'Inspection requires current read permission')
        from .git import GitRepository
        from .service import RepositoryCoordinator
        try:
            with GitRepository(Path(state['project_root']), require_clean=False) as git:
                if record['lifecycle'] == 'removed':
                    self._inspect_removed(state, record, git)
                    result.update(inspection_complete=True, owner_status='removed_verified', live_working_copy=False)
                    return self.envelope(state, result)
                self._workspace_proof(state, record, git)
                observed = git.inspect_workspace(record)
                result.update(inspection_complete=True, owner_status='verified', live_working_copy=True,
                    changed_paths=list(observed['changes']), changes=observed['changes'],
                    changes_from_base=observed['changes_from_base'],
                    index_digest=observed['index_digest'], ignored_paths=observed['ignored_paths'],
                    registration=observed['registration'])
                try:
                    RepositoryCoordinator.peek(git.common, git.object_format)
                    git.require_clean = True
                    git._preflight()
                    if git.base != record['base_commit'] or git.starting_ref != record['repository']['starting_ref']:
                        fail('stale_context', 'Starting branch changed')
                    self.authorized(state, record['run_id'], record['task_id'], git)
                    result['authority_current'] = record['lifecycle'] == 'ready'
                except PlanningError as exc:
                    result['blockers'].append({'code': exc.code})
        except (PlanningError, OSError) as exc:
            result['blockers'].append({'code': exc.code if isinstance(exc, PlanningError) else 'ownership_mismatch'})
        return self.envelope(state, result)

    def _capture_preview(self, state, request, git):
        from .service import RepositoryCoordinator
        self._create_gate(state, request)
        record = self._workspace(state, request['workspace_id'])
        if record['lifecycle'] != 'ready':
            fail('workspace_uncertain', 'Task workspace is not ready for capture')
        if git.base != record['base_commit'] or git.starting_ref != record['repository']['starting_ref']:
            fail('stale_context', 'Starting branch differs from the approved workspace base')
        RepositoryCoordinator.peek(git.common, git.object_format)
        ownership = self._workspace_proof(state, record, git)
        observed = git.inspect_workspace(record)
        changes = observed['changes']
        if len(changes) > 32:
            fail('quota_exceeded', 'Capture exceeds its changed-path bound')
        if observed['ignored_paths']:
            fail('scope_unavailable', 'Ignored task files block capture')
        policy = record['policy']
        for name, item in changes.items():
            portable_path(name)
            if (name not in set(policy['edit_paths']) | set(policy['new_paths'])
                    or item['kind'] == 'delete' and name not in policy['delete_paths']):
                fail('scope_unavailable', 'Task changes exceed the approved path policy')
        categories = ['read', 'edit', 'commit']
        if any(item['kind'] == 'delete' for item in changes.values()):
            categories.append('delete')
        if policy['candidate_commits'] == 'deny' or any(state['settings']['permissions'][c] == 'deny' for c in categories):
            fail('permission_denied', 'Current settings deny candidate capture')
        self.authorized(state, record['run_id'], record['task_id'], git)
        if len(state['workspace_state']['candidates']) >= 256 and changes:
            fail('quota_exceeded', 'Candidate history quota reached')
        summary = {'session_id': state['session_id'], 'workspace_id': record['id'],
            'run_id': record['run_id'], 'task_id': record['task_id'], 'base_commit': record['base_commit'],
            'current_parent': record['current_parent'], 'task_ref': record['task_ref'], 'path': record['path'],
            'root_id': record['root_id'], 'ownership': ownership, 'policy_digest': record['policy_digest'],
            'authority_digest': record['authority_digest'], 'configuration_digest': git.configuration_digest,
            'git_executable_identity': git.executable_digest, 'profile_version': 'workspace-git-v1',
            'settings_digest': digest(state['settings']), 'required_categories': categories,
            'permissions': {c: state['settings']['permissions'][c] for c in categories},
            'candidate_commits': policy['candidate_commits'], 'observed': observed,
            'attribution': {'name': 'Duet', 'email': 'checkpoint@duet.invalid'},
            'effects': ['Save exact allowed bytes as an unreviewed one-parent candidate',
                'Update only the owned task ref and conditionally synchronize its index',
                'No agent calls, acceptance, integration, source changes or publication']}
        return {'summary': summary, 'confirmation_digest': digest(summary), 'changed_paths': list(changes),
                'required_categories': categories, 'blockers': []}

    def preview_capture(self, request):
        fields(request, ('workspace_id', 'expected_state_version'))
        integer(request['expected_state_version'], 0, 1000000)
        state = self._current()
        self._create_gate(state, request)
        from .git import GitRepository
        with GitRepository(Path(state['project_root'])) as git:
            return self.envelope(state, self._capture_preview(state, request, git))

    def capture(self, request):
        identity = self._request('workspace.capture', request, ('workspace_id', 'confirmed_digest'))
        state = self._current()
        replay = self._creation_replay(state, request, identity)
        if replay is not None:
            return replay
        self._create_gate(state, request)
        from .git import GitRepository
        from .service import RepositoryCoordinator, WorkspaceOwners
        with GitRepository(Path(state['project_root'])) as git:
            preview = self._capture_preview(state, request, git)
            if preview['confirmation_digest'] != request['confirmed_digest']:
                fail('stale_approval', 'Task content or capture authority changed after preview')
            record = self._workspace(state, request['workspace_id'])
            with RepositoryCoordinator(git.common, git.object_format, state['session_id'], request['operation_id']) as repository:
                fresh = self._current()
                replay = self._creation_replay(fresh, request, identity)
                if replay is not None:
                    return replay
                repository.require_clear()
                with WorkspaceOwners(repository, record['work_root'], record['id']) as owners:
                    git._preflight()
                    fresh = self._current()
                    checked = self._capture_preview(fresh, request, git)
                    if checked['confirmation_digest'] != request['confirmed_digest']:
                        fail('stale_approval', 'Task changed while acquiring capture ownership')
                    return self._capture_owned(fresh, request, identity, checked, git, repository, owners)

    def _capture_owned(self, state, request, identity, preview, git, repository, owners):
        from .service import WorkspaceJournal, native_path, save_control
        from .git import GitWorkspaceWriter
        record = self._workspace(state, request['workspace_id'])
        summary = preview['summary']
        captured = summary['observed']
        journal = WorkspaceJournal(self.store, repository)
        cid = uuid.uuid4().hex
        seconds = int(time.time())
        attribution = {'GIT_AUTHOR_NAME': 'Duet', 'GIT_COMMITTER_NAME': 'Duet',
            'GIT_AUTHOR_EMAIL': 'checkpoint@duet.invalid', 'GIT_COMMITTER_EMAIL': 'checkpoint@duet.invalid',
            'GIT_AUTHOR_DATE': str(seconds) + ' +0000', 'GIT_COMMITTER_DATE': str(seconds) + ' +0000'}
        message = 'Duet candidate ' + record['id'] + '/' + cid + '\n'
        preconditions = {**summary, 'candidate_id': cid, 'attribution': attribution, 'message': message}
        stripped = {k: request[k] for k in ('operation_id', 'expected_state_version', 'confirmed_digest')}
        try:
            journal.start(stripped, kind='capture', workspace_id=record['id'], run_id=record['run_id'],
                task_id=record['task_id'], root_id=record['root_id'], authority_digest=record['authority_digest'],
                policy_digest=record['policy_digest'], preconditions=preconditions,
                categories=preview['required_categories'], request_digest=identity)
            if not captured['changes']:
                return journal.finish({'workspace_id': record['id'], 'no_change': True,
                    'repository_token': journal.token, 'candidate_id': None}, status='no_change')
            with self.store.transaction() as current:
                journal._matching(current)
                current['workspace_state']['records'][record['id']].update(
                    lifecycle='capturing', active_mutation_id=request['operation_id'])
                current['state_version'] += 1
                self.store.save(current)
            # Bytes are operation-private, captured once and checked against the displayed identities.
            manifest = {}
            for n, (name, item) in enumerate(captured['changes'].items()):
                if item['kind'] == 'delete':
                    continue
                path = Path(record['path']) / name
                if native_path(path, directory=False) != item['file_identity']:
                    fail('stale_context', 'Captured file identity changed')
                with path.open('rb') as stream:
                    raw = stream.read(8 * 1024 * 1024 + 1)
                if len(raw) != item['size'] or hashlib.sha256(raw).hexdigest() != item['sha256']:
                    fail('stale_context', 'Captured bytes changed')
                target = journal.artifacts / ('content-' + str(n))
                with target.open('xb') as stream:
                    stream.write(raw)
                    stream.flush()
                    os.fsync(stream.fileno())
                manifest[name] = target.name
            save_control(journal.artifacts / 'manifest.json', manifest, 32768, exclusive=True)
            with GitWorkspaceWriter(git, journal, record['work_root'], state['session_id'], record['id'], owners=owners) as writer:
                tree, commit = writer.candidate(record, captured, manifest, attribution, message)
                if self._workspace_proof(state, record, git) != summary['ownership']:
                    fail('ownership_mismatch', 'Task ownership changed before publication')
                if git.inspect_workspace(record) != captured:
                    fail('stale_context', 'Task changed before candidate publication')
                writer.publish(record, commit)
                index_digest = writer.sync_index(record, captured['index_digest'])
                advanced = {**record, 'current_parent': commit}
                observed = git.inspect_workspace(advanced)
                self._workspace_proof(state, record, git)
                if observed['changes'] or observed['inventory_digest'] != captured['inventory_digest']:
                    fail('stale_context', 'Task files changed during candidate publication')
                candidate = {'id': cid, 'workspace_id': record['id'], 'run_id': record['run_id'],
                    'task_id': record['task_id'], 'original_base': record['base_commit'],
                    'parent_commit': record['current_parent'], 'commit_id': commit, 'tree_id': tree,
                    'content_digest': digest(captured['changes']), 'changed_paths': list(captured['changes']),
                    'operation_id': request['operation_id'], 'created_at': now(), 'review_status': 'unreviewed'}
                def attach(current):
                    saved = current['workspace_state']['records'][record['id']]
                    if saved['current_parent'] != record['current_parent'] or saved['active_mutation_id'] != request['operation_id']:
                        fail('evidence_conflict', 'Candidate association changed')
                    current['workspace_state']['candidates'][cid] = candidate
                    saved['candidate_ids'].append(cid)
                    saved.update(current_parent=commit, lifecycle='ready', active_mutation_id=None,
                        last_known_index_digest=index_digest, registration_digest=digest(observed['registration']))
                return journal.finish({'workspace_id': record['id'], 'candidate_id': cid, 'commit_id': commit,
                    'tree_id': tree, 'parent_commit': record['current_parent'], 'review_status': 'unreviewed',
                    'repository_token': journal.token, 'no_change': False}, attach=attach)
        except BaseException as exc:
            if journal.saved_intent:
                try:
                    journal.uncertain('capture_interrupted')
                except (PlanningError, OSError, KeyError):
                    pass
                if not isinstance(exc, (KeyboardInterrupt, SystemExit)):
                    raise PlanningError('workspace_uncertain', 'Capture interrupted; retain resources and inspect evidence') from exc
            raise

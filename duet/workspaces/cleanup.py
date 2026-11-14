"""Confirmed clean working-copy teardown; preserve refs, candidates and user work."""
import copy
from pathlib import Path

from ..planning.models import PlanningError, digest, fail, fields, integer
from .models import agent_exclusion, slot_record, task_exclusion


class CleanupControls:
    def _inspect_removed(self, state, record, git):
        from .service import RepositoryCoordinator
        matching = [m for m in state['workspace_state']['mutations'].values()
                    if m['workspace_id'] == record['id'] and m['kind'] == 'remove' and m['status'] == 'completed']
        if len(matching) != 1:
            fail('ownership_mismatch', 'Removed workspace has no unique completed teardown')
        repository = RepositoryCoordinator.observation(git.common, git.object_format)
        if repository is None:
            fail('ownership_mismatch', 'Removed repository metadata is unavailable')
        receipt = repository.receipt(matching[0]['repository_token'])
        self._classify_removed(state, matching[0], receipt, git)

    def _removal_authorized(self, state, record, *, owning_operation=None):
        permissions = state['settings']['permissions']
        if permissions['read'] != 'allow' or permissions['delete'] == 'deny':
            fail('permission_denied', 'Cleanup requires current read/delete authority')
        task_exclusion(state, record['run_id'], record['task_id'], owning_operation=owning_operation)
        agent_exclusion(state, record['run_id'], record['task_id'])
        if owning_operation is not None:
            mutation = state['workspace_state']['mutations'].get(owning_operation)
            if (not mutation or mutation['kind'] != 'remove' or mutation['workspace_id'] != record['id']
                    or record['active_mutation_id'] != owning_operation):
                fail('workspace_uncertain', 'Cleanup does not own this workspace mutation')
        elif record['lifecycle'] != 'ready':
            fail('workspace_uncertain', 'Only a ready inactive workspace can be removed')

    def _removal_preview(self, state, request, git):
        from .service import RepositoryCoordinator, bounded_json
        if request['expected_state_version'] != state['state_version']:
            fail('stale_state', 'Inspect the current session version')
        record = self._workspace(state, request['workspace_id'])
        self._removal_authorized(state, record)
        RepositoryCoordinator.peek(git.common, git.object_format)
        ownership = self._workspace_proof(state, record, git)
        observed = git.inspect_workspace(record)
        if observed['changes'] or observed['ignored_paths']:
            fail('workspace_dirty', 'Cleanup refuses tracked, untracked or ignored task changes')
        slot = slot_record(bounded_json(Path(record['work_root']) / '.duet-ownership' / (record['id'] + '.json'), 8192))
        summary = {'workspace_id': record['id'], 'run_id': record['run_id'], 'task_id': record['task_id'],
            'path': record['path'], 'work_root': record['work_root'], 'root_id': record['root_id'],
            'task_ref': record['task_ref'], 'current_parent': record['current_parent'],
            'ownership': ownership, 'slot': slot, 'observed': observed,
            'settings_digest': digest(state['settings']), 'permissions': {key: state['settings']['permissions'][key]
                for key in ('read', 'delete')}, 'policy_digest': record['policy_digest'],
            'effects': ['Unlock and normally remove only this clean owned task working copy',
                'Retain its task branch, candidates, root and tombstone history',
                'No source changes, discarded uncommitted files, force removal, branch deletion or pruning']}
        return {'summary': summary, 'confirmation_digest': digest(summary),
            'required_categories': ['read', 'delete'], 'blockers': []}

    def preview_remove(self, request):
        fields(request, ('workspace_id', 'expected_state_version'))
        integer(request['expected_state_version'], 0, 1000000)
        state = self._current()
        record = self._workspace(state, request['workspace_id'])
        self._removal_authorized(state, record)
        from .git import GitRepository
        with GitRepository(Path(state['project_root']), require_clean=False) as git:
            return self.envelope(state, self._removal_preview(state, request, git))

    def remove(self, request):
        identity = self._request('workspace.remove', request, ('workspace_id', 'confirmed_digest'))
        state = self._current()
        replay = self._creation_replay(state, request, identity)
        if replay is not None:
            return replay
        record = self._workspace(state, request['workspace_id'])
        self._removal_authorized(state, record)
        from .git import GitRepository, GitWorkspaceWriter
        from .service import RepositoryCoordinator, WorkspaceOwners, WorkspaceJournal
        with GitRepository(Path(state['project_root']), require_clean=False) as git:
            preview = self._removal_preview(state, request, git)
            if preview['confirmation_digest'] != request['confirmed_digest']:
                fail('stale_approval', 'Concrete cleanup resources changed after preview')
            with RepositoryCoordinator(git.common, git.object_format, state['session_id'], request['operation_id']) as repository:
                replay = self._creation_replay(self._current(), request, identity)
                if replay is not None:
                    return replay
                repository.require_clear()
                with WorkspaceOwners(repository, record['work_root'], record['id']) as owners:
                    state = self._current()
                    git._preflight()
                    checked = self._removal_preview(state, request, git)
                    if checked['confirmation_digest'] != request['confirmed_digest']:
                        fail('stale_approval', 'Cleanup scope changed while acquiring ownership')
                    journal = WorkspaceJournal(self.store, repository)
                    try:
                        stripped = {key: request[key] for key in ('operation_id', 'expected_state_version', 'confirmed_digest')}
                        journal.start(stripped, kind='remove', workspace_id=record['id'], run_id=record['run_id'],
                            task_id=record['task_id'], root_id=record['root_id'], authority_digest=record['authority_digest'],
                            policy_digest=record['policy_digest'], preconditions=checked['summary'],
                            categories=('read', 'delete'), request_digest=identity)
                        with self.store.transaction() as current:
                            journal._matching(current)
                            current['workspace_state']['records'][record['id']].update(
                                lifecycle='removing', active_mutation_id=request['operation_id'])
                            current['state_version'] += 1
                            self.store.save(current)
                        with GitWorkspaceWriter(git, journal, record['work_root'], state['session_id'],
                                record['id'], owners=owners) as writer:
                            writer.remove(record)
                            def attach(current):
                                self._attach_removed(current, record['id'], checked['summary']['slot'])
                            return journal.finish(self._removed_result(record, journal.token), attach=attach)
                    except BaseException as exc:
                        if journal.saved_intent:
                            try:
                                journal.uncertain('removal_interrupted')
                            except (PlanningError, OSError, KeyError):
                                pass
                            if not isinstance(exc, (KeyboardInterrupt, SystemExit)):
                                raise PlanningError('workspace_uncertain', 'Cleanup interrupted; retain evidence and inspect') from exc
                        raise

    @staticmethod
    def _removed_result(record, token):
        return {'workspace_id': record['id'], 'lifecycle': 'removed', 'retained_task_ref': record['task_ref'],
                'retained_commit': record['current_parent'], 'candidate_ids': list(record['candidate_ids']),
                'repository_token': token}

    def _attach_removed(self, state, workspace_id, original_slot):
        from .service import bounded_json, save_control
        record = state['workspace_state']['records'][workspace_id]
        path = Path(record['work_root']) / '.duet-ownership' / (workspace_id + '.json')
        current = slot_record(bounded_json(path, 8192))
        tombstone = {**copy.deepcopy(original_slot), 'removed': True}
        if current not in (original_slot, tombstone):
            fail('ownership_mismatch', 'Removal slot changed before tombstone attachment')
        if current != tombstone:
            save_control(path, tombstone, 8192)
        record.update(lifecycle='removed', active_mutation_id=None, blockers=[], ownership_digest=digest(tombstone))

    def _classify_removed(self, state, mutation, receipt, git):
        """Only complete matching absence is recoverable; never relock or retry."""
        from .service import RootOwnership, bounded_json, native_path, RepositoryCoordinator
        record = state['workspace_state']['records'][mutation['workspace_id']]
        original = mutation['resource_preconditions']
        if (record['current_parent'] != original['current_parent'] or record['task_ref'] != original['task_ref']
                or Path(record['path']).exists() or Path(record['path']).is_symlink()
                or Path(original['observed']['registration']['git_dir']).exists()
                or any(Path(r['worktree']).resolve() == Path(record['path']) for r in git.registrations())
                or git.refs().get(record['task_ref']) != original['current_parent']):
            fail('remove_incomplete', 'Removal is partial or conflicts with the saved owned resources')
        root = Path(record['work_root'])
        snapshot = RootOwnership(root).preview(removed_workspace=record['id'])
        if (digest(snapshot['header']) != record['root_header_digest']
                or snapshot['directory_identity'] != record['root_directory_identity']):
            fail('ownership_mismatch', 'Removed work-root identity changed')
        slot = slot_record(bounded_json(root / '.duet-ownership' / (record['id'] + '.json'), 8192))
        if slot not in (original['slot'], {**original['slot'], 'removed': True}):
            fail('ownership_mismatch', 'Removed workspace slot differs from the original scope')
        creator = RepositoryCoordinator.observation(git.common, git.object_format)
        if creator is None or creator.header['repository_id'] != receipt['repository_id']:
            fail('ownership_mismatch', 'Removal repository header differs from its saved receipt')
        origin = state['workspace_state']['mutations'][record['created_operation_id']]['resource_preconditions']
        if (native_path(git.common) != origin['repository_directory_identity']
                or native_path(git.project) != origin['project_directory_identity']
                or git.configuration_digest != record['repository']['configuration_digest']
                or git.executable_digest != record['repository']['git_executable_identity']):
            fail('ownership_mismatch', 'Original repository identity changed before teardown recovery')
        creation = creator.receipt(original['slot']['creation_token'])
        if creation['status'] != 'completed' or creation['session_root'] != str(self.store.root):
            fail('ownership_mismatch', 'Original workspace creator proof changed')
        git.read_tree(record['current_parent'])
        if mutation['status'] not in ('completed',) and mutation['phase'] != 'remove-worktree':
            fail('remove_incomplete', 'No completed matching removal phase is recorded')
        return ({'reconciled': True, 'classification': 'remove_completed', 'blockers': []},
                self._removed_result(record, mutation['repository_token']), None)

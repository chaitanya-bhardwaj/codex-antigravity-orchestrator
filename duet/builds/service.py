"""Prepare an approved task loop. No real agent or file/check dispatch exists."""
import copy
from pathlib import Path
import uuid

from ..planning.models import fields, identifier, integer, digest, fail
from ..planning.service import PlanningService, now
from ..session import usage_summary
from ..workspaces.git import GitRepository
from ..workspaces.models import uuid_hex, object_id
from ..workspaces.service import WorkspaceService, RepositoryCoordinator, WorkspaceOwners
from .adapters import capability_status
from .policy import normalize, criterion_ids, execution_risks


class BuildService(PlanningService):
    def envelope(self, state, result):
        return {'schema_version': 1, 'session_id': state['session_id'],
                'state_version': state['state_version'], 'result': result,
                'real_builder_available': False, 'project_execution_complete': False,
                'integration_available': False,
                'limitations': ['Preparation only; real execution unavailable',
                                'Trusted host; worktrees are not OS sandboxes']}

    def _preview(self, state, request, git):
        identifier(request['run_id'])
        identifier(request['task_id'])
        uuid_hex(request['workspace_id'])
        if request['expected_state_version'] != state['state_version']:
            fail('stale_state', 'Inspect the latest session version')
        run = state.get('execution', {}).get('runs', {}).get(request['run_id'])
        if run is None or request['task_id'] not in run['tasks']:
            fail('invalid_input', 'Unknown approved run/task')
        task = run['tasks'][request['task_id']]
        if task['dependency_ids']:
            fail('dependency_base_unavailable', 'Accepted dependency code has not been materialized')
        workspace = state.get('workspace_state', {}).get('records', {}).get(request['workspace_id'])
        if (workspace is None or workspace['run_id'] != run['id']
                or workspace['task_id'] != task['id']):
            fail('scope_unavailable', 'Workspace belongs to a different approved task')
        if any(loop['run_id'] == run['id'] and loop['task_id'] == task['id']
               for loop in state.get('build_state', {}).get('loops', {}).values()):
            fail('operation_conflict', 'An existing build loop owns this task')
        service = WorkspaceService(self.store.root)
        service.authorized(state, run['id'], task['id'], git)
        RepositoryCoordinator.peek(git.common, git.object_format)
        service._workspace_proof(state, workspace, git)
        observed = git.inspect_workspace(workspace)
        if (workspace['lifecycle'] != 'ready' or observed['changes']
                or observed['ignored_paths'] or observed['index_digest'] != workspace['last_known_index_digest']):
            fail('workspace_dirty', 'Prepare requires an owned clean retained workspace revision')
        policy = normalize(request['policy'])
        if any(path not in git.tree and path not in workspace['policy']['new_paths']
               for path in policy['read_paths']):
            fail('scope_unavailable', 'Read scope must name approved committed or new task files')
        controls = state['settings']['permissions']
        if any(controls[category] == 'deny' for category in ('read', 'edit')):
            fail('permission_denied', 'Build context or editing is explicitly denied')
        if policy['checks'] and controls['test'] == 'deny':
            fail('permission_denied', 'Configured checks are explicitly denied')
        risks = execution_risks(policy, controls)
        if workspace['candidate_ids']:
            candidate = state['workspace_state']['candidates'][workspace['candidate_ids'][-1]]
            revision = {'kind': 'candidate', 'candidate_id': candidate['id'],
                'commit': candidate['commit_id'], 'tree': candidate['tree_id'],
                'content_digest': candidate['content_digest']}
        else:
            _, commit = git._read(('cat-file', 'commit', workspace['base_commit']), limit=32768)
            first = commit.split(b'\n', 1)[0]
            if not first.startswith(b'tree '):
                fail('unsupported_repository', 'Retained commit has no exact tree identity')
            tree = first[5:].decode('ascii')
            object_id(tree, git.object_format)
            revision = {'kind': 'base', 'candidate_id': None, 'commit': workspace['base_commit'],
                        'tree': tree, 'content_digest': digest(git.tree)}
        summary = {'run_id': run['id'], 'task_id': task['id'], 'workspace_id': workspace['id'],
            'approval_id': run['approval_id'], 'approved_digest': run['approved_digest'],
            'settings_digest': run['settings_digest'], 'source_context_digest': run['context_digest'],
            'workspace_policy_digest': workspace['policy_digest'], 'policy': policy,
            'revision': revision, 'criteria': dict(zip(criterion_ids(task), task['acceptance_criteria'])),
            'models': copy.deepcopy(state['settings']['models']),
            'efforts': copy.deepcopy(state['settings']['efforts']),
            'permissions': copy.deepcopy(controls), 'workspace_policy': copy.deepcopy(workspace['policy']),
            'execution_risks': risks,
            'effects': ['Save a task loop and schema-3 backup; no agent call or target edit',
                        'Future calls/effects need current authority, capabilities, permissions and budget']}
        return {'summary': summary, 'confirmation_digest': digest(summary), 'dispatch_available': False,
                'capabilities': [capability_status('agy', 'build'), capability_status('codex', 'review')],
                'usage': {role: usage_summary(state, role) for role in ('codex', 'agy')}}

    def preview(self, request):
        fields(request, ('expected_state_version', 'run_id', 'task_id', 'workspace_id', 'policy'))
        integer(request['expected_state_version'], 0, 1000000)
        state = self._current()
        with GitRepository(Path(state['project_root'])) as git:
            return self.envelope(state, self._preview(state, request, git))

    def prepare(self, request):
        identity = self._request('build.prepare', request,
            ('run_id', 'task_id', 'workspace_id', 'policy', 'confirmed_digest'))
        state = self._current()
        replayed = self._replay(state, request['operation_id'], identity)
        if replayed is not None:
            return replayed
        with GitRepository(Path(state['project_root'])) as git:
            preview = self._preview(state, request, git)
            if request['confirmed_digest'] != preview['confirmation_digest']:
                fail('stale_approval', 'Displayed build preparation changed')
            workspace = state['workspace_state']['records'][request['workspace_id']]
            with RepositoryCoordinator(git.common, git.object_format,
                    state['session_id'], request['operation_id']) as repository:
                with WorkspaceOwners(repository, workspace['work_root'], workspace['id']):
                    git._preflight()
                    def change(current):
                        checked = self._preview(current, request, git)
                        if checked['confirmation_digest'] != request['confirmed_digest']:
                            fail('stale_approval', 'Build preparation changed during ownership acquisition')
                        if len(current.get('build_state', {}).get('loops', {})) >= 32:
                            fail('quota_exceeded', 'Build-loop quota reached')
                        self.store.upgrade_builds(current)
                        summary = checked['summary']
                        loop_id = uuid.uuid4().hex
                        loop = {key: copy.deepcopy(summary[key]) for key in
                            ('run_id', 'task_id', 'workspace_id', 'approval_id', 'approved_digest',
                             'settings_digest', 'source_context_digest', 'workspace_policy_digest', 'policy', 'revision')}
                        loop.update(id=loop_id, created_operation_id=request['operation_id'], created_at=now(),
                            confirmed_settings=copy.deepcopy(current['settings']), policy_digest=digest(loop['policy']),
                            stage='ready', latest_builder_step_id=None, proposal_id=None, check_ids=[], review_ids=[],
                            acceptance_id=None, acceptance_intent=None, inventory_artifact_id=None,
                            inventory_digest=None, blockers=[])
                        current['build_state']['loops'][loop_id] = loop
                        return {'loop_id': loop_id, 'dispatch_available': False}
                    return self._mutate('build.prepare', request, change,
                        ('run_id', 'task_id', 'workspace_id', 'policy', 'confirmed_digest'))

    def show(self):
        state = self._current()
        if state['settings']['permissions']['read'] != 'allow':
            fail('permission_denied', 'Build inspection requires current read permission')
        loops = copy.deepcopy(state.get('build_state', {}).get('loops', {}))
        repository_blockers = WorkspaceService(self.store.root).show()['result']['blockers']
        active = [effect['operation_id'] for effect in state.get('build_state', {}).get('effects', {}).values()
                  if effect['status'] not in ('completed', 'failed')]
        for loop in loops.values():
            workspace = state['workspace_state']['records'][loop['workspace_id']]
            blockers = ['build_uncertain'] if active else []
            if repository_blockers:
                blockers.append('repository_uncertain')
            if (state['plan_approval'] is None or state['plan_approval']['approval_id'] != loop['approval_id']
                    or digest(state['settings']) != loop['settings_digest']):
                blockers.append('stale_approval')
            if workspace['lifecycle'] != 'ready':
                blockers.append('workspace_unavailable')
            if workspace['current_parent'] != loop['revision']['commit']:
                blockers.append('stale_candidate')
            loop.update(blockers=blockers, blocked_by_effect_ids=list(active),
                        status='blocked' if blockers else loop['stage'])
        return self.envelope(state, {'loops': loops,
            'repository_blockers': repository_blockers,
            'effects': copy.deepcopy(state.get('build_state', {}).get('effects', {})),
            'usage': {role: usage_summary(state, role) for role in ('codex', 'agy')},
            'live_inspection': False, 'dispatch_available': False, 'project_execution_complete': False})

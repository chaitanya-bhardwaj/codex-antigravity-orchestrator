"""Internal build intent/receipt journal. No agent, command or file-write loader."""
import copy
from contextlib import contextmanager
from pathlib import Path
import uuid

from ..execution.models import approved, sha
from ..planning.models import PlanningError, digest, fail, identifier, integer
from ..planning.service import now
from ..planning.store import Store
from ..workspaces.git import GitRepository
from ..workspaces.models import uuid_hex, task_exclusion, agent_exclusion
from ..workspaces.service import (RepositoryCoordinator, WorkspaceOwners, WorkspaceService,
                                 bounded_json, save_control, native_path)
from .models import build_payload, effect_intent, effect_resources


def verify_saved_intent(session_root, session_id, operation_id, workspace_id,
                        request_digest, intent_digest, kind, resources, common):
    """Called under repository ownership, before registering a build receipt."""
    try:
        native_path(Path(session_root))
        store = Store(session_root)
        with store.transaction() as state:
            effect = state['build_state']['effects'][operation_id]
            workspace = state['workspace_state']['records'][workspace_id]
            intent = bounded_json(store.root / 'build-operations' / operation_id / 'intent.json', 128 * 1024)
            if (state['session_id'] != session_id or workspace['repository']['common_git_dir'] != str(common)
                    or effect['workspace_id'] != workspace_id or effect['request_digest'] != request_digest
                    or effect['kind'] != kind or effect['status'] != 'pending'
                    or effect['process_state'] != 'not_started' or effect['intent_digest'] != intent_digest
                    or digest(intent) != intent_digest or intent != effect_intent(effect)
                    or resources != effect_resources(effect)):
                fail('evidence_conflict', 'Repository receipt differs from its saved session intent')
    except (KeyError, OSError, ValueError, TypeError) as exc:
        raise PlanningError('evidence_conflict', 'Matching durable build intent is unavailable') from exc


class BuildJournal:
    """Trusted callers journal effects; only the caller's verified runner executes.

    Every method releases repository/root/workspace/session locks before returning.
    Uncertainty is durable and never interpreted as permission to retry. Inference
    and apply support intent only until their later executor/broker validators exist.
    """

    def __init__(self, service, loop_id, operation_id):
        uuid_hex(loop_id)
        identifier(operation_id)
        self.service, self.store = service, service.store
        self.loop_id, self.operation_id = loop_id, operation_id
        self.token = None
        self.artifacts = self.store.root / 'build-operations' / operation_id

    @contextmanager
    def _owned(self, *, existing=False, clean=False):
        state = self.service._current()
        loop = state.get('build_state', {}).get('loops', {}).get(self.loop_id)
        if loop is None:
            fail('invalid_input', 'Unknown prepared build loop')
        workspace = state['workspace_state']['records'][loop['workspace_id']]
        with GitRepository(Path(state['project_root']), require_clean=clean) as git:
            with RepositoryCoordinator(git.common, git.object_format, state['session_id'], self.operation_id) as repo:
                with WorkspaceOwners(repo, workspace['work_root'], workspace['id']):
                    if clean:
                        git._preflight()
                    WorkspaceService(self.store.root)._workspace_proof(state, workspace, git)
                    if not existing:
                        repo.require_clear()
                    yield git, repo, workspace

    def _authority(self, state, loop, git, *, own=None, kind=None):
        run = state['execution']['runs'][loop['run_id']]
        approved(state, run, git.source_context(state['selected_files']))
        task = run['tasks'][loop['task_id']]
        if task['dependency_ids']:
            fail('dependency_base_unavailable', 'Accepted dependency code is not materialized')
        if task['phase'] in ('accepted', 'cancelled'):
            fail('task_terminal', 'Task is terminal')
        if task['rejection_count'] >= task['next_escalation']:
            fail('escalation_required', 'Task awaits an escalation decision')
        task_exclusion(state, run['id'], task['id'], owning_operation=own)
        agent_exclusion(state, run['id'], task['id'])
        if loop['settings_digest'] != digest(state['settings']):
            fail('stale_approval', 'Build settings have changed')
        controls = state['settings']['permissions']
        categories = ('read', 'test') if kind == 'check' else ('read', 'edit') if kind == 'apply' else ('read',)
        if any(controls[category] != 'allow' for category in categories):
            fail('permission_denied' if any(controls[c] == 'deny' for c in categories) else 'permission_required',
                 'Current build effect categories are not allowed')

    def start(self, kind, payload, expected_state_version):
        build_payload(kind, payload)
        integer(expected_state_version, 0, 1000000)
        identity = digest({'command': 'build.effect', 'loop_id': self.loop_id,
            'operation_id': self.operation_id, 'kind': kind, 'payload': payload,
            'expected_state_version': expected_state_version})
        state = self.service._current()
        replay = self.service._replay(state, self.operation_id, identity)
        if replay is not None:
            return replay
        with self._owned(clean=True) as (git, repo, workspace):
            with self.store.transaction() as state:
                if expected_state_version != state['state_version']:
                    fail('stale_state', 'Session changed before effect preparation')
                loop = state['build_state']['loops'][self.loop_id]
                self._authority(state, loop, git, kind=kind)
                if len(state['build_state']['effects']) >= 256:
                    fail('quota_exceeded', 'Build effect quota reached')
                if len(state['operations']) >= 1024:
                    fail('quota_exceeded', 'Session operation quota reached')
                run = state['execution']['runs'][loop['run_id']]
                effect = {'operation_id': self.operation_id, 'loop_id': self.loop_id,
                    'run_id': loop['run_id'], 'task_id': loop['task_id'], 'workspace_id': workspace['id'],
                    'kind': kind, 'request_digest': identity,
                    'authority_digest': digest({'approval': run['approval_id'], 'plan': run['approved_digest'],
                                               'manifest': run['manifest_digest']}),
                    'policy_digest': loop['policy_digest'], 'payload': copy.deepcopy(payload),
                    'started_at': now(), 'status': 'pending', 'phase': 'intent', 'process_state': 'not_started',
                    'process_evidence': {}, 'result_digest': None, 'reason': None, 'completed_at': None}
                effect['intent_digest'] = digest(effect_intent(effect))
                effect['repository_token'] = digest({'session_id': state['session_id'],
                    'operation_id': self.operation_id, 'request_digest': identity})
                self.artifacts.mkdir(mode=0o700, parents=True, exist_ok=False)
                save_control(self.artifacts / 'intent.json', effect_intent(effect), 128 * 1024, exclusive=True)
                state['build_state']['effects'][self.operation_id] = effect
                state['operations'][self.operation_id] = {'request_digest': identity, 'response': None}
                state['state_version'] += 1
                self.store.save(state)
                self.token = effect['repository_token']
            token = repo.begin(session_id=state['session_id'], session_root=str(self.store.root),
                operation_id=self.operation_id, workspace_id=workspace['id'], request_digest=identity,
                intent_digest=effect['intent_digest'], kind=kind, expected_resources=effect_resources(effect))
            if token != self.token:
                fail('evidence_conflict', 'Build receipt differs from saved intent')
            return copy.deepcopy(effect)

    def _matching(self, state, repo):
        effect = state['build_state']['effects'][self.operation_id]
        self.token = effect['repository_token']
        receipt = repo.receipt(self.token)
        intent = bounded_json(self.artifacts / 'intent.json', 128 * 1024)
        if (effect['loop_id'] != self.loop_id or intent != effect_intent(effect)
                or digest(intent) != receipt['intent_digest']
                or receipt['session_id'] != state['session_id'] or receipt['session_root'] != str(self.store.root)
                or any(receipt[key] != effect[key] for key in
                       ('operation_id', 'request_digest', 'kind', 'workspace_id', 'status', 'phase', 'process_state', 'process_evidence'))
                or receipt['expected_resources'] != effect_resources(effect)
                or any(other['token'] != self.token and other['status'] not in ('completed', 'failed', 'no_change')
                       for other in repo.receipts().values())):
            fail('build_uncertain', 'Build journal evidence or repository stores disagree')
        return effect, receipt

    def before(self, command_digest, executable_digest):
        sha(command_digest)
        sha(executable_digest)
        with self._owned(existing=True, clean=True) as (git, repo, workspace):
            with self.store.transaction() as state:
                effect, receipt = self._matching(state, repo)
                if effect['kind'] != 'check':
                    fail('capability_unavailable', 'Inference and file-effect executors are not implemented')
                if effect['status'] != 'pending' or effect['process_state'] != 'not_started':
                    fail('build_uncertain', 'Effect was already launched or has uncertain outcome')
                self._authority(state, state['build_state']['loops'][self.loop_id], git,
                                own=self.operation_id, kind=effect['kind'])
                observed = git.inspect_workspace(workspace)
                loop = state['build_state']['loops'][self.loop_id]
                if (workspace['current_parent'] != loop['revision']['commit'] or observed['changes']
                        or observed['ignored_paths'] or observed['index_digest'] != workspace['last_known_index_digest']):
                    fail('check_content_changed', 'Check target differs from its retained revision')
                process = {'command_id': uuid.uuid4().hex, 'command_digest': command_digest,
                    'executable_digest': executable_digest, 'runner': 'duet-native-v1', 'profile': 'build-check-v1'}
                effect.update(status='running', phase='process', process_state='may_run', process_evidence=process)
                state['state_version'] += 1
                self.store.save(state)
            receipt.update(status='running', phase='process', process_state='may_run',
                           process_evidence=copy.deepcopy(process), updated_at=now())
            repo.save_receipt(receipt)

    def after(self, result):
        proof = result.get('process_proof', {})
        if (proof.get('stopped') is not True or proof.get('mechanism') not in
                ('windows-job-empty', 'posix-group-absent') or type(proof.get('native_identity')) is not int
                or proof['native_identity'] <= 0 or type(result.get('exit')) is not int):
            fail('evidence_conflict', 'Trusted native cleanup proof is missing')
        uuid_hex(proof.get('owner_nonce'))
        for field in ('stdout_sha256', 'stderr_sha256'):
            sha(result.get(field))
        with self._owned(existing=True) as (_, repo, workspace):
            with self.store.transaction() as state:
                effect, receipt = self._matching(state, repo)
                if effect['process_state'] != 'may_run':
                    fail('build_uncertain', 'Effect has no matching pending process')
                evidence = {'process': copy.deepcopy(effect['process_evidence']),
                    'result': {key: copy.deepcopy(value) for key, value in result.items()
                               if key not in ('stdout', 'stderr')}}
                evidence_id = digest(evidence)
                save_control(self.artifacts / (evidence_id + '.json'), evidence, 16384, exclusive=True)
                effect['process_evidence']['cleanup_receipt_digest'] = evidence_id
                effect['process_state'] = 'stopped'
                state['state_version'] += 1
                self.store.save(state)
            receipt.update(process_state='stopped', process_evidence=copy.deepcopy(effect['process_evidence']), updated_at=now())
            repo.save_receipt(receipt)

    def fail_before_launch(self, reason):
        identifier(reason)
        return self.finish({'not_launched': True, 'reason': reason}, failed=True)

    def finish(self, result, *, failed=False):
        with self._owned(existing=True) as (_, repo, workspace):
            with self.store.transaction() as state:
                effect, receipt = self._matching(state, repo)
                if effect['status'] in ('completed', 'failed'):
                    if effect['result_digest'] != digest(result):
                        fail('evidence_conflict', 'Terminal build result changed')
                    return copy.deepcopy(state['operations'][self.operation_id]['response'])
                if effect['process_state'] == 'stopped':
                    evidence_id = effect['process_evidence']['cleanup_receipt_digest']
                    evidence = bounded_json(self.artifacts / (evidence_id + '.json'), 16384)
                    if digest(evidence) != evidence_id:
                        fail('evidence_conflict', 'Saved cleanup evidence changed')
                elif not (failed and effect['process_state'] == 'not_started'):
                    fail('build_uncertain', 'No conclusive cleanup proof for this effect')
                effect.update(status='failed' if failed else 'completed', phase='finished',
                              result_digest=digest(result), completed_at=now())
                state['state_version'] += 1
                response = self.service.envelope(state, result)
                state['operations'][self.operation_id]['response'] = response
                self.store.save(state)
            receipt.update(status=effect['status'], phase='finished', result_digest=effect['result_digest'], updated_at=now())
            repo.save_receipt(receipt)
            return response

"""Evidence-based metadata recovery; never launch a Git write or repair files."""
import copy
import hashlib
from pathlib import Path

from ..planning.models import PlanningError, digest, fail, identifier
from ..planning.service import now
from .models import TERMINAL, agent_exclusion, task_exclusion, uuid_hex


class RecoveryControls:
    def reconcile(self, request):
        identity = self._request('workspace.reconcile', request, ('mutation_operation_id',))
        identifier(request['mutation_operation_id'])
        state = self._current()
        replay = self._creation_replay(state, request, identity)
        if replay is not None:
            return replay
        if request['expected_state_version'] != state['state_version']:
            fail('stale_state', 'Inspect the current session before reconciliation')
        if state['settings']['permissions']['read'] != 'allow':
            fail('permission_denied', 'Reconciliation requires current read permission')
        try:
            mutation = state['workspace_state']['mutations'][request['mutation_operation_id']]
        except KeyError as exc:
            raise PlanningError('invalid_input', 'Unknown workspace mutation') from exc
        from .git import GitRepository
        from .service import RepositoryCoordinator, WorkspaceOwners
        with GitRepository(Path(state['project_root']), require_clean=False) as git:
            with RepositoryCoordinator(git.common, git.object_format, state['session_id'], request['operation_id']) as repository:
                state = self._current()
                replay = self._creation_replay(state, request, identity)
                if replay is not None:
                    return replay
                if request['expected_state_version'] != state['state_version']:
                    fail('stale_state', 'Session changed before reconciliation acquired ownership')
                mutation = state['workspace_state']['mutations'][request['mutation_operation_id']]
                root = mutation['resource_preconditions'].get('policy', {}).get('work_root')
                record = state['workspace_state']['records'].get(mutation['workspace_id'])
                if record is not None:
                    root = record['work_root']
                if root is None:
                    fail('ownership_mismatch', 'Mutation has no recorded work-root identity')
                with WorkspaceOwners(repository, root, mutation['workspace_id']):
                    try:
                        journal, receipt = self._recovery_pair(state, mutation, repository)
                        outcome, original_result, observed = self._classify_recovery(state, mutation, receipt, git)
                    except (PlanningError, OSError, KeyError, TypeError, ValueError) as exc:
                        code = (exc.code if isinstance(exc, PlanningError) else
                                'evidence_unavailable' if isinstance(exc, OSError) else 'evidence_conflict')
                        outcome = {'reconciled': False, 'classification': code, 'blockers': [{'code': code}]}
                        original_result = observed = None
                    return self._save_recovery(request, identity, state, mutation, repository,
                                               outcome, original_result, observed)

    def _recovery_pair(self, state, mutation, repository):
        from .service import WorkspaceJournal, bounded_json
        journal = WorkspaceJournal(self.store, repository)
        journal.operation_id = mutation['operation_id']
        journal.token = mutation['repository_token']
        journal.artifacts = self.store.root / 'workspace-operations' / journal.operation_id
        intent = bounded_json(journal.artifacts / 'intent.json', 128 * 1024)
        journal.intent_digest = digest(intent)
        immutable = ('operation_id', 'request_digest', 'kind', 'workspace_id', 'run_id', 'task_id',
            'root_id', 'repository_id', 'repository_token', 'authority_digest', 'policy_digest',
            'permission_categories', 'resource_preconditions', 'confirmed_digest', 'started_at')
        if any(intent.get(key) != mutation[key] for key in immutable):
            fail('evidence_conflict', 'Original intent differs from the saved mutation')
        receipts = repository.receipts()
        if journal.token not in receipts:
            fail('missing_repository_receipt', 'Originating repository receipt is missing')
        receipt = receipts[journal.token]
        if (receipt['intent_digest'] != journal.intent_digest
                or receipt['session_id'] != state['session_id'] or receipt['session_root'] != str(self.store.root)
                or any(receipt[key] != mutation[key] for key in
                    ('operation_id', 'request_digest', 'kind', 'workspace_id', 'repository_id'))):
            fail('evidence_conflict', 'Repository receipt differs from the originating session')
        if any(r['token'] != journal.token and r['status'] not in TERMINAL for r in receipts.values()):
            fail('repository_uncertain', 'Another unresolved repository operation remains')
        task_exclusion(state, mutation['run_id'], mutation['task_id'], owning_operation=mutation['operation_id'])
        agent_exclusion(state, mutation['run_id'], mutation['task_id'])
        evidence = mutation['process_evidence']
        if (mutation['kind'] == 'capture' and mutation['status'] == 'no_change'
                and receipt['process_state'] == 'not_started' and not evidence and not receipt['process_evidence']):
            return journal, receipt
        if not evidence.get('cleanup_receipt_digest'):
            fail('process_outcome_unknown', 'No conclusive saved process cleanup proof')
        bare = lambda value: {k: v for k, v in value.items() if k != 'cleanup_receipt_digest'}
        if (bare(evidence) != bare(receipt['process_evidence'])
                or receipt['process_evidence'].get('cleanup_receipt_digest', evidence['cleanup_receipt_digest'])
                    != evidence['cleanup_receipt_digest']):
            fail('evidence_conflict', 'Session and repository process identities differ')
        journal._cleanup(mutation)
        artifact = bounded_json(journal.artifacts / (evidence['cleanup_receipt_digest'] + '.json'), 16384)
        if (any(artifact.get(key) != value for key, value in bare(evidence).items())
                or artifact.get('exit') != 0 or artifact['process_proof'].get('mechanism') not in
                    ('windows-job-empty', 'posix-group-absent')):
            fail('process_outcome_unknown', 'Cleanup proof does not establish the matching successful phase')
        return journal, receipt

    def _classify_recovery(self, state, mutation, receipt, git):
        record = state['workspace_state']['records'].get(mutation['workspace_id'])
        if record is None:
            fail('partial_resources', 'No complete owned workspace record exists')
        if mutation['kind'] == 'remove':
            outcome, result, observed = self._classify_removed(state, mutation, receipt, git)
            if mutation['status'] in TERMINAL:
                response = state['operations'][mutation['operation_id']]['response']
                if response is None or digest(response['result']) != mutation['result_digest'] or response['result'] != result:
                    fail('evidence_conflict', 'Terminal removal history differs from its verified result')
                outcome['classification'] = 'already_completed'
            return outcome, result, observed
        self._workspace_proof(state, record, git, recovering_receipt=receipt)
        if mutation['status'] in TERMINAL:
            response = state['operations'][mutation['operation_id']]['response']
            if response is None or digest(response['result']) != mutation['result_digest']:
                fail('evidence_conflict', 'Terminal session result differs from its recorded digest')
            if mutation['kind'] == 'capture' and mutation['status'] == 'completed':
                self._verify_recovery_commit(mutation, git)
            # Check the current chain, not an old operation's tip: never roll it back.
            observed = git.inspect_workspace(record)
            return {'reconciled': True, 'classification': 'already_completed', 'blockers': []}, response['result'], observed
        if mutation['kind'] == 'create':
            observed = git.inspect_workspace(record)
            if (record['current_parent'] != record['base_commit'] or observed['changes']
                    or observed['ignored_paths'] or record['candidate_ids']):
                fail('workspace_changed', 'Interrupted creation resources differ from the exact base')
            result = {'workspace_id': record['id'], 'path': record['path'], 'task_ref': record['task_ref'],
                'base_commit': record['base_commit'], 'root_id': record['root_id'],
                'repository_token': mutation['repository_token'], 'lifecycle': 'ready'}
            return {'reconciled': True, 'classification': 'create_completed', 'blockers': []}, result, observed
        if mutation['kind'] != 'capture':
            fail('capability_unavailable', 'Recovery for this operation is not available')
        preconditions = mutation['resource_preconditions']
        old = preconditions['current_parent']
        if record['current_parent'] != old:
            fail('evidence_conflict', 'A newer recorded candidate cannot be overwritten')
        tip = git.workspace_ownership(record)['HEAD']
        if tip == old:
            observed = git.inspect_workspace(record)
            result = {'workspace_id': record['id'], 'candidate_id': None, 'no_change': False,
                'outcome': 'unpublished', 'unpublished_objects_possible': True,
                'repository_token': mutation['repository_token']}
            return {'reconciled': True, 'classification': 'capture_unpublished', 'blockers': []}, result, observed
        if tip != mutation.get('expected_commit') or 'expected_tree' not in mutation:
            fail('unexpected_ref', 'Task tip differs from both saved capture outcomes')
        self._verify_recovery_commit(mutation, git)
        expected_index = receipt['expected_resources'].get('index_digest')
        if expected_index is None:
            fail('index_sync_incomplete', 'Published candidate has no saved index synchronization identity')
        try:
            observed = git.inspect_workspace({**record, 'current_parent': tip})
        except PlanningError as exc:
            if exc.code == 'workspace_staged':
                raise PlanningError('index_sync_incomplete', 'Published candidate index is not synchronized') from exc
            raise
        if observed['index_digest'] != expected_index:
            fail('index_sync_incomplete', 'Published candidate index differs from its saved synchronization identity')
        if observed['inventory_digest'] != preconditions['observed']['inventory_digest'] or observed['changes']:
            fail('workspace_changed', 'Task content changed after candidate capture')
        result = {'workspace_id': record['id'], 'candidate_id': preconditions['candidate_id'],
            'commit_id': tip, 'tree_id': mutation['expected_tree'], 'parent_commit': old,
            'review_status': 'unreviewed', 'repository_token': mutation['repository_token'], 'no_change': False}
        return {'reconciled': True, 'classification': 'capture_completed', 'blockers': []}, result, observed

    def _verify_recovery_commit(self, mutation, git):
        preconditions = mutation['resource_preconditions']
        cid = uuid_hex(preconditions['candidate_id'])
        message = 'Duet candidate ' + mutation['workspace_id'] + '/' + cid + '\n'
        attribution = preconditions['attribution']
        seconds = attribution['GIT_AUTHOR_DATE']
        if (preconditions['message'] != message or attribution != {
                'GIT_AUTHOR_NAME': 'Duet', 'GIT_COMMITTER_NAME': 'Duet',
                'GIT_AUTHOR_EMAIL': 'checkpoint@duet.invalid', 'GIT_COMMITTER_EMAIL': 'checkpoint@duet.invalid',
                'GIT_AUTHOR_DATE': seconds, 'GIT_COMMITTER_DATE': seconds}):
            fail('evidence_conflict', 'Candidate attribution differs from the fixed intent')
        body = ('tree ' + mutation['expected_tree'] + '\nparent ' + preconditions['current_parent']
            + '\nauthor Duet <checkpoint@duet.invalid> ' + seconds
            + '\ncommitter Duet <checkpoint@duet.invalid> ' + seconds + '\n\n' + message).encode('utf-8')
        oid = hashlib.new(git.object_format, b'commit ' + str(len(body)).encode() + b'\0' + body).hexdigest()
        if oid != mutation['expected_commit']:
            fail('evidence_conflict', 'Expected candidate differs from its immutable intent')
        _, actual = git._read(('cat-file', 'commit', oid), limit=32768)
        if actual != body:
            fail('evidence_conflict', 'Candidate commit parent/tree/attribution differs')
        expected = git.read_tree(preconditions['current_parent'])
        for name, item in preconditions['observed']['changes'].items():
            if item['kind'] == 'delete':
                expected.pop(name, None)
            else:
                expected[name] = {key: item[key] for key in ('mode', 'oid', 'size')}
                raw = git.blob(item['oid'])
                if len(raw) != item['size'] or hashlib.sha256(raw).hexdigest() != item['sha256']:
                    fail('evidence_conflict', 'Candidate blob differs from the captured raw bytes')
        if git.read_tree(oid) != expected:
            fail('evidence_conflict', 'Candidate tree differs from its captured manifest')

    def _save_recovery(self, request, identity, before, mutation, repository, outcome, original_result, observed):
        result = {**outcome, 'mutation_operation_id': mutation['operation_id'],
            'workspace_id': mutation['workspace_id'], 'repository_token': mutation['repository_token']}
        receipt = repository.receipts().get(mutation['repository_token'])
        if outcome['reconciled'] and receipt['status'] in TERMINAL:
            expected_status = ('failed' if outcome['classification'] == 'capture_unpublished' else
                               mutation['status'] if mutation['status'] in TERMINAL else 'completed')
            if receipt['result_digest'] != digest(original_result) or receipt['status'] != expected_status:
                fail('evidence_conflict', 'Terminal repository outcome is immutable')
        with self.store.transaction() as state:
            replay = self._creation_replay(state, request, identity)
            if replay is not None:
                return replay
            if len(state['operations']) >= 1024:
                fail('quota_exceeded', 'Session operation history is full')
            if state['settings']['permissions']['read'] != 'allow':
                fail('permission_denied', 'Current read permission changed')
            current = state['workspace_state']['mutations'][mutation['operation_id']]
            if (current != mutation or state['workspace_state']['records'].get(mutation['workspace_id']) !=
                    before['workspace_state']['records'].get(mutation['workspace_id'])):
                fail('evidence_conflict', 'Workspace history changed during recovery')
            task_exclusion(state, mutation['run_id'], mutation['task_id'], owning_operation=mutation['operation_id'])
            agent_exclusion(state, mutation['run_id'], mutation['task_id'])
            if outcome['reconciled'] and current['status'] not in TERMINAL:
                record = state['workspace_state']['records'][mutation['workspace_id']]
                if outcome['classification'] == 'capture_completed':
                    preconditions = current['resource_preconditions']
                    cid = original_result['candidate_id']
                    candidate = {'id': cid, 'workspace_id': record['id'], 'run_id': record['run_id'],
                        'task_id': record['task_id'], 'original_base': record['base_commit'],
                        'parent_commit': original_result['parent_commit'], 'commit_id': original_result['commit_id'],
                        'tree_id': original_result['tree_id'], 'content_digest': digest(preconditions['observed']['changes']),
                        'changed_paths': list(preconditions['observed']['changes']), 'operation_id': mutation['operation_id'],
                        'created_at': mutation['started_at'], 'review_status': 'unreviewed'}
                    if cid in state['workspace_state']['candidates'] or len(state['workspace_state']['candidates']) >= 256:
                        fail('evidence_conflict', 'Candidate history cannot be overwritten or pruned')
                    state['workspace_state']['candidates'][cid] = candidate
                    record['candidate_ids'].append(cid)
                    record['current_parent'] = candidate['commit_id']
                if outcome['classification'] == 'remove_completed':
                    self._attach_removed(state, record['id'], current['resource_preconditions']['slot'])
                else:
                    record.update(lifecycle='ready', active_mutation_id=None, blockers=[],
                        last_known_index_digest=observed['index_digest'], registration_digest=digest(observed['registration']))
                current.update(status='failed' if outcome['classification'] == 'capture_unpublished' else 'completed',
                    phase='finished', completed_at=now(), result_digest=digest(original_result))
            state['state_version'] += 1
            if outcome['reconciled'] and state['operations'][mutation['operation_id']]['response'] is None:
                state['operations'][mutation['operation_id']]['response'] = self.envelope(state, original_result)
            response = self.envelope(state, result)
            state['operations'][request['operation_id']] = {'request_digest': identity, 'response': response}
            self.store.save(state)
        if outcome['reconciled'] and receipt['status'] not in TERMINAL:
            receipt.update(status=current['status'], phase='finished', result_digest=current['result_digest'],
                process_state='stopped' if current['process_evidence'] else 'not_started',
                process_evidence=copy.deepcopy(current['process_evidence']), updated_at=now())
            repository.save_receipt(receipt)
        return response

    @staticmethod
    def recovery_projection(state, workspace_id=None):
        """Saved evidence availability only; this never establishes a live outcome."""
        return [{'operation_id': m['operation_id'], 'workspace_id': m['workspace_id'],
            'status': m['status'], 'phase': m['phase'], 'expected_commit': m.get('expected_commit'),
            'cleanup_recorded': bool(m['process_evidence'].get('cleanup_receipt_digest')),
            'session_terminal': m['status'] in TERMINAL}
            for m in state.get('workspace_state', {}).get('mutations', {}).values()
            if workspace_id is None or m['workspace_id'] == workspace_id]

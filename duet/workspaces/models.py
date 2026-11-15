"""Bounded workspace records; metadata alone confers no filesystem authority."""
import re
from pathlib import Path

from ..planning.models import fields, identifier, string, integer, digest, fail
from ..execution.models import sha

TERMINAL = ('completed', 'no_change', 'failed')
STATUSES = ('pending', 'running', 'uncertain', *TERMINAL)
PRIVATE = {'.git', '.duet-local', '.codex', '.claude', '.agents', '.specify',
           'credentials', 'secrets', 'id_rsa', 'id_ed25519'}


def uuid_hex(value):
    if not isinstance(value, str) or re.fullmatch('[a-f0-9]{32}', value) is None:
        fail('invalid_input', 'Expected a UUID hex identity')
    return value


def object_id(value, object_format):
    size = {'sha1': 40, 'sha256': 64}.get(object_format)
    if size is None or not isinstance(value, str) or re.fullmatch('[a-f0-9]{%d}' % size, value) is None:
        fail('invalid_input', 'Expected a full Git object identity for the recorded format')
    return value


def portable_path(value, *, private=True):
    string(value, 512)
    try:
        encoded = value.encode('utf-8')
    except UnicodeError as exc:
        from ..planning.models import PlanningError
        raise PlanningError('path_unsupported', 'Expected a UTF-8 path') from exc
    if len(encoded) > 512 or '\\' in value or ':' in value:
        fail('path_unsupported', 'Expected a portable relative path')
    parts = value.split('/')
    for part in parts:
        if (not part or part in ('.', '..') or part.endswith(('.', ' '))
                or any(ord(c) < 32 or ord(c) == 127 or c in '<>"|?*' for c in part)
                or re.fullmatch(r'(CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])(?:\..*)?', part, re.I)
                or (private and (part.casefold().startswith('.env') or part.casefold() in PRIVATE))):
            fail('path_unsupported', 'Unsupported or private workspace path')
    return value


def absolute(value):
    string(value, 4096)
    if not Path(value).is_absolute():
        fail('invalid_input', 'Expected an absolute location')
    return value


def policy(value):
    fields(value, ('work_root', 'edit_paths', 'new_paths', 'delete_paths'), ('candidate_commits',))
    absolute(value['work_root'])
    for key in ('edit_paths', 'new_paths', 'delete_paths'):
        names = value[key]
        if not isinstance(names, list) or len(names) > 32:
            fail('invalid_input', 'Workspace path quota exceeded')
        for name in names:
            portable_path(name)
        if len({x.casefold() for x in names}) != len(names):
            fail('invalid_input', 'Duplicate or case-colliding paths')
    edits, new, deletes = (set(value[k]) for k in ('edit_paths', 'new_paths', 'delete_paths'))
    union = edits | new | deletes
    if (edits & new or not deletes <= edits or len(union) > 32
            or len({x.casefold() for x in union}) != len(union)):
        fail('invalid_input', 'Inconsistent workspace path policy')
    consent = value.get('candidate_commits', 'ask')
    if consent not in ('ask', 'allow', 'deny'):
        fail('invalid_input', 'Invalid candidate consent')
    return {**value, 'edit_paths': list(value['edit_paths']), 'new_paths': list(value['new_paths']),
            'delete_paths': list(value['delete_paths']), 'candidate_commits': consent}


def task_exclusion(state, run_id, task_id, *, owning_operation=None):
    for effect in state.get('build_state', {}).get('effects', {}).values():
        if effect['status'] not in TERMINAL and effect['operation_id'] != owning_operation:
            fail('build_uncertain', 'Repository has active or uncertain build effects')
    for mutation in state.get('workspace_state', {}).get('mutations', {}).values():
        if (mutation['run_id'] == run_id and mutation['task_id'] == task_id
                and mutation['status'] not in TERMINAL and mutation['operation_id'] != owning_operation):
            fail('workspace_uncertain', 'Task has an active or uncertain workspace mutation')


def policy_base(value, tree):
    normalized = policy(value)
    if not set(normalized['edit_paths']) <= set(tree) or set(normalized['new_paths']) & set(tree):
        fail('scope_unavailable', 'Edit paths must exist and new paths must be absent in the pinned base')
    names = set(tree) | set(normalized['new_paths'])
    folded = {name.casefold() for name in names}
    if len(names) != len(folded):
        fail('scope_unavailable', 'Policy collides with a committed path')
    for name in normalized['new_paths']:
        components = name.split('/')
        if any('/'.join(components[:n]).casefold() in folded for n in range(1, len(components))):
            fail('scope_unavailable', 'A new path has a file as its ancestor')
        if any(other.casefold().startswith(name.casefold() + '/') for other in names):
            fail('scope_unavailable', 'A new path would replace a committed directory')
    return normalized


def agent_exclusion(state, run_id, task_id):
    for attempt in state.get('execution', {}).get('attempts', {}).values():
        if (attempt['run_id'] == run_id and attempt['task_id'] == task_id
                and attempt['status'] in ('reserved', 'running', 'returned', 'uncertain')):
            fail('workspace_busy', 'Task has active or uncertain agent work')


def _map(value, maximum):
    if not isinstance(value, dict) or len(value) > maximum:
        fail('invalid_state', 'Workspace record quota exceeded')


def validate_workspaces(state):
    workspace = state['workspace_state']
    fields(workspace, ('records', 'candidates', 'mutations'))
    for name, maximum in (('records', 32), ('candidates', 256), ('mutations', 256)):
        _map(workspace[name], maximum)
    records, candidates, mutations = (workspace[k] for k in ('records', 'candidates', 'mutations'))
    occupied = set()
    for wid, record in records.items():
        uuid_hex(wid)
        fields(record, ('id', 'session_id', 'run_id', 'task_id', 'repository', 'policy', 'policy_digest',
            'authority_digest', 'base_commit', 'current_parent', 'task_ref', 'work_root', 'path',
            'worktree_git_dir', 'registration_digest', 'ownership_digest', 'created_operation_id',
            'created_at', 'lifecycle', 'candidate_ids', 'active_mutation_id', 'last_known_index_digest',
            'blockers', 'root_id', 'root_header_digest', 'root_directory_identity'))
        if record['id'] != wid or record['session_id'] != state['session_id']:
            fail('invalid_state', 'Workspace session identity mismatch')
        run = state['execution']['runs'][record['run_id']]
        if record['task_id'] not in run['tasks'] or record['created_operation_id'] not in mutations:
            fail('invalid_state', 'Detached workspace')
        if policy(record['policy']) != record['policy'] or digest(record['policy']) != record['policy_digest']:
            fail('invalid_state', 'Invalid workspace policy identity')
        if record['lifecycle'] not in ('creating', 'ready', 'capturing', 'removing', 'removed', 'uncertain', 'blocked'):
            fail('invalid_state', 'Invalid workspace lifecycle')
        slot = (record['run_id'], record['task_id'])
        if record['lifecycle'] != 'removed':
            if slot in occupied:
                fail('invalid_state', 'Multiple live workspaces for one task')
            occupied.add(slot)
        repository = record['repository']
        fields(repository, ('project_root', 'common_git_dir', 'original_git_dir', 'starting_ref', 'base_commit',
            'object_format', 'git_executable_identity', 'profile_version', 'configuration_digest', 'repository_id'))
        for key in ('project_root', 'common_git_dir', 'original_git_dir'):
            absolute(repository[key])
        for key in ('git_executable_identity', 'configuration_digest'):
            sha(repository[key])
        if repository['profile_version'] != 'workspace-git-v1':
            fail('invalid_state', 'Unsupported saved Git profile')
        if not isinstance(repository['starting_ref'], str) or not repository['starting_ref'].startswith('refs/heads/'):
            fail('invalid_state', 'Invalid saved starting ref')
        if record['authority_digest'] != digest({'approval': run['approval_id'],
                'plan': run['approved_digest'], 'manifest': run['manifest_digest']}):
            fail('invalid_state', 'Workspace authority differs from its run')
        for key in ('base_commit', 'current_parent'):
            object_id(record[key], repository['object_format'])
        object_id(repository['base_commit'], repository['object_format'])
        if record['base_commit'] != repository['base_commit'] or repository['project_root'] != state['project_root']:
            fail('invalid_state', 'Workspace base/project identity mismatch')
        for key in ('authority_digest', 'policy_digest', 'registration_digest', 'ownership_digest',
                    'last_known_index_digest', 'root_header_digest'):
            sha(record[key])
        directory_identity(record['root_directory_identity'])
        uuid_hex(record['root_id'])
        uuid_hex(repository['repository_id'])
        for key in ('work_root', 'path', 'worktree_git_dir'):
            absolute(record[key])
        if (record['work_root'] != record['policy']['work_root']
                or record['path'] != str(Path(record['work_root']) / ('w-' + wid))
                or record['task_ref'] != 'refs/heads/duet/' + state['session_id'] + '/' + wid):
            fail('invalid_state', 'Workspace resources must be derived')
        if not isinstance(record['candidate_ids'], list) or len(set(record['candidate_ids'])) != len(record['candidate_ids']):
            fail('invalid_state', 'Invalid candidate index')
        if not isinstance(record['blockers'], list) or len(record['blockers']) > 32:
            fail('invalid_state', 'Invalid workspace blockers')
        for blocker in record['blockers']:
            string(blocker, 128)
        string(record['created_at'], 128)
        parent = record['base_commit']
        for cid in record['candidate_ids']:
            candidate = candidates[cid]
            if candidate['workspace_id'] != wid or candidate['parent_commit'] != parent:
                fail('invalid_state', 'Invalid candidate chain')
            parent = candidate['commit_id']
        if record['current_parent'] != parent:
            fail('invalid_state', 'Current parent differs from candidate chain')
        if record['active_mutation_id'] is not None:
            mutation = mutations[record['active_mutation_id']]
            if mutation['workspace_id'] != wid or mutation['status'] in TERMINAL:
                fail('invalid_state', 'Invalid workspace owner')
        if record['lifecycle'] in ('creating', 'capturing', 'removing') and record['active_mutation_id'] is None:
            fail('invalid_state', 'Transitional workspace has no mutation owner')
        if record['lifecycle'] in ('ready', 'removed') and record['active_mutation_id'] is not None:
            fail('invalid_state', 'Inactive workspace retains an active mutation owner')
    indexed = [cid for record in records.values() for cid in record['candidate_ids']]
    if sorted(indexed) != sorted(candidates):
        fail('invalid_state', 'Detached or duplicate candidate')
    for cid, candidate in candidates.items():
        uuid_hex(cid)
        fields(candidate, ('id', 'workspace_id', 'run_id', 'task_id', 'original_base', 'parent_commit',
            'commit_id', 'tree_id', 'content_digest', 'changed_paths', 'operation_id', 'created_at', 'review_status'))
        record = records[candidate['workspace_id']]
        if (candidate['id'] != cid or candidate['review_status'] != 'unreviewed'
                or candidate['original_base'] != record['base_commit']
                or any(candidate[k] != record[k] for k in ('run_id', 'task_id'))
                or candidate['operation_id'] not in mutations):
            fail('invalid_state', 'Invalid candidate ownership')
        for key in ('original_base', 'parent_commit', 'commit_id', 'tree_id'):
            object_id(candidate[key], record['repository']['object_format'])
        mutation = mutations[candidate['operation_id']]
        if mutation['kind'] != 'capture' or mutation['workspace_id'] != candidate['workspace_id']:
            fail('invalid_state', 'Candidate does not belong to its capture mutation')
        sha(candidate['content_digest'])
        if (not isinstance(candidate['changed_paths'], list) or not 1 <= len(candidate['changed_paths']) <= 32
                or len(set(candidate['changed_paths'])) != len(candidate['changed_paths'])):
            fail('invalid_state', 'Invalid candidate paths')
        for name in candidate['changed_paths']:
            portable_path(name)
            if name not in set(record['policy']['edit_paths']) | set(record['policy']['new_paths']):
                fail('invalid_state', 'Candidate path outside workspace policy')
        string(candidate['created_at'], 128)
    for oid, mutation in mutations.items():
        identifier(oid)
        fields(mutation, ('operation_id', 'request_digest', 'kind', 'workspace_id', 'run_id', 'task_id',
            'authority_digest', 'policy_digest', 'permission_categories', 'resource_preconditions',
            'confirmed_digest', 'status', 'phase', 'started_at', 'evidence_ids', 'result_digest',
            'completed_at', 'reason', 'repository_token', 'repository_id', 'root_id', 'process_evidence'),
            ('expected_tree', 'expected_commit'))
        if (mutation['operation_id'] != oid or oid not in state['operations']
                or mutation['request_digest'] != state['operations'][oid]['request_digest']
                or mutation['kind'] not in ('create', 'capture', 'remove') or mutation['status'] not in STATUSES):
            fail('invalid_state', 'Invalid workspace mutation')
        uuid_hex(mutation['workspace_id'])
        uuid_hex(mutation['repository_id'])
        uuid_hex(mutation['root_id'])
        if mutation['task_id'] not in state['execution']['runs'][mutation['run_id']]['tasks']:
            fail('invalid_state', 'Invalid mutation task')
        if mutation['workspace_id'] in records:
            record = records[mutation['workspace_id']]
            if any(mutation[k] != record[k] for k in ('run_id', 'task_id', 'root_id', 'policy_digest', 'authority_digest')):
                fail('invalid_state', 'Mutation differs from its immutable workspace association')
            if mutation['repository_id'] != record['repository']['repository_id']:
                fail('invalid_state', 'Mutation belongs to another repository')
        elif mutation['kind'] != 'create':
            fail('invalid_state', 'Mutation refers to an unknown workspace')
        for key in ('expected_tree', 'expected_commit'):
            if key in mutation:
                if mutation['kind'] != 'capture' or mutation['workspace_id'] not in records:
                    fail('invalid_state', 'Only a candidate capture can bind expected objects')
                object_id(mutation[key], records[mutation['workspace_id']]['repository']['object_format'])
        run = state['execution']['runs'][mutation['run_id']]
        if mutation['authority_digest'] != digest({'approval': run['approval_id'],
                'plan': run['approved_digest'], 'manifest': run['manifest_digest']}):
            fail('invalid_state', 'Workspace mutation authority differs from its run')
        for key in ('request_digest', 'authority_digest', 'policy_digest', 'confirmed_digest', 'repository_token'):
            sha(mutation[key])
        if mutation['repository_token'] != digest({'session_id': state['session_id'],
                'operation_id': oid, 'request_digest': mutation['request_digest']}):
            fail('invalid_state', 'Mutation repository token differs from session intent')
        if mutation['result_digest'] is not None:
            sha(mutation['result_digest'])
        if not isinstance(mutation['resource_preconditions'], dict) or not isinstance(mutation['process_evidence'], dict):
            fail('invalid_state', 'Invalid mutation evidence')
        process_evidence(mutation['process_evidence'])
        cleanup = mutation['process_evidence'].get('cleanup_receipt_digest')
        if cleanup is not None and cleanup not in mutation['evidence_ids']:
            fail('invalid_state', 'Cleanup proof missing from evidence history')
        if mutation['status'] == 'completed' and cleanup is None:
            fail('invalid_state', 'Completed workspace mutation lacks cleanup evidence')
        if (not isinstance(mutation['permission_categories'], list)
                or len(set(mutation['permission_categories'])) != len(mutation['permission_categories'])
                or not set(mutation['permission_categories']) <= {'read', 'edit', 'commit', 'delete'}):
            fail('invalid_state', 'Invalid workspace permission categories')
        string(mutation['phase'], 128)
        string(mutation['started_at'], 128)
        if mutation['completed_at'] is not None:
            string(mutation['completed_at'], 128)
        if mutation['reason'] is not None:
            string(mutation['reason'], 128)
        if not isinstance(mutation['evidence_ids'], list) or len(mutation['evidence_ids']) > 256:
            fail('invalid_state', 'Invalid mutation evidence index')
        if len(set(mutation['evidence_ids'])) != len(mutation['evidence_ids']):
            fail('invalid_state', 'Duplicate cleanup evidence identities')
        for evidence_id in mutation['evidence_ids']:
            sha(evidence_id)
        if mutation['status'] in TERMINAL and (mutation['result_digest'] is None or mutation['completed_at'] is None):
            fail('invalid_state', 'Terminal mutation lacks verified result identity')


def directory_identity(value):
    fields(value, ('device', 'inode'))
    integer(value['device'], 0, 2**128)
    integer(value['inode'], 1, 2**128)
    return value


def process_evidence(value):
    if value == {}:
        return value
    fields(value, ('command_id', 'command_digest', 'runner', 'profile', 'executable_digest'),
           ('cleanup_receipt_digest',))
    uuid_hex(value['command_id'])
    sha(value['command_digest'])
    sha(value['executable_digest'])
    if value['runner'] != 'duet-native-v1' or value['profile'] != 'workspace-git-v1':
        fail('invalid_state', 'Unknown process evidence origin')
    if 'cleanup_receipt_digest' in value:
        sha(value['cleanup_receipt_digest'])
    return value


def repository_header(value):
    fields(value, ('version', 'kind', 'repository_id', 'common_git_dir', 'object_format',
                   'created_at', 'created_by_session', 'created_by_operation'), ('receipt_tokens',))
    if type(value['version']) is not int or value['version'] not in (1, 2) or value['kind'] != 'duet-repository':
        fail('ownership_mismatch', 'Unsupported repository header')
    if value['version'] == 2:
        tokens = value.get('receipt_tokens')
        if not isinstance(tokens, list) or len(tokens) > 1024:
            fail('ownership_mismatch', 'Invalid repository receipt index')
        for token in tokens:
            sha(token)
        if len(set(tokens)) != len(tokens):
            fail('ownership_mismatch', 'Duplicate registered receipt')
    elif 'receipt_tokens' in value:
        fail('ownership_mismatch', 'Legacy repository header cannot claim an indexed format')
    uuid_hex(value['repository_id'])
    identifier(value['created_by_session'])
    identifier(value['created_by_operation'])
    absolute(value['common_git_dir'])
    if value['object_format'] not in ('sha1', 'sha256'):
        fail('ownership_mismatch', 'Unsupported Git object format')
    string(value['created_at'], 128)
    return value


def root_header(value):
    fields(value, ('version', 'kind', 'root_id', 'canonical_root', 'directory_identity',
                   'created_by_session', 'created_by_operation', 'creator_repository_id',
                   'creator_common_git_dir', 'creation_token', 'created_at'))
    if type(value['version']) is not int or value['version'] != 1 or value['kind'] != 'duet-work-root':
        fail('ownership_mismatch', 'Unsupported work-root header')
    for key in ('root_id', 'creator_repository_id'):
        uuid_hex(value[key])
    for key in ('created_by_session', 'created_by_operation'):
        identifier(value[key])
    for key in ('canonical_root', 'creator_common_git_dir'):
        absolute(value[key])
    directory_identity(value['directory_identity'])
    sha(value['creation_token'])
    string(value['created_at'], 128)
    return value


def repository_receipt(value):
    fields(value, ('version', 'repository_id', 'token', 'session_id', 'session_root', 'workspace_id',
        'operation_id', 'request_digest', 'intent_digest', 'kind', 'phase', 'status',
        'expected_resources', 'process_state', 'process_evidence', 'result_digest', 'updated_at'))
    if type(value['version']) is not int or value['version'] != 1:
        fail('ownership_mismatch', 'Unsupported mutation receipt')
    for key in ('repository_id', 'workspace_id'):
        uuid_hex(value[key])
    for key in ('session_id', 'operation_id'):
        identifier(value[key])
    absolute(value['session_root'])
    for key in ('token', 'request_digest', 'intent_digest'):
        sha(value[key])
    if value['token'] != digest({k: value[k] for k in ('session_id', 'operation_id', 'request_digest')}):
        fail('ownership_mismatch', 'Mutation token does not match receipt identity')
    build_kind = value['kind'] in ('inference', 'apply', 'check')
    if (value['kind'] not in ('create', 'capture', 'remove', 'inference', 'apply', 'check') or value['status'] not in STATUSES
            or value['process_state'] not in ('not_started', 'may_run', 'running', 'stopped', 'unknown')):
        fail('ownership_mismatch', 'Invalid mutation receipt status')
    if not isinstance(value['expected_resources'], dict) or not isinstance(value['process_evidence'], dict):
        fail('ownership_mismatch', 'Invalid receipt evidence')
    if build_kind:
        from ..builds.models import build_process_evidence, build_payload
        if value['status'] == 'no_change' or value['process_state'] not in ('not_started', 'may_run', 'stopped'):
            fail('ownership_mismatch', 'Unsupported build receipt lifecycle')
        fields(value['expected_resources'], ('loop_id', 'authority_digest', 'policy_digest', 'payload'))
        uuid_hex(value['expected_resources']['loop_id'])
        for field in ('authority_digest', 'policy_digest'):
            sha(value['expected_resources'][field])
        build_payload(value['kind'], value['expected_resources']['payload'])
        build_process_evidence(value['process_evidence'])
        if value['kind'] != 'check' and value['process_state'] != 'not_started':
            fail('ownership_mismatch', 'This build effect kind has no enabled process lifecycle yet')
    else:
        process_evidence(value['process_evidence'])
    if (value['process_state'] in ('may_run', 'running') and not value['process_evidence']
            or value['process_state'] == 'stopped' and not value['process_evidence'].get('cleanup_receipt_digest')
            or value['process_state'] == 'not_started' and value['process_evidence']
            or value['status'] == 'completed' and value['process_state'] != 'stopped'):
        fail('ownership_mismatch', 'Receipt process state lacks matching evidence')
    if value['result_digest'] is not None:
        sha(value['result_digest'])
    if value['status'] in TERMINAL and value['result_digest'] is None:
        fail('ownership_mismatch', 'Terminal receipt lacks result identity')
    string(value['phase'], 128)
    string(value['updated_at'], 128)
    return value


def slot_record(value):
    fields(value, ('version', 'root_id', 'header_digest', 'workspace_id', 'session_id', 'run_id',
        'task_id', 'repository_id', 'common_git_dir', 'task_ref', 'path', 'creation_token', 'nonce'), ('removed',))
    if type(value['version']) is not int or value['version'] != 1:
        fail('ownership_mismatch', 'Unsupported slot proof')
    for key in ('root_id', 'workspace_id', 'repository_id', 'nonce'):
        uuid_hex(value[key])
    for key in ('session_id', 'run_id', 'task_id'):
        identifier(value[key])
    for key in ('header_digest', 'creation_token'):
        sha(value[key])
    for key in ('common_git_dir', 'path'):
        absolute(value[key])
    if value['task_ref'] != 'refs/heads/duet/' + value['session_id'] + '/' + value['workspace_id']:
        fail('ownership_mismatch', 'Slot ref is not derived from its owner')
    if 'removed' in value and type(value['removed']) is not bool:
        fail('ownership_mismatch', 'Invalid slot tombstone')
    return value

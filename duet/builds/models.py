"""Strict prepared loops and effect intents; later lifecycle records stay disabled."""
from ..planning.models import fields, fail, digest, settings, string, identifier
from ..execution.models import sha
from ..workspaces.models import uuid_hex, object_id
from .policy import normalize

EFFECT_IMMUTABLE = ('operation_id', 'loop_id', 'run_id', 'task_id', 'workspace_id', 'kind',
    'request_digest', 'authority_digest', 'policy_digest', 'payload', 'started_at')


def build_payload(kind, value):
    if kind == 'inference':
        fields(value, ('step_id', 'role', 'purpose', 'context_digest', 'capability_digest'))
        uuid_hex(value['step_id'])
        if (value['role'], value['purpose']) not in (('agy', 'build'), ('codex', 'review'), ('codex', 'escalate')):
            fail('invalid_state', 'Invalid inference role/purpose')
        sha(value['context_digest'])
        sha(value['capability_digest'])
    elif kind == 'apply':
        from ..workspaces.models import portable_path
        fields(value, ('proposal_digest', 'paths', 'before_inventory', 'after_inventory'))
        for field in ('proposal_digest', 'before_inventory', 'after_inventory'):
            sha(value[field])
        paths = value['paths']
        if not isinstance(paths, list) or not 1 <= len(paths) <= 16:
            fail('invalid_state', 'Invalid file-effect paths')
        for path in paths:
            portable_path(path)
        if len({path.casefold() for path in paths}) != len(paths):
            fail('invalid_state', 'Duplicate file-effect paths')
    elif kind == 'check':
        from .policy import CHECKS
        fields(value, ('check_id', 'definition_digest', 'revision_digest'))
        if value['check_id'] not in CHECKS:
            fail('invalid_state', 'Unknown check profile')
        sha(value['definition_digest'])
        sha(value['revision_digest'])
    else:
        fail('invalid_state', 'Unknown build effect kind')


def build_process_evidence(value):
    if value == {}:
        return
    fields(value, ('command_id', 'command_digest', 'runner', 'profile', 'executable_digest'),
           ('cleanup_receipt_digest',))
    uuid_hex(value['command_id'])
    for field in ('command_digest', 'executable_digest'):
        sha(value[field])
    if value['runner'] != 'duet-native-v1' or value['profile'] != 'build-check-v1':
        fail('invalid_state', 'Unsupported build process evidence')
    if 'cleanup_receipt_digest' in value:
        sha(value['cleanup_receipt_digest'])


def effect_intent(effect):
    return {key: effect[key] for key in EFFECT_IMMUTABLE}


def effect_resources(effect):
    return {key: effect[key] for key in ('loop_id', 'authority_digest', 'policy_digest', 'payload')}


COLLECTION_LIMITS = {'loops': 32, 'steps': 256, 'proposals': 128, 'effects': 256,
                     'checks': 256, 'reviews': 128, 'acceptances': 32}


def empty_build_state():
    return {name: {} for name in COLLECTION_LIMITS}


def validate_builds(state):
    build = state['build_state']
    fields(build, tuple(COLLECTION_LIMITS))
    for name, maximum in COLLECTION_LIMITS.items():
        records = build[name]
        if not isinstance(records, dict) or len(records) > maximum:
            fail('invalid_state', 'Invalid build record collection')
        # Do not accept arbitrary metadata before its provenance/lifecycle checks
        # exist. The schema envelope alone confers no real build capability.
        if records and name not in ('loops', 'effects'):
            fail('invalid_state', 'Populated build records are not supported yet')
    occupied = set()
    for key, loop in build['loops'].items():
        uuid_hex(key)
        fields(loop, ('id', 'run_id', 'task_id', 'workspace_id', 'created_operation_id', 'created_at',
            'approval_id', 'approved_digest', 'settings_digest', 'source_context_digest',
            'confirmed_settings', 'workspace_policy_digest', 'policy', 'policy_digest', 'stage',
            'latest_builder_step_id', 'proposal_id', 'revision', 'check_ids', 'review_ids',
            'acceptance_id', 'acceptance_intent', 'inventory_artifact_id', 'inventory_digest', 'blockers'))
        if loop['id'] != key or loop['created_operation_id'] not in state['operations']:
            fail('invalid_state', 'Detached build loop')
        creation = state['operations'][loop['created_operation_id']]['response']
        created_result = creation.get('result') if isinstance(creation, dict) else None
        if not isinstance(created_result, dict) or created_result.get('loop_id') != key:
            fail('invalid_state', 'Loop differs from its creation result')
        run = state['execution']['runs'][loop['run_id']]
        task = run['tasks'][loop['task_id']]
        workspace = state['workspace_state']['records'][loop['workspace_id']]
        if (workspace['run_id'] != run['id'] or workspace['task_id'] != task['id']
                or loop['workspace_policy_digest'] != workspace['policy_digest']):
            fail('invalid_state', 'Build loop differs from its workspace')
        pair = (run['id'], task['id'])
        if pair in occupied:
            fail('invalid_state', 'Multiple loops for the same task')
        occupied.add(pair)
        if any(loop[a] != run[b] for a, b in (('approval_id', 'approval_id'),
                ('approved_digest', 'approved_digest'), ('settings_digest', 'settings_digest'),
                ('source_context_digest', 'context_digest'))):
            fail('invalid_state', 'Loop authority differs from approved run')
        if (settings(loop['confirmed_settings']) != loop['confirmed_settings']
                or digest(loop['confirmed_settings']) != loop['settings_digest']):
            fail('invalid_state', 'Loop selection differs from confirmed settings')
        if normalize(loop['policy']) != loop['policy'] or digest(loop['policy']) != loop['policy_digest']:
            fail('invalid_state', 'Invalid loop policy identity')
        if (loop['stage'] != 'ready' or loop['check_ids'] != [] or loop['review_ids'] != []
                or loop['blockers'] != [] or any(loop[field] is not None for field in
                    ('latest_builder_step_id', 'proposal_id', 'acceptance_id', 'acceptance_intent',
                     'inventory_artifact_id', 'inventory_digest'))):
            fail('invalid_state', 'Unsupported build lifecycle state')
        revision = loop['revision']
        fields(revision, ('kind', 'candidate_id', 'commit', 'tree', 'content_digest'))
        for field in ('commit', 'tree'):
            object_id(revision[field], workspace['repository']['object_format'])
        sha(revision['content_digest'])
        if revision['kind'] == 'base':
            if revision['candidate_id'] is not None or revision['commit'] != workspace['base_commit']:
                fail('invalid_state', 'Invalid retained base revision')
        elif revision['kind'] == 'candidate':
            candidate = state['workspace_state']['candidates'][revision['candidate_id']]
            if (candidate['workspace_id'] != workspace['id']
                    or any(revision[a] != candidate[b] for a, b in
                           (('commit', 'commit_id'), ('tree', 'tree_id'), ('content_digest', 'content_digest')))):
                fail('invalid_state', 'Loop candidate belongs to different content')
        else:
            fail('invalid_state', 'Unknown retained revision')
        string(loop['created_at'], 128)
    for key, effect in build['effects'].items():
        identifier(key)
        fields(effect, (*EFFECT_IMMUTABLE, 'intent_digest', 'repository_token', 'status', 'phase',
            'process_state', 'process_evidence', 'result_digest', 'reason', 'completed_at'))
        loop = build['loops'][effect['loop_id']]
        if effect['operation_id'] != key or key not in state['operations']:
            fail('invalid_state', 'Detached build effect')
        operation = state['operations'][key]
        if operation['request_digest'] != effect['request_digest']:
            fail('invalid_state', 'Effect differs from its operation')
        if any(effect[field] != loop[field] for field in ('run_id', 'task_id', 'workspace_id', 'policy_digest')):
            fail('invalid_state', 'Effect differs from its build loop')
        run = state['execution']['runs'][loop['run_id']]
        authority = digest({'approval': run['approval_id'], 'plan': run['approved_digest'],
                            'manifest': run['manifest_digest']})
        if effect['authority_digest'] != authority:
            fail('invalid_state', 'Effect differs from run authority')
        if effect['intent_digest'] != digest(effect_intent(effect)):
            fail('invalid_state', 'Build intent identity mismatch')
        token = digest({'session_id': state['session_id'], 'operation_id': key,
                        'request_digest': effect['request_digest']})
        if effect['repository_token'] != token:
            fail('invalid_state', 'Build receipt token mismatch')
        build_payload(effect['kind'], effect['payload'])
        if effect['kind'] == 'check':
            if (effect['payload']['check_id'] not in loop['policy']['checks']
                    or effect['payload']['revision_digest'] != digest(loop['revision'])):
                fail('invalid_state', 'Unconfigured check intent')
        elif effect['kind'] == 'apply':
            workspace = state['workspace_state']['records'][loop['workspace_id']]
            if not set(effect['payload']['paths']) <= set(workspace['policy']['edit_paths'] + workspace['policy']['new_paths']):
                fail('invalid_state', 'File intent exceeds workspace policy')
        build_process_evidence(effect['process_evidence'])
        status, process = effect['status'], effect['process_state']
        if status not in ('pending', 'running', 'uncertain', 'completed', 'failed'):
            fail('invalid_state', 'Unknown build effect status')
        if process not in ('not_started', 'may_run', 'stopped'):
            fail('invalid_state', 'Unknown build process state')
        if (process == 'not_started' and effect['process_evidence']
                or process == 'may_run' and not effect['process_evidence']
                or process == 'stopped' and not effect['process_evidence'].get('cleanup_receipt_digest')
                or effect['kind'] != 'check' and process != 'not_started'
                or status == 'completed' and process != 'stopped'):
            fail('invalid_state', 'Build process state lacks matching proof')
        terminal = status in ('completed', 'failed')
        if terminal and (effect['result_digest'] is None or effect['completed_at'] is None):
            fail('invalid_state', 'Terminal build effect lacks result evidence')
        if terminal:
            response = operation['response']
            if not isinstance(response, dict) or digest(response.get('result')) != effect['result_digest']:
                fail('invalid_state', 'Terminal effect differs from its saved result')
        elif operation['response'] is not None or effect['result_digest'] is not None or effect['completed_at'] is not None:
            fail('invalid_state', 'Nonterminal effect claims a terminal result')
        if terminal and process not in ('not_started', 'stopped'):
            fail('invalid_state', 'Unresolved process cannot be terminal')
        for field in ('request_digest', 'intent_digest', 'repository_token'):
            sha(effect[field])
        if effect['result_digest'] is not None:
            sha(effect['result_digest'])
        for field in ('phase', 'started_at'):
            string(effect[field], 128)
        if effect['reason'] is not None:
            string(effect['reason'], 128)
        if effect['completed_at'] is not None:
            string(effect['completed_at'], 128)

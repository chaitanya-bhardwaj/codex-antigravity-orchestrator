"""Bounded execution records. These types confer no real executor capability."""
import math
import re
from pathlib import Path, PureWindowsPath
from ..planning.models import (CAPABILITIES, fields, identifier, integer, string, plan,
                               digest, fail)

ACTIVE = ('reserved', 'running', 'returned')
TERMINAL = ('validated', 'failed')


def approved(state, run, observed_context):
    """Pure authority check; the caller supplies its trusted source observation."""
    from ..planning.models import content
    approval = state['plan_approval']
    if not approval:
        fail('plan_approval_required', 'Approve the current project plan first')
    if approval['digest'] != digest(content(state)):
        fail('stale_approval', 'Approved plan changed')
    if state['settings']['permissions']['read'] != 'allow':
        fail('capability_unavailable', 'Scoped context read unavailable')
    if observed_context != state['source_context']:
        fail('stale_context', 'Selected source changed')
    if run and (run['approval_id'] != approval['approval_id'] or run['approved_digest'] != approval['digest']
                or run['settings_digest'] != digest(state['settings'])
                or run['context_digest'] != digest(observed_context)):
        fail('stale_approval', 'Run belongs to an earlier approved plan/settings')


def sha(value):
    if not isinstance(value, str) or re.fullmatch('[a-f0-9]{64}', value) is None:
        fail('invalid_input', 'Expected a SHA-256 identity')
    return value


def collection(value, maximum):
    if not isinstance(value, (list, dict)) or len(value) > maximum:
        fail('invalid_input', 'Collection exceeds its limit')
    return value


def ids(value, maximum=128):
    if not isinstance(value, list):
        fail('invalid_input', 'Expected identifier list')
    collection(value, maximum)
    for item in value:
        identifier(item)
    if len(set(value)) != len(value):
        fail('invalid_input', 'Duplicate identifiers')
    return value


def manifest(value, approved):
    fields(value, (), ('retry_threshold', 'publication_scopes', 'merge_preapproved'))
    result = {'retry_threshold': value.get('retry_threshold', 3),
              'publication_scopes': value.get('publication_scopes', []),
              'merge_preapproved': value.get('merge_preapproved', False)}
    integer(result['retry_threshold'], 1, 10)
    if type(result['merge_preapproved']) is not bool or not isinstance(result['publication_scopes'], list):
        fail('invalid_input', 'Invalid manifest')
    collection(result['publication_scopes'], 32)
    known = {x['id'] for x in approved['requirements']}
    for scope in result['publication_scopes']:
        fields(scope, ('kind', 'target', 'requirement_ids'))
        if scope['kind'] not in ('push', 'deploy'):
            fail('invalid_input', 'Invalid publication kind')
        string(scope['target'], 2000)
        if not ids(scope['requirement_ids']) or not set(scope['requirement_ids']) <= known:
            fail('invalid_input', 'Publication must reference approved requirements')
    return result


def usage(value):
    if value is None:
        return
    fields(value, (), ('input_tokens', 'output_tokens', 'elapsed_seconds'))
    for key, item in value.items():
        if key.endswith('_tokens'):
            integer(item, 0, 10**12)
        elif type(item) not in (float, int) or not math.isfinite(item) or item < 0:
            fail('invalid_input', 'Invalid elapsed time')


def action_input(value, state, run, task_id, *, check_paths=True):
    fields(value, ('kind', 'role', 'scope', 'requirement_ids', 'required_categories', 'known_effects'), ('steps',))
    if value['role'] not in ('codex', 'agy'):
        fail('invalid_input', 'Unknown agent role')
    kind = value['kind']
    if kind not in (*CAPABILITIES, 'combined'):
        fail('invalid_input', 'Unknown action kind')
    categories = set()
    if kind == 'combined':
        steps = value.get('steps')
        if not isinstance(steps, list) or not 1 <= len(steps) <= 10:
            fail('invalid_input', 'Combined action needs 1..10 typed steps')
        for step in steps:
            if step not in CAPABILITIES:
                fail('invalid_input', 'Unknown or nested action step')
        categories.update(steps)
    else:
        if 'steps' in value:
            fail('invalid_input', 'Only combined actions have steps')
        categories.add(kind)
    extras = ids(value['required_categories'], len(CAPABILITIES))
    if not set(extras) <= set(CAPABILITIES):
        fail('invalid_input', 'Unknown permission category')
    categories.update(extras)
    scope = value['scope']
    fields(scope, ('project_root', 'paths'), ('target',))
    if scope['project_root'] != state['project_root']:
        fail('scope_unavailable', 'Action project differs from approved scope')
    if not isinstance(scope['paths'], list):
        fail('invalid_input', 'Expected relative paths')
    collection(scope['paths'], 32)
    if len(set(scope['paths'])) != len(scope['paths']):
        fail('invalid_input', 'Duplicate scope paths')
    for name in scope['paths']:
        string(name, 512)
        p = Path(name)
        if p.is_absolute() or PureWindowsPath(name).drive or '\\' in name or '..' in p.parts or name == '.':
            fail('scope_unavailable', 'Action paths must be contained relative paths')
        resolved = (Path(scope['project_root']) / p).resolve() if check_paths else None
        if check_paths and not resolved.is_relative_to(Path(scope['project_root'])):
            fail('scope_unavailable', 'Action path escapes project')
    if 'target' in scope:
        string(scope['target'], 2000)
    known = set(run['tasks'][task_id]['requirement_ids'])
    if not ids(value['requirement_ids']) or not set(value['requirement_ids']) <= known:
        fail('invalid_input', 'Action must reference its task requirements')
    effects = value['known_effects']
    if not isinstance(effects, list) or not 1 <= len(effects) <= 32:
        fail('invalid_input', 'Describe bounded concrete action effects')
    for effect in effects:
        string(effect, 4000)
    return sorted(categories)


def validate_execution(state):
    execution = state['execution']
    fields(execution, ('runs', 'actions', 'attempts'))
    for name, maximum in (('runs', 16), ('actions', 512), ('attempts', 256)):
        if not isinstance(execution[name], dict):
            fail('invalid_state', 'Expected execution maps')
        collection(execution[name], maximum)
    indexed_actions, indexed_attempts = [], []
    for rid, run in execution['runs'].items():
        identifier(rid)
        fields(run, ('id', 'created_at', 'plan_revision', 'approval_id', 'approved_digest', 'context_digest',
                     'settings_digest', 'approved_plan', 'confirmed_manifest', 'manifest_digest', 'tasks', 'created_operation_id'))
        if run['id'] != rid or run['created_operation_id'] not in state['operations']:
            fail('invalid_state', 'Run identity mismatch')
        identifier(run['approval_id'])
        integer(run['plan_revision'], 0, 1000000)
        for key in ('approved_digest', 'context_digest', 'settings_digest', 'manifest_digest'):
            sha(run[key])
        plan(run['approved_plan'])
        if manifest(run['confirmed_manifest'], run['approved_plan']) != run['confirmed_manifest'] or digest(run['confirmed_manifest']) != run['manifest_digest']:
            fail('invalid_state', 'Invalid run manifest')
        expected = {x['id']: x for x in run['approved_plan']['tasks']}
        if set(run['tasks']) != set(expected):
            fail('invalid_state', 'Run tasks differ from approved graph')
        for tid, task in run['tasks'].items():
            fields(task, ('id', 'dependency_ids', 'requirement_ids', 'acceptance_criteria', 'phase', 'action_ids',
                          'attempt_ids', 'rejection_count', 'escalation_history', 'escalation_decision', 'next_escalation'))
            if task['id'] != tid or any(task[k] != expected[tid][k] for k in ('dependency_ids', 'requirement_ids', 'acceptance_criteria')):
                fail('invalid_state', 'Task references differ from approved graph')
            if task['phase'] not in ('pending', 'active', 'review_pending', 'failed', 'uncertain', 'accepted', 'cancelled'):
                fail('invalid_state', 'Unknown task phase')
            integer(task['rejection_count'], 0, 256)
            integer(task['next_escalation'], 1, 266)
            for aid in ids(task['action_ids'], 512):
                action = execution['actions'][aid]
                if action['run_id'] != rid or action['task_id'] != tid:
                    fail('invalid_state', 'Cross-task action reference')
                indexed_actions.append(aid)
            active = 0
            for aid in ids(task['attempt_ids'], 256):
                attempt = execution['attempts'][aid]
                if attempt['run_id'] != rid or attempt['task_id'] != tid:
                    fail('invalid_state', 'Cross-task attempt reference')
                active += attempt['status'] in ACTIVE
                indexed_attempts.append(aid)
            if active > 1:
                fail('invalid_state', 'Multiple active task attempts')
            if task['phase'] == 'accepted' and not any(
                    execution['attempts'][x].get('review', {}).get('verdict') == 'approve'
                    for x in task['attempt_ids']):
                fail('invalid_state', 'Accepted task lacks matching fixture review')
            if not isinstance(task['escalation_history'], list):
                fail('invalid_state', 'Invalid escalation history')
            for decision in task['escalation_history']:
                fields(decision, ('verdict', 'rationale', 'actor', 'rejected_result_digest', 'operation_id', 'recorded_at'), ('lead_evidence_id',))
                if decision['verdict'] not in ('continue', 'block') or decision['actor'] not in ('user', 'lead'):
                    fail('invalid_state', 'Invalid escalation decision')
                string(decision['rationale'], 4000)
                sha(decision['rejected_result_digest'])
                if decision['actor'] == 'lead':
                    sha(decision['lead_evidence_id'])
            if task['escalation_decision'] != (task['escalation_history'][-1] if task['escalation_history'] else None):
                fail('invalid_state', 'Escalation history mismatch')
    if sorted(indexed_actions) != sorted(execution['actions']) or sorted(indexed_attempts) != sorted(execution['attempts']):
        fail('invalid_state', 'Detached or duplicated execution records')
    for aid, action in execution['actions'].items():
        fields(action, ('id', 'run_id', 'task_id', 'input', 'required_categories', 'payload_digest',
                        'authority_digest', 'created_at', 'decision_status', 'decision'))
        identifier(aid)
        if action['id'] != aid or action['decision_status'] not in ('pending', 'granted', 'denied', 'consumed', 'invalidated', 'allowed'):
            fail('invalid_state', 'Invalid action identity/status')
        sha(action['authority_digest'])
        if digest(action['input']) != action['payload_digest']:
            fail('invalid_state', 'Action content identity mismatch')
        run = execution['runs'][action['run_id']]
        if action['authority_digest'] != digest({'approval': run['approval_id'], 'plan': run['approved_digest'], 'manifest': run['manifest_digest']}):
            fail('invalid_state', 'Action authority differs from its run')
        if action_input(action['input'], state, run, action['task_id'], check_paths=False) != action['required_categories']:
            fail('invalid_state', 'Action category mismatch')
        # Structural validation uses approved scope; current filesystem freshness belongs to dispatch.
        if not set(ids(action['required_categories'], 10)) <= set(CAPABILITIES):
            fail('invalid_state', 'Invalid action categories')
        decision = action['decision']
        if decision is not None:
            fields(decision, ('operation_id', 'time', 'action_digest', 'verdict'))
            sha(decision['action_digest'])
            if decision['verdict'] not in ('allow', 'deny'):
                fail('invalid_state', 'Invalid permission verdict')
    for aid, attempt in execution['attempts'].items():
        fields(attempt, ('id', 'run_id', 'task_id', 'action_id', 'operation_id', 'request_digest', 'authority_digest',
                         'role', 'model', 'effort', 'reservation', 'executor_identity', 'status', 'created_at'),
               ('launch_ack', 'completed_at', 'reason', 'retry_of', 'evidence_digest', 'usage', 'review'))
        if attempt['id'] != aid or attempt['operation_id'] not in state['operations'] or attempt['role'] not in ('codex', 'agy'):
            fail('invalid_state', 'Invalid attempt identity')
        action = execution['actions'][attempt['action_id']]
        if any(attempt[k] != action[k] for k in ('run_id', 'task_id', 'authority_digest')):
            fail('invalid_state', 'Attempt action mismatch')
        if attempt['role'] != action['input']['role']:
            fail('invalid_state', 'Attempt role differs from action')
        if attempt['status'] not in (*ACTIVE, *TERMINAL, 'uncertain'):
            fail('invalid_state', 'Unknown attempt status')
        for key in ('request_digest', 'authority_digest', 'executor_identity'):
            sha(attempt[key])
        string(attempt['model'], 200)
        string(attempt['effort'], 200)
        usage(attempt.get('usage'))
        if 'evidence_digest' in attempt:
            sha(attempt['evidence_digest'])
        if 'review' in attempt:
            review = attempt['review']
            fields(review, ('verdict', 'review_attempt_id', 'result_digest'))
            reviewer = execution['attempts'][review['review_attempt_id']]
            if (attempt['role'] != 'agy' or attempt['status'] != 'validated' or reviewer['role'] != 'codex'
                    or reviewer['status'] != 'validated' or review['verdict'] not in ('approve', 'reject')
                    or any(attempt[k] != reviewer[k] for k in ('run_id', 'task_id'))):
                fail('invalid_state', 'Review attempt does not match builder')
            sha(review['result_digest'])
        if 'retry_of' in attempt:
            previous = execution['attempts'][attempt['retry_of']]
            if previous['id'] == aid or any(previous[k] != attempt[k] for k in ('run_id', 'task_id')):
                fail('invalid_state', 'Invalid retry reference')

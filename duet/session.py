"""Shared session operations and cumulative agent accounting; caller holds session.lock."""
import copy
import math
from .planning.models import PlanningError, fail, integer


def replay(state, operation, request_digest):
    previous = state['operations'].get(operation)
    if previous is None:
        return None
    if previous['request_digest'] != request_digest:
        fail('operation_conflict', 'Operation ID already has different content')
    response = previous['response']
    if response is None:
        fail('attempt_uncertain', 'Operation active or interrupted; inspect evidence')
    if isinstance(response.get('result'), dict) and response['result'].get('git_init_requested'):
        fail('git_init_uncertain', 'Inspect Git metadata before another operation')
    if 'error' in response:
        raise PlanningError(response['error']['code'], response['error']['message'],
                            current_state_version=response['state_version'])
    return copy.deepcopy(response)


def _attempt_records(state):
    """Collect each accounting namespace once, regardless of outcome/status."""
    records = [('codex', a) for a in state['attempts'].values()]
    records += [(a['role'], a) for a in state.get('execution', {}).get('attempts', {}).values()]
    records += [(a['role'], a) for a in state.get('build_state', {}).get('steps', {}).values()]
    if any(role not in ('codex', 'agy') for role, _ in records):
        fail('invalid_state', 'Unknown accounting role')
    return records


def reserve(state, role):
    if role not in ('codex', 'agy'):
        fail('invalid_input', 'Unknown agent role')
    if len(_attempt_records(state)) >= 256:
        fail('quota_exceeded', 'Session attempt quota reached')
    if state['usage'][role] >= state['settings']['call_limits'][role]:
        fail('budget_exhausted', 'Agent call allowance exhausted')
    state['usage'][role] += 1
    return state['usage'][role]


def usage_summary(state, role):
    if role not in ('codex', 'agy'):
        fail('invalid_input', 'Unknown agent role')
    records = [a.get('usage') for recorded_role, a in _attempt_records(state) if recorded_role == role]
    complete = bool(records) and len(records) == state['usage'][role] and all(isinstance(x, dict) for x in records)
    tokens = elapsed = None
    if complete and all(type(x.get(k)) is int and x[k] >= 0 for x in records for k in ('input_tokens', 'output_tokens')):
        tokens = {k: sum(x[k] for x in records) for k in ('input_tokens', 'output_tokens')}
        tokens['total_tokens'] = sum(tokens.values())
    if complete and all(type(x.get('elapsed_seconds')) in (float, int) and math.isfinite(x['elapsed_seconds']) and x['elapsed_seconds'] >= 0 for x in records):
        elapsed = round(sum(x['elapsed_seconds'] for x in records), 3)
    return {'reserved_calls': state['usage'][role], 'remaining_calls': state['settings']['call_limits'][role] - state['usage'][role],
            'tokens': tokens, 'elapsed_seconds': elapsed,
            'call_unit': 'One agent CLI invocation; provider-internal requests are not separate Duet reservations'}


def validate_accounting(state):
    attempts = _attempt_records(state)
    if len(attempts) > 256:
        fail('invalid_state', 'Too many attempts')
    for role in ('codex', 'agy'):
        ordinals = [a['reservation'] for r, a in attempts if r == role]
        for value in ordinals:
            integer(value, 1, state['usage'][role])
        if len(set(ordinals)) != len(ordinals) or state['usage'][role] > state['settings']['call_limits'][role]:
            fail('invalid_state', 'Inconsistent call accounting')

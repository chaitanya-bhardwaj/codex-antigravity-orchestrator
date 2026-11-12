"""Policy decisions are distinct from executor capabilities and OS isolation."""
from ..planning.models import digest


def action_digest(action):
    return digest({k: action[k] for k in ('id', 'run_id', 'task_id', 'input', 'required_categories', 'authority_digest')})


def evaluate(state, run, action):
    categories = action['required_categories']
    controls = state['settings']['permissions']
    if any(controls[k] == 'deny' for k in categories) or action['decision_status'] == 'denied':
        return 'denied', 'permission_denied'
    for category in ('push', 'deploy'):
        if category in categories:
            requested = action['input']
            if not any(s['kind'] == category and s['target'] == requested['scope'].get('target')
                       and set(requested['requirement_ids']) <= set(s['requirement_ids'])
                       for s in run['confirmed_manifest']['publication_scopes']):
                return 'denied', 'publication_scope_required'
    asks = any(controls[k] == 'ask' for k in categories)
    asks |= 'merge' in categories and not run['confirmed_manifest']['merge_preapproved']
    if asks:
        decision = action['decision']
        if (action['decision_status'] != 'granted' or decision is None or decision['verdict'] != 'allow'
                or decision['action_digest'] != action_digest(action)):
            return 'pending', 'permission_required'
    if action['decision_status'] in ('consumed', 'invalidated'):
        return 'denied', 'permission_consumed'
    return 'allowed', None

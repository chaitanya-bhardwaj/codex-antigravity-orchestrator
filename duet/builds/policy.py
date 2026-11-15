"""Bounded build policy and criterion identities, never executable configuration."""
import hashlib
from ..planning.models import fields, integer, fail
from ..workspaces.models import portable_path

CHECKS = ('python-syntax-v1', 'python-unittest-v1', 'web-static-v1')


def criterion_ids(task):
    return [task['id'] + ':' + str(index) + ':' + hashlib.sha256(text.encode('utf-8')).hexdigest()
            for index, text in enumerate(task['acceptance_criteria'])]


def normalize(value):
    fields(value, ('read_paths', 'checks', 'execution_policy'),
           ('context_limit', 'agent_seconds', 'check_seconds'))
    paths, checks = value['read_paths'], value['checks']
    if (not isinstance(paths, list) or len(paths) > 32
            or not isinstance(checks, list) or len(checks) > len(CHECKS)):
        fail('invalid_input', 'Build policy collections exceed limits')
    for path in paths:
        portable_path(path)
    if len({path.casefold() for path in paths}) != len(paths):
        fail('invalid_input', 'Duplicate or case-colliding context paths')
    if any(not isinstance(item, str) or item not in CHECKS for item in checks) or len(set(checks)) != len(checks):
        fail('invalid_input', 'Only named built-in checks may be selected')
    mode = value['execution_policy']
    if mode not in ('static', 'trusted-host', 'required-isolation'):
        fail('invalid_input', 'Unknown check execution policy')
    result = {'read_paths': list(paths), 'checks': list(checks), 'execution_policy': mode,
              'context_limit': value.get('context_limit', 1048576),
              'agent_seconds': value.get('agent_seconds', 90), 'check_seconds': value.get('check_seconds', 60)}
    integer(result['context_limit'], 1, 1048576)
    integer(result['agent_seconds'], 1, 900)
    integer(result['check_seconds'], 1, 120)
    return result


def execution_risks(policy, controls):
    if policy['execution_policy'] == 'required-isolation':
        fail('required_isolation_unavailable', 'No verified isolated check runner is installed')
    if 'python-unittest-v1' not in policy['checks']:
        return []
    if policy['execution_policy'] != 'trusted-host':
        fail('execution_policy_required', 'Project-code tests require explicit trusted-host consent or verified isolation')
    if any(controls[category] == 'deny' for category in ('install', 'delete', 'merge', 'push', 'deploy')):
        fail('execution_policy_required', 'Trusted-host tests cannot enforce the selected indirect-effect denials')
    return ['Project-controlled test code executes with the host user permissions',
            'No filesystem or network containment; indirect deletion, installation or publication is possible',
            'Test code may invoke external services and incur spending outside Duet accounting',
            'Only run trusted project code; permission categories govern broker actions, not arbitrary code effects']

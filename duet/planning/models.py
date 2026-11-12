"""Planning data validation. No project execution is authorized by these records."""
import hashlib
import json
import re


class PlanningError(ValueError):
    def __init__(self, code, message, *, current_state_version=None):
        super().__init__(message)
        self.code, self.current_state_version = code, current_state_version


def fail(code, message):
    raise PlanningError(code, message)


def fields(value, required, optional=()):
    if not isinstance(value, dict) or not set(required) <= set(value) or set(value) - set(required) - set(optional):
        fail('invalid_input', 'Missing or unknown object fields')
    return value


def string(value, maximum=20000):
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        fail('invalid_input', 'Expected bounded nonempty text')
    return value


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,127}', value):
        fail('invalid_input', 'Invalid identifier')
    return value


def integer(value, low=0, high=10000):
    if type(value) is not int or not low <= value <= high:
        fail('invalid_input', 'Expected a bounded integer')
    return value


def digest(value):
    raw = json.dumps({'digest_version': 1, 'content': value}, ensure_ascii=False,
                     allow_nan=False, sort_keys=True, separators=(',', ':')).encode('utf-8')
    return hashlib.sha256(raw).hexdigest()


CAPABILITIES = ('read', 'edit', 'test', 'install', 'delete', 'commit', 'merge', 'push', 'deploy', 'lead_switch')


def settings(value):
    fields(value, ('preset', 'call_limits'), ('permissions', 'models', 'efforts'))
    if value['preset'] not in ('basic-approvals', 'all-approved'):
        fail('invalid_input', 'Unsupported permission preset')
    fields(value['call_limits'], ('codex', 'agy'))
    for limit in value['call_limits'].values():
        integer(limit)
    controls = {key: ('allow' if value['preset'] == 'all-approved' or key in ('read', 'edit', 'test', 'commit') else 'ask')
                for key in CAPABILITIES}
    overrides = value.get('permissions', {})
    fields(overrides, (), CAPABILITIES)
    for key, decision in overrides.items():
        if decision not in ('allow', 'ask', 'deny'):
            fail('invalid_input', 'Permission must be allow, ask or deny')
        controls[key] = decision
    models = value.get('models', {'codex': 'gpt-6.1-sol', 'agy': 'gemini-3.8-flash-high'})
    efforts = value.get('efforts', {'codex': 'medium', 'agy': 'high'})
    for group in (models, efforts):
        fields(group, ('codex', 'agy'))
        for item in group.values():
            string(item, 200)
    return {'preset': value['preset'], 'permissions': controls, 'models': dict(models),
            'efforts': dict(efforts), 'call_limits': dict(value['call_limits'])}


def texts(value, minimum=0, maximum=32):
    if not isinstance(value, list) or not minimum <= len(value) <= maximum:
        fail('invalid_input', 'Expected a bounded text list')
    for item in value:
        string(item, 4000)


def plan(value):
    fields(value, ('requirements', 'tasks', 'questions', 'assumptions', 'observed_behavior', 'requested_changes'))
    for key in ('assumptions', 'observed_behavior', 'requested_changes'):
        texts(value[key])
    for key in ('requirements', 'tasks', 'questions'):
        if not isinstance(value[key], list) or len(value[key]) > 128:
            fail('invalid_input', 'Plan collections are limited to 128 items')
    requirement_ids, task_ids, question_ids = set(), set(), set()
    for requirement in value['requirements']:
        fields(requirement, ('id', 'intent', 'description', 'priority', 'verification'))
        item_id = identifier(requirement['id'])
        if item_id in requirement_ids:
            fail('invalid_input', 'Duplicate requirement identifier')
        requirement_ids.add(item_id)
        string(requirement['intent'], 2000)
        string(requirement['description'], 4000)
        if requirement['priority'] not in ('required', 'optional'):
            fail('invalid_input', 'Requirement priority must be required or optional')
        texts(requirement['verification'], 1)
    for task in value['tasks']:
        fields(task, ('id', 'intent', 'title', 'requirement_ids', 'dependency_ids', 'acceptance_criteria'))
        item_id = identifier(task['id'])
        if item_id in task_ids:
            fail('invalid_input', 'Duplicate task identifier')
        task_ids.add(item_id)
        string(task['intent'], 2000)
        string(task['title'], 4000)
        texts(task['requirement_ids'], 1)
        texts(task['dependency_ids'])
        texts(task['acceptance_criteria'], 1)
        if not set(task['requirement_ids']) <= requirement_ids:
            fail('invalid_input', 'Task references an unknown requirement')
    dependencies = {task['id']: set(task['dependency_ids']) for task in value['tasks']}
    for refs in dependencies.values():
        if not refs <= task_ids:
            fail('invalid_input', 'Task references an unknown dependency')
    visiting, visited = set(), set()
    def visit(item_id):
        if item_id in visiting:
            fail('invalid_input', 'Task dependencies contain a cycle')
        if item_id in visited:
            return
        visiting.add(item_id)
        for ref in dependencies[item_id]:
            visit(ref)
        visiting.remove(item_id)
        visited.add(item_id)
    for item_id in task_ids:
        visit(item_id)
    for question in value['questions']:
        fields(question, ('id', 'text', 'impact', 'required'))
        item_id = identifier(question['id'])
        if item_id in question_ids or type(question['required']) is not bool:
            fail('invalid_input', 'Invalid or duplicate question')
        question_ids.add(item_id)
        string(question['text'], 4000)
        string(question['impact'], 4000)
    return value


def install_plan(state, value):
    plan(value)
    old = state.get('plan')
    retired = state['retired_ids']
    for kind in ('requirements', 'tasks'):
        previous = {item['id']: item for item in old[kind]} if old else {}
        incoming = {item['id']: item for item in value[kind]}
        for item_id, item in incoming.items():
            if kind + ':' + item_id in retired:
                fail('invalid_input', 'Retired identifiers cannot be reused')
            if item_id in previous and item['intent'] != previous[item_id]['intent']:
                fail('invalid_input', 'Existing identifier intent cannot be repurposed; use a new ID')
        for item_id in set(previous) - set(incoming):
            retired.append(kind + ':' + item_id)
    questions = {q['id']: q for q in value['questions']}
    state['answers'] = {key: answer for key, answer in state['answers'].items()
                        if key in questions and answer['question_digest'] == digest(questions[key])}
    state['plan'] = value


def content(state):
    return {key: state[key] for key in ('brief', 'project_root', 'project_kind', 'selected_files',
                                      'settings', 'source_context', 'plan', 'answers')}


def consent_digest(state):
    return digest({key: state[key] for key in ('project_root', 'project_kind', 'selected_files')}
                  | {'models': state['settings']['models'], 'efforts': state['settings']['efforts'],
                     'call_limits': state['settings']['call_limits']})


def revise(state):
    if state['plan_approval']:
        state['approval_history'].append(state['plan_approval'])
    state['plan_approval'] = None
    state['plan_revision'] += 1


def readiness(state):
    blockers = []
    if state['project_kind'] not in ('python-cli', 'small-web'):
        blockers.append('unsupported_project_kind')
    if state['settings']['permissions']['read'] != 'allow':
        blockers.append('read_permission_required')
    if state['source_context'].get('git', {}).get('available') is False:
        blockers.append('git_tool_unavailable')
    if not state['plan'] or not state['plan']['requirements'] or not state['plan']['tasks']:
        blockers.append('plan_required')
    elif any(q['required'] and q['id'] not in state['answers'] for q in state['plan']['questions']):
        blockers.append('unresolved_questions')
    if state['plan']:
        covered = {item for task in state['plan']['tasks'] for item in task['requirement_ids']}
        if any(r['priority'] == 'required' and r['id'] not in covered for r in state['plan']['requirements']):
            blockers.append('uncovered_requirements')
    if unresolved_attempts(state):
        blockers.append('attempt_uncertain')
    attempts = list(state['attempts'].values())
    if attempts and attempts[-1]['status'] == 'failed' and attempts[-1].get('reason') in (
            'authentication_required', 'provider_limited', 'capability_unavailable', 'unknown_agent_error', 'deadline_exceeded'):
        blockers.append(attempts[-1]['reason'])
    return blockers


def unresolved_attempts(state):
    superseded = {a.get('retry_of') for a in state['attempts'].values() if a['status'] == 'completed'}
    return [a['id'] for a in state['attempts'].values() if a['status'] == 'uncertain' and a['id'] not in superseded]


def status(state):
    blockers = readiness(state)
    if any(a['status'] in ('reserved', 'running') for a in state['attempts'].values()):
        return 'planning'
    if any(item not in ('plan_required', 'unresolved_questions') for item in blockers):
        return 'blocked'
    if 'unresolved_questions' in blockers:
        return 'awaiting_answer'
    if state['plan_approval']:
        return 'approved'
    return 'draft' if blockers else 'awaiting_approval'

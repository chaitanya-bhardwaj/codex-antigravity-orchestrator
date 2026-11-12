"""Deterministic, in-process fixtures. Never a real agent or an executable loader."""
import copy
from ..planning.models import digest, fail


class FixtureExecutor:
    def __init__(self, *, outcome='ok', hook=None, review=None):
        if outcome not in ('ok', 'fail', 'invalid'):
            fail('invalid_input', 'Unknown fixture outcome')
        self.outcome, self.hook, self.review = outcome, hook, copy.deepcopy(review)
        self.calls = 0
        self.identity = digest({'fixture': 'execution-v1', 'outcome': outcome, 'review': review})

    async def __call__(self, request):
        self.calls += 1
        if self.hook:
            await self.hook(request)
        if self.outcome == 'fail':
            fail('executor_failed', 'Deterministic fixture failure')
        if self.outcome == 'invalid':
            return {'unexpected': True}
        result = {'summary': 'Simulated result; no project change',
                  'usage': {'input_tokens': 7, 'output_tokens': 3, 'elapsed_seconds': 0.0}}
        if self.review is not None:
            result['review'] = copy.deepcopy(self.review)
        return result


def sample_plan():
    return {'requirements': [{'id': 'R1', 'intent': 'Preserve greeting', 'description': 'Keep default hello',
                              'priority': 'required', 'verification': ['Default greeting remains hello']}],
            'tasks': [{'id': tid, 'intent': title, 'title': title, 'requirement_ids': ['R1'],
                       'dependency_ids': deps, 'acceptance_criteria': ['Simulated requirement check']}
                      for tid, title, deps in (('T1', 'Greeting option', []), ('T2', 'Usage instructions', []),
                                               ('T3', 'Combined verification', ['T1']))],
            'questions': [], 'assumptions': [], 'observed_behavior': ['Selected source prints hello'],
            'requested_changes': ['Plan bounded greeting behavior']}


async def demo(request):
    import asyncio
    import uuid
    from pathlib import Path
    from ..planning.models import fields, identifier, string
    from ..planning.service import PlanningService
    from ..state import atomic_json
    from .service import ExecutionService
    fields(request, ('operation_id', 'destination'))
    identifier(request['operation_id'])
    string(request['destination'], 4096)
    root = Path(request['destination']).resolve()
    if not root.parent.is_dir():
        fail('scope_unavailable', 'Demo output parent must already exist')
    try:
        root.mkdir(mode=0o700)
    except FileExistsError:
        fail('operation_conflict', 'Demo destination exists; preserve it and choose a new one')
    project = root / 'sample-project'
    project.mkdir()
    source = project / 'main.py'
    original = b"print('hello')\n"
    source.write_bytes(original)
    planning = PlanningService(root / 'session')
    created = planning.create({'operation_id': 'demo-create', 'brief': 'Simulated greeting project only',
        'project_root': str(project), 'project_kind': 'python-cli', 'selected_files': ['main.py'],
        'settings': {'preset': 'basic-approvals', 'call_limits': {'codex': 12, 'agy': 12}}})
    assert created['state_version'] == 0
    service = ExecutionService(root / 'session')
    def req(**extra):
        return {'operation_id': uuid.uuid4().hex, 'expected_state_version': planning._current()['state_version'], **extra}
    planning.confirm_planning(req(confirmed_digest=planning.show()['result']['planning_digest']))
    async def lead(_):
        return sample_plan()
    await planning.generate(req(intent='Simulated plan'), lead=lead)
    planning.approve(req(confirmed_digest=planning.show()['result']['plan_digest']))
    def prepare():
        manifest = {'retry_threshold': 1}
        preview = service.preview(req(manifest=manifest))
        return service.prepare(req(manifest=manifest, confirmed_digest=preview['result']['preparation_digest']))['result']['run_id']
    run_id = prepare()
    def action(tid='T1', kind='edit', role='agy', steps=None):
        value = {'kind': kind, 'role': role, 'scope': {'project_root': str(project), 'paths': ['main.py']},
                 'requirement_ids': ['R1'], 'required_categories': [], 'known_effects': ['Simulated work only; no target edits']}
        if steps:
            value['steps'] = steps
        return service.request_action(req(run_id=run_id, task_id=tid, action=value))['result']['action_id']
    def decide(aid, verdict):
        record = service.show()['result']['actions'][aid]
        return service.decide(req(run_id=run_id, action_id=aid, action_digest=record['action_digest'], decision=verdict))
    async def review(bid, verdict):
        attempt = planning._current()['execution']['attempts'][bid]
        evidence, _ = service._read_evidence(bid, attempt)
        value = {'builder_attempt_id': bid, 'builder_result_digest': evidence['result_digest'], 'verdict': verdict,
                 'checks': ['Simulated exact-result check'], 'fixes': ['Fix simulated defect'] if verdict == 'reject' else []}
        await service.dispatch(req(action_id=action(kind='read', role='codex')), executor=FixtureExecutor(review=value))
        return evidence['result_digest']
    first = action(kind='combined', steps=['edit', 'install'])
    decide(first, 'deny')
    second = action(kind='combined', steps=['edit', 'install'])
    decide(second, 'allow')
    built = await service.dispatch(req(action_id=second), executor=FixtureExecutor())
    bid = built['result']['attempt_id']
    rejected_digest = await review(bid, 'reject')
    service.resolve_escalation(req(run_id=run_id, task_id='T1', rejected_result_digest=rejected_digest,
                                   decision='continue', rationale='Scoped simulated correction'))
    fixed = await service.dispatch(req(action_id=action(), retry_of=bid), executor=FixtureExecutor())
    await review(fixed['result']['attempt_id'], 'approve')
    async def interrupted(_):
        raise asyncio.CancelledError()
    try:
        await service.dispatch(req(action_id=action('T2')), executor=FixtureExecutor(hook=interrupted))
    except asyncio.CancelledError:
        pass
    uncertain_id = list(planning._current()['execution']['attempts'])[-1]
    service.reconcile(req(attempt_id=uncertain_id))
    uncertain = planning._current()['execution']['attempts'][uncertain_id]
    await service.dispatch(req(action_id=action('T2'), retry_of=uncertain_id,
                               confirmed_uncertain_effects_digest=service.uncertain_digest(uncertain)), executor=FixtureExecutor())
    independent_ready = service.show()['result']['runs'][run_id]['tasks']['T3']['status'] == 'ready'
    planning.configure(req(settings={'preset': 'all-approved', 'call_limits': {'codex': 12, 'agy': 12},
                                     'permissions': {'delete': 'deny'}}))
    planning.approve(req(confirmed_digest=planning.show()['result']['plan_digest']))
    run_id = prepare()
    allowed = action(kind='install')
    denied = action(kind='delete')
    shown = service.show()['result']
    assert source.read_bytes() == original
    result = {'simulated': True, 'operation_id': request['operation_id'], 'session': str(planning.store.root),
              'initial_state_version': 0, 'agent_processes': 0, 'source_unchanged': True,
              'independent_task_ready': independent_ready, 'project_execution_complete': False,
              'all_approved_policy': shown['actions'][allowed]['decision_status'],
              'deny_override_policy': shown['actions'][denied]['decision_status'], 'usage': shown['usage']}
    atomic_json(root / 'report.json', result)
    return result

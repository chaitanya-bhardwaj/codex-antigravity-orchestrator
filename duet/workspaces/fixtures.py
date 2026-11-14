"""Fresh, actual-file Git fixture. No provider, executor or existing-project target."""
import asyncio
import time
import uuid
from pathlib import Path

from ..planning.models import fields, identifier, fail
from ..planning.service import PlanningService
from ..execution.service import ExecutionService
from ..execution.fixtures import sample_plan
from ..process import run_process
from ..state import atomic_json
from .git import GitRepository, controlled_source
from .models import absolute
from .service import WorkspaceService, native_path

MAIN = b"print('hello')\n"
IGNORE = b'ignored.txt\n'
CANDIDATE = b"print('demo candidate')\n"


def bootstrap(source):
    """Only the exact fixed fresh fixture may use init/add/commit."""
    native_path(source)
    if set(p.name for p in source.iterdir()) != {'main.py', '.gitignore'}:
        fail('operation_conflict', 'Fixture bootstrap requires only the fresh fixed source files')
    for name, raw in (('main.py', MAIN), ('.gitignore', IGNORE)):
        native_path(source / name, directory=False)
        if (source / name).read_bytes() != raw:
            fail('operation_conflict', 'Fixture source differs from the fixed bootstrap')
    git = GitRepository(source)
    try:
        git._open_profile()
        version = git._capability_version()
        for n, command in enumerate((('init', '--quiet', '--initial-branch=main'),
                ('add', '--', 'main.py', '.gitignore'), ('commit', '--quiet', '-m', 'Duet offline fixture base'))):
            env = dict(git.env)
            if n == 2:
                env.update(GIT_AUTHOR_NAME='Duet', GIT_COMMITTER_NAME='Duet',
                    GIT_AUTHOR_EMAIL='checkpoint@duet.invalid', GIT_COMMITTER_EMAIL='checkpoint@duet.invalid',
                    GIT_AUTHOR_DATE='1700000000 +0000', GIT_COMMITTER_DATE='1700000000 +0000')
            remaining = 120 - (time.monotonic() - git.started)
            if remaining <= 0:
                fail('deadline_exceeded', 'Fixture bootstrap exceeded its deadline')
            result = asyncio.run(run_process([*git.prefix, *command], source, git.private / ('bootstrap-' + str(n)),
                min(30, remaining), env=env, output_limit=131072, require_process_proof=True))
            if result['exit'] != 0 or result.get('process_proof', {}).get('stopped') is not True:
                fail('capability_unavailable', 'Native Git did not establish the supported fixture bootstrap')
            if n == 0:
                git._verify_attribute_profile()
        return version
    finally:
        git.__exit__(None, None, None)


def demo(request):
    fields(request, ('operation_id', 'destination'))
    identifier(request['operation_id'])
    absolute(request['destination'])
    root = Path(request['destination'])
    native_path(root.parent)
    if str(root) != str(root.resolve()):
        fail('scope_unavailable', 'Demo destination must be canonical')
    try:
        root.mkdir(mode=0o700)
    except FileExistsError:
        fail('operation_conflict', 'Demo destination exists; preserve it and choose a fresh directory')
    source, session, work = (root / name for name in ('source', 'session', 'work-root'))
    source.mkdir()
    work.mkdir()
    (source / 'main.py').write_bytes(MAIN)
    (source / '.gitignore').write_bytes(IGNORE)
    git_version = bootstrap(source)
    (source / 'untracked.txt').write_bytes(b'keep untracked sentinel')
    (source / 'ignored.txt').write_bytes(b'keep ignored sentinel')
    files = {p.name: p.read_bytes() for p in source.iterdir() if p.is_file()}
    index = (source / '.git/index').read_bytes()
    with GitRepository(source) as git:
        refs = git.refs()
    planning = PlanningService(session, source_inspector=controlled_source)
    initial = planning.create({'operation_id': 'fixture-create', 'brief': 'Fixed offline workspace demonstration',
        'project_root': str(source), 'project_kind': 'python-cli', 'selected_files': ['main.py'],
        'settings': {'preset': 'basic-approvals', 'call_limits': {'codex': 2, 'agy': 1}}})
    if initial['state_version'] != 0:
        fail('evidence_conflict', 'Fresh fixture session did not start at version zero')
    def req(**extra):
        return {'operation_id': uuid.uuid4().hex, 'expected_state_version': planning._current()['state_version'], **extra}
    planning.confirm_planning(req(confirmed_digest=planning.show()['result']['planning_digest']))
    async def lead(_):
        return sample_plan()
    asyncio.run(planning.generate(req(intent='Fixed offline fixture plan'), lead=lead))
    planning.approve(req(confirmed_digest=planning.show()['result']['plan_digest']))
    execution = ExecutionService(session, source_inspector=controlled_source)
    preview = execution.preview(req(manifest={}))
    run_id = execution.prepare(req(manifest={}, confirmed_digest=preview['result']['preparation_digest']))['result']['run_id']
    usage = dict(planning._current()['usage'])
    service = WorkspaceService(session)
    copies = []
    for task in ('T1', 'T2'):
        proposed = {'expected_state_version': planning._current()['state_version'], 'run_id': run_id,
            'task_id': task, 'workspace_id': uuid.uuid4().hex, 'policy': {'work_root': str(work),
                'edit_paths': ['main.py'], 'new_paths': [], 'delete_paths': [], 'candidate_commits': 'ask'}}
        shown = service.preview_create(proposed)
        created = service.create({**proposed, 'operation_id': uuid.uuid4().hex,
            'confirmed_digest': shown['result']['confirmation_digest']})
        copies.append(created['result'])
    first, second = copies
    (Path(first['path']) / 'main.py').write_bytes(CANDIDATE)
    separated = (Path(second['path']) / 'main.py').read_bytes() == MAIN
    proposed = {'workspace_id': first['workspace_id'], 'expected_state_version': planning._current()['state_version']}
    shown = service.preview_capture(proposed)
    captured = service.capture({**proposed, 'operation_id': uuid.uuid4().hex,
        'confirmed_digest': shown['result']['confirmation_digest']})['result']
    with GitRepository(source) as git:
        tree = git.read_tree(captured['commit_id'])
        exact = git.blob(tree['main.py']['oid']) == CANDIDATE
    proposed = {'workspace_id': second['workspace_id'], 'expected_state_version': planning._current()['state_version']}
    shown = service.preview_remove(proposed)
    removed = service.remove({**proposed, 'operation_id': uuid.uuid4().hex,
        'confirmed_digest': shown['result']['confirmation_digest']})['result']
    with GitRepository(source) as git:
        after = git.refs()
    candidate_record = planning._current()['workspace_state']['candidates'][captured['candidate_id']]
    report = {'operation_id': request['operation_id'], 'actual_git': True, 'simulated_lead': True,
        'agent_calls': 0, 'simulated_reservations': usage, 'git_version': git_version,
        'initial_state_version': initial['state_version'], 'session': str(session),
        'workspace_ids': [copy['workspace_id'] for copy in copies], 'candidate': candidate_record,
        'source_preserved': all((source / name).read_bytes() == raw for name, raw in files.items()),
        'index_preserved': (source / '.git/index').read_bytes() == index,
        'starting_refs_preserved': all(after.get(name) == oid for name, oid in refs.items()),
        'candidate_exact': exact, 'separate_workspaces': separated,
        'retained_refs': after.get(first['task_ref']) == captured['commit_id']
            and after.get(second['task_ref']) == second['base_commit'],
        'clean_copy_removed': not Path(second['path']).exists() and removed['lifecycle'] == 'removed',
        'usage_preserved': planning._current()['usage'] == usage, 'project_execution_complete': False}
    if not all(report[key] for key in ('source_preserved', 'index_preserved', 'starting_refs_preserved',
            'candidate_exact', 'separate_workspaces', 'clean_copy_removed', 'usage_preserved', 'retained_refs')):
        fail('evidence_conflict', 'Fixed offline journey did not preserve its required boundaries')
    atomic_json(root / 'report.json', report)
    return service.envelope(planning._current(), report)

"""Disposable approved sessions for build tests; never an account/model launcher."""
import asyncio
import copy
import json
import os
from pathlib import Path
import subprocess
import tempfile
import uuid

from duet.execution.service import ExecutionService
from duet.planning.service import PlanningService


PLAN = json.loads((Path(__file__).parent / 'fixtures/execution/plan.json').read_text())


class BuildFixture:
    """Own a fresh source/session and optionally real Git resources for a loop."""

    def __init__(self, case, *, git=False):
        temporary = tempfile.TemporaryDirectory()
        case.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.project = self.root / 'source'
        self.project.mkdir()
        self.source = self.project / 'main.py'
        self.source.write_bytes(b"print('hello')\n")
        self.has_git = git
        if git:
            self.git('init', '--quiet')
            self.git('config', 'user.name', 'Duet fixture')
            self.git('config', 'user.email', 'fixture@duet.invalid')
            self.git('add', 'main.py')
            self.git('commit', '--quiet', '-m', 'Disposable fixture base')
        self.planning = PlanningService(self.root / 'session')
        self.planning.create({'operation_id': 'create', 'brief': 'Disposable build fixture',
            'project_root': str(self.project), 'project_kind': 'python-cli',
            'selected_files': ['main.py'], 'settings': {'preset': 'basic-approvals',
                'call_limits': {'codex': 12, 'agy': 12}}})
        self.planning.confirm_planning(self.request(
            confirmed_digest=self.planning.show()['result']['planning_digest']))

        async def lead(_):
            return copy.deepcopy(PLAN)

        asyncio.run(self.planning.generate(self.request(intent='Fixture plan'), lead=lead))
        self.planning.approve(self.request(
            confirmed_digest=self.planning.show()['result']['plan_digest']))
        self.execution = ExecutionService(self.planning.store.root)
        self.prepare_run()

    def request(self, **extra):
        return {'operation_id': uuid.uuid4().hex,
                'expected_state_version': self.planning._current()['state_version'], **extra}

    def prepare_run(self):
        preview = self.execution.preview(self.request(manifest={}))
        response = self.execution.prepare(self.request(manifest={},
            confirmed_digest=preview['result']['preparation_digest']))
        self.run_id = response['result']['run_id']
        return response

    def git(self, *args):
        env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
        env.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
                   GIT_TERMINAL_PROMPT='0')
        return subprocess.check_output(['git', '-c', 'core.autocrlf=false', '-c',
            'commit.gpgsign=false', '-c', 'core.hooksPath=' + os.devnull,
            '-C', str(self.project), *args], env=env, stderr=subprocess.PIPE,
            timeout=30).strip()

    def workspace(self, *, task_id='T1'):
        if not self.has_git:
            raise ValueError('Real workspaces require a disposable Git fixture')
        from duet.workspaces.service import WorkspaceService
        service = WorkspaceService(self.planning.store.root)
        (self.root / 'work-root').mkdir(exist_ok=True)
        value = {'expected_state_version': self.planning._current()['state_version'],
                 'run_id': self.run_id, 'task_id': task_id, 'workspace_id': uuid.uuid4().hex,
                 'policy': {'work_root': str(self.root / 'work-root'),
                            'edit_paths': ['main.py'], 'new_paths': [],
                            'delete_paths': [], 'candidate_commits': 'allow'}}
        preview = service.preview_create(value)
        created = service.create({**value, 'operation_id': uuid.uuid4().hex,
            'confirmed_digest': preview['result']['confirmation_digest']})
        return service, value['workspace_id'], Path(created['result']['path'])

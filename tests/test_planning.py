import asyncio
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from duet.planning.models import PlanningError, digest, plan, settings
from duet.planning.service import PlanningService, content, git
from duet.planning.store import Store
from duet.platform import FileLock
from duet.state import atomic_json


FIXTURE = json.loads((Path(__file__).parent / 'fixtures/planning/plan.json').read_text())


class PlanningTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.project = self.root / 'project'
        self.project.mkdir()
        (self.project / 'main.py').write_text("print('hello')\n", encoding='utf-8')
        self.service = PlanningService(self.root / 'session')
        self.create_request = {'operation_id': 'create', 'brief': 'Add a greeting option',
                               'project_root': str(self.project), 'project_kind': 'python-cli',
                               'selected_files': ['main.py'],
                               'settings': {'preset': 'basic-approvals', 'call_limits': {'codex': 2, 'agy': 3}}}
        self.service.create(self.create_request)
        self.counter = 0

    async def asyncTearDown(self):
        self.tmp.cleanup()

    def request(self, **kwargs):
        self.counter += 1
        return {'operation_id': 'op' + str(self.counter),
                'expected_state_version': self.service.show()['state_version'], **kwargs}

    def confirm(self):
        shown = self.service.show()
        return self.service.confirm_planning(self.request(confirmed_digest=shown['result']['planning_digest']))

    async def generated(self, value=None):
        self.confirm()
        async def lead(request):
            self.assertIn('prompt_identity', request)
            self.assertIn('Do not build', request['instructions'])
            return copy.deepcopy(value or FIXTURE)
        return await self.service.generate(self.request(intent='Make a plan'), lead=lead)

    def approve(self):
        return self.service.approve(self.request(confirmed_digest=self.service.show()['result']['plan_digest']))

    def assert_code(self, code, function, *args, **kwargs):
        with self.assertRaises(PlanningError) as raised:
            function(*args, **kwargs)
        self.assertEqual(raised.exception.code, code)

    async def test_complete_simulated_journey_preserves_source_and_approval_does_not_build(self):
        original = (self.project / 'main.py').read_bytes()
        await self.generated()
        approval = self.approve()
        self.assertEqual(approval['status'], 'approved')
        self.assertFalse(approval['result']['build_started'])
        restored = PlanningService(self.service.store.root).show()
        self.assertEqual(restored['result']['plan_approval'], approval['result']['approval'])
        self.assertEqual(restored['result']['usage']['codex']['reserved_calls'], 1)
        self.assertEqual(restored['result']['usage']['agy']['reserved_calls'], 0)
        self.assertIsNone(restored['result']['usage']['codex']['tokens'])
        self.assertEqual((self.project / 'main.py').read_bytes(), original)
        output = self.root / 'handoff'
        self.service.export({'destination': str(output)})
        self.assertTrue(json.loads((output / 'plan.json').read_text())['approval'])
        self.assertIn('not a completed build', (output / 'plan.md').read_text())
        self.assertFalse((self.project / '.git').exists())

    async def test_generation_requires_consent_and_live_adapter_fails_before_reserving(self):
        called = False
        async def lead(request):
            nonlocal called
            called = True
        with self.assertRaises(PlanningError) as error:
            await self.service.generate(self.request(intent='plan'), lead=lead)
        self.assertEqual(error.exception.code, 'planning_consent_required')
        self.assertFalse(called)
        self.confirm()
        with patch('duet.planning.codex.CodexLead.prepare', side_effect=PlanningError('capability_unavailable', 'Fixture capability failure')):
            with self.assertRaises(PlanningError) as error:
                await self.service.generate(self.request(intent='plan'))
        self.assertEqual(error.exception.code, 'capability_unavailable')
        self.assertEqual(self.service.show()['result']['usage']['codex']['reserved_calls'], 0)

    async def test_approval_replay_stale_sessions_and_change_invalidation(self):
        await self.generated()
        request = self.request(confirmed_digest=self.service.show()['result']['plan_digest'])
        first = self.service.approve(request)
        self.assertEqual(self.service.approve(request), first)
        stale = self.request(settings={'preset': 'all-approved', 'call_limits': {'codex': 4, 'agy': 3}})
        self.service.configure(self.request(settings={'preset': 'basic-approvals', 'call_limits': {'codex': 3, 'agy': 3}}))
        self.assert_code('stale_state', self.service.configure, stale)
        shown = self.service.show()
        self.assertIsNone(shown['result']['plan_approval'])
        self.assertEqual(shown['result']['usage']['codex']['reserved_calls'], 1)
        self.assertIsNone(self.service._current()['planning_consent'])
        self.assertEqual(len(self.service._current()['approval_history']), 1)
        self.assertEqual(self.service.approve(request), first)  # Saved response, no new approval.
        self.assertIsNone(self.service._current()['plan_approval'])

    async def test_build_only_permission_change_keeps_planning_consent(self):
        self.confirm()
        consent = self.service._current()['planning_consent']
        self.service.configure(self.request(settings={'preset': 'basic-approvals', 'call_limits': {'codex': 2, 'agy': 3},
                                                      'permissions': {'push': 'deny'}}))
        self.assertEqual(self.service._current()['planning_consent'], consent)
        basic = self.service.show()['result']['settings']['permissions']
        self.assertEqual((basic['read'], basic['install'], basic['merge'], basic['push']), ('allow', 'ask', 'ask', 'deny'))
        all_approved = settings({'preset': 'all-approved', 'call_limits': {'codex': 1, 'agy': 1}, 'permissions': {'deploy': 'deny'}})
        self.assertEqual(all_approved['permissions']['install'], 'allow')
        self.assertEqual(all_approved['permissions']['deploy'], 'deny')

    async def test_required_questions_and_changed_questions_do_not_inherit_answers(self):
        value = copy.deepcopy(FIXTURE)
        value['questions'] = [{'id': 'Q1', 'text': 'Which greeting?', 'impact': 'Changes output', 'required': True}]
        await self.generated(value)
        self.assert_code('unresolved_questions', self.approve)
        self.service.answer(self.request(answers={'Q1': 'hello'}))
        self.approve()
        value['questions'][0]['text'] = 'Which output language?'
        self.service.revise(self.request(plan=value))
        self.assertFalse(self.service.show()['result']['answers'])
        self.assert_code('unresolved_questions', self.approve)

    async def test_plan_validation_cycles_references_and_id_retirement(self):
        for change in ('cycle', 'reference', 'duplicate', 'criteria'):
            value = copy.deepcopy(FIXTURE)
            if change == 'cycle': value['tasks'][0]['dependency_ids'] = ['T1']
            if change == 'reference': value['tasks'][0]['requirement_ids'] = ['missing']
            if change == 'duplicate': value['tasks'].append(copy.deepcopy(value['tasks'][0]))
            if change == 'criteria': value['tasks'][0]['acceptance_criteria'] = []
            self.assert_code('invalid_input', plan, value)
        await self.generated()
        value = copy.deepcopy(FIXTURE)
        value['tasks'][0]['intent'] = 'Different meaning'
        self.assert_code('invalid_input', self.service.revise, self.request(plan=value))
        value['tasks'][0]['id'] = 'T2'
        self.service.revise(self.request(plan=value))
        self.assert_code('invalid_input', self.service.revise, self.request(plan=FIXTURE))

    async def test_changed_source_blocks_approval_and_fresh_generation_refreshes_context(self):
        await self.generated()
        (self.project / 'main.py').write_text("print('changed by user')\n", encoding='utf-8')
        self.assert_code('stale_context', self.approve)
        async def lead(request): return copy.deepcopy(FIXTURE)
        await self.service.generate(self.request(intent='Refresh changed context'), lead=lead)
        self.approve()
        self.assertIn('changed by user', (self.project / 'main.py').read_text())

    async def test_duplicate_generation_operation_uses_no_replacement_calls(self):
        self.confirm()
        request = self.request(intent='plan')
        calls = 0
        async def lead(request):
            nonlocal calls
            calls += 1
            return copy.deepcopy(FIXTURE)
        first = await self.service.generate(request, lead=lead)
        second = await PlanningService(self.service.store.root).generate(request, lead=lead)
        self.assertEqual(first, second)
        self.assertEqual(calls, 1)
        with self.assertRaises(PlanningError) as error:
            await self.service.generate({**request, 'intent': 'different'}, lead=lead)
        self.assertEqual(error.exception.code, 'operation_conflict')

    async def test_concurrent_generation_and_late_reply_never_overwrite_new_revision(self):
        self.confirm()
        entered, release = asyncio.Event(), asyncio.Event()
        async def lead(request):
            entered.set()
            await release.wait()
            return copy.deepcopy(FIXTURE)
        task = asyncio.create_task(self.service.generate(self.request(intent='plan'), lead=lead))
        await entered.wait()
        with self.assertRaises(PlanningError) as error:
            await self.service.generate(self.request(intent='another'), lead=lead)
        self.assertEqual(error.exception.code, 'planning_in_progress')
        manual = copy.deepcopy(FIXTURE)
        manual['tasks'][0]['title'] = 'Manual edit from another session'
        self.service.revise(self.request(plan=manual))
        release.set()
        result = await task
        self.assertFalse(result['result']['attached'])
        self.assertEqual(self.service.show()['result']['plan']['tasks'][0]['title'], manual['tasks'][0]['title'])
        self.assertEqual(self.service.show()['result']['usage']['codex']['reserved_calls'], 1)

    async def test_failed_and_interrupted_attempts_remain_counted(self):
        self.confirm()
        async def broken(request): return {'not': 'a plan'}
        with self.assertRaises(PlanningError):
            await self.service.generate(self.request(intent='invalid'), lead=broken)
        entered = asyncio.Event()
        async def slow(request):
            entered.set()
            await asyncio.Event().wait()
        task = asyncio.create_task(self.service.generate(self.request(intent='interrupt'), lead=slow))
        await entered.wait()
        task.cancel()
        with self.assertRaises(asyncio.CancelledError): await task
        state = PlanningService(self.service.store.root).show()
        self.assertEqual(state['result']['usage']['codex']['reserved_calls'], 2)
        self.assertEqual(state['status'], 'blocked')
        uncertain = next(key for key, attempt in state['result']['attempts'].items() if attempt['status'] == 'uncertain')
        with self.assertRaises(PlanningError) as error:
            await self.service.generate(self.request(intent='retry', retry_of=uncertain), lead=broken)
        self.assertEqual(error.exception.code, 'budget_exhausted')

    async def test_evidence_checkpoint_gap_reconciles_without_model_retry(self):
        self.confirm()
        async def lead(request): return copy.deepcopy(FIXTURE)
        original_finish = self.service._finish
        # Simulate an abrupt process loss after evidence, before attaching result.
        def crash(*args): raise SystemExit('simulated host loss')
        request = self.request(intent='plan')
        with patch.object(self.service, '_finish', side_effect=crash):
            with self.assertRaises(SystemExit):
                await self.service.generate(request, lead=lead)
        # Put the process-loss record back in its pre-finalization state.
        with self.service.store.transaction() as state:
            attempt = next(iter(state['attempts'].values()))
            attempt['status'] = 'running'
            state['operations'][request['operation_id']]['response'] = None
            self.service.store.save(state)
        restored = PlanningService(self.service.store.root).show()
        self.assertEqual(restored['status'], 'awaiting_approval')
        self.assertEqual(restored['result']['usage']['codex']['reserved_calls'], 1)

    async def test_owner_loss_without_evidence_is_uncertain_and_not_relaunched(self):
        self.confirm()
        with self.service.store.transaction() as state:
            state['usage']['codex'] = 1
            state['attempts']['attempt1'] = {'id': 'attempt1', 'operation_id': 'interrupted', 'request_digest': 'x',
                'input_digest': digest(content(state)), 'input_revision': 0, 'status': 'running', 'reservation': 1, 'created_at': 'test'}
            state['operations']['interrupted'] = {'request_digest': 'x', 'response': None}
            self.service.store.save(state)
        shown = self.service.show()
        self.assertEqual(shown['status'], 'blocked')
        self.assertEqual(shown['result']['attempts']['attempt1']['reason'], 'owner_lost')

    async def test_corrupt_snapshot_is_preserved_and_lock_contention_is_explicit(self):
        lock = FileLock(self.service.store.root / 'session.lock')
        try: self.assert_code('session_busy', self.service._current)
        finally: lock.close()
        path = self.service.store.path
        original = path.read_bytes()
        for bad in (b'{', b'{"schema_version": 42}', b'{"schema_version": 1}'):
            path.write_bytes(bad)
            with self.assertRaises(PlanningError): self.service.show()
            self.assertEqual(path.read_bytes(), bad)
        path.write_bytes(original)
        self.assertEqual(self.service.show()['status'], 'draft')

    async def test_atomic_write_failure_does_not_create_partial_revision(self):
        original = self.service.store.path.read_bytes()
        with patch('duet.planning.store.atomic_json', side_effect=OSError('simulated write failure')):
            with self.assertRaises(OSError):
                self.service.revise(self.request(plan=FIXTURE))
        self.assertEqual(self.service.store.path.read_bytes(), original)

    async def test_git_init_requires_exact_confirmation_and_has_no_other_effects(self):
        self.assert_code('git_init_confirmation_required', self.service.confirm_git_init,
                         self.request(confirmed_project_root='wrong'))
        self.assertFalse((self.project / '.git').exists())
        request = self.request(confirmed_project_root=str(self.project))
        # Resolve equivalent spellings, including Windows temporary 8.3 aliases.
        request['confirmed_project_root'] = str(self.project) + os.sep + '.'
        result = self.service.confirm_git_init(request)
        self.assertTrue(result['result']['git_initialized'])
        self.assertEqual(self.service.confirm_git_init(request), result)
        self.assertEqual(git(self.project, 'remote')[1], '')
        self.assertNotEqual(git(self.project, 'rev-parse', '--verify', 'HEAD')[0], 0)
        self.assertEqual(git(self.project, 'diff', '--cached', '--name-only')[1], '')
        nested = self.project / 'nested'
        nested.mkdir()
        service = PlanningService(self.root / 'nested-session')
        service.create({**self.create_request, 'project_root': str(nested), 'selected_files': []})
        self.assert_code('git_scope_conflict', service.confirm_git_init,
                         {'operation_id': 'init', 'expected_state_version': 0, 'confirmed_project_root': str(nested)})
        self.assertFalse((nested / '.git').exists())

    async def test_unsafe_scope_credentials_unknown_fields_and_export_overwrite_are_rejected(self):
        for files in (['../secret'], ['.env'], ['main.py', 'main.py']):
            service = PlanningService(self.root / 'other')
            self.assertRaises(PlanningError, service.create, {**self.create_request, 'selected_files': files})
        service = PlanningService(self.project / 'unsafe-session')
        self.assert_code('invalid_input', service.create, self.create_request)
        self.assert_code('invalid_input', self.service.create, {**self.create_request, 'command': 'untrusted'})
        self.assert_code('invalid_input', self.service.export, {'destination': str(self.project / 'output')})
        existing = self.root / 'existing-output'
        existing.mkdir()
        (existing / 'keep').write_text('keep')
        with self.assertRaises(FileExistsError): self.service.export({'destination': str(existing)})
        self.assertEqual((existing / 'keep').read_text(), 'keep')

    async def test_cli_create_show_revise_approve_and_errors_use_json(self):
        session = self.root / 'cli-session'
        def command(name, body=None):
            argv = [sys.executable, '-B', '-m', 'duet.planning', name, '--session', str(session)]
            if body is not None:
                path = self.root / 'request.json'
                atomic_json(path, body)
                argv += ['--input', str(path)]
            result = subprocess.run(argv, capture_output=True, text=True, timeout=10)
            self.assertEqual(result.stderr, '')
            return result.returncode, json.loads(result.stdout)
        self.assertEqual(command('create', self.create_request)[0], 0)
        shown = command('show')[1]
        request = {'operation_id': 'revise', 'expected_state_version': shown['state_version'], 'plan': FIXTURE}
        self.assertEqual(command('revise', request)[0], 0)
        shown = command('show')[1]
        code, body = command('approve', {'operation_id': 'approve', 'expected_state_version': shown['state_version'],
                                       'confirmed_digest': shown['result']['plan_digest']})
        self.assertEqual((code, body['status']), (0, 'approved'))
        code, body = command('configure', {'operation_id': 'bad', 'expected_state_version': True, 'settings': {}})
        self.assertEqual((code, body['error']['code']), (2, 'invalid_input'))

    async def test_small_web_and_new_project_acceptance_categories(self):
        project = self.root / 'web'
        project.mkdir()
        (project / 'index.html').write_text('<button>Hello</button>', encoding='utf-8')
        service = PlanningService(self.root / 'web-session')
        service.create({**self.create_request, 'project_root': str(project), 'project_kind': 'small-web', 'selected_files': ['index.html']})
        shown = service.show()
        service.confirm_planning({'operation_id': 'consent', 'expected_state_version': 0,
                                  'confirmed_digest': shown['result']['planning_digest']})
        async def lead(request):
            value = copy.deepcopy(FIXTURE)
            value['requirements'][0].update(intent='Button behavior', description='Button interaction is observable')
            value['observed_behavior'] = ['Supplied HTML has a button']
            return value
        await service.generate({'operation_id': 'generate', 'expected_state_version': 1, 'intent': 'Plan button behavior'}, lead=lead)
        self.assertEqual(service.show()['status'], 'awaiting_approval')
        (project / 'index.html').unlink()
        new = PlanningService(self.root / 'new-session')
        new.create({**self.create_request, 'project_root': str(project), 'selected_files': []})
        self.assertEqual(new.show()['status'], 'draft')

    async def test_manual_refresh_and_export_identify_source_staleness(self):
        await self.generated()
        self.approve()
        (self.project / 'main.py').write_text("print('user changes')\n", encoding='utf-8')
        result = self.service.export({'destination': str(self.root / 'stale-handoff')})
        self.assertFalse(result['result']['approved'])
        self.assertFalse(result['result']['context_current'])
        self.service.revise(self.request(plan=FIXTURE, refresh_context=True))
        self.approve()

    async def test_required_requirement_without_task_is_not_ready(self):
        value = copy.deepcopy(FIXTURE)
        value['requirements'].append({**value['requirements'][0], 'id': 'R2', 'intent': 'Another required result'})
        self.service.revise(self.request(plan=value))
        self.assert_code('readiness_blocked', self.approve)

    async def test_denied_reads_do_not_inspect_source_and_cannot_refresh(self):
        service = PlanningService(self.root / 'no-read')
        request = copy.deepcopy(self.create_request)
        request['settings']['permissions'] = {'read': 'deny'}
        with patch('duet.planning.service.inspect_source') as inspect:
            service.create(request)
            inspect.assert_not_called()
        self.assert_code('capability_unavailable', service.revise,
                         {'operation_id': 'refresh', 'expected_state_version': 0, 'plan': FIXTURE, 'refresh_context': True})

    async def test_git_init_interruption_does_not_repeat_side_effect(self):
        request = self.request(confirmed_project_root=str(self.project))
        original = git
        def unavailable(project, *args):
            if args[:1] == ('init',): raise OSError('simulated interruption')
            return original(project, *args)
        with patch('duet.planning.service.git', side_effect=unavailable):
            with self.assertRaises(OSError): self.service.confirm_git_init(request)
        self.assert_code('git_init_uncertain', self.service.confirm_git_init, request)

    async def test_failed_operation_replays_error_without_another_reservation(self):
        self.confirm()
        request = self.request(intent='invalid')
        calls = 0
        async def invalid(request):
            nonlocal calls
            calls += 1
            return {}
        for _ in range(2):
            with self.assertRaises(PlanningError) as error:
                await self.service.generate(request, lead=invalid)
            self.assertEqual(error.exception.code, 'invalid_agent_output')
        self.assertEqual(calls, 1)

    async def test_explicit_retry_can_resolve_uncertainty_without_refunding_old_call(self):
        self.confirm()
        with self.service.store.transaction() as state:
            state['usage']['codex'] = 1
            state['attempts']['attempt1'] = {'id': 'attempt1', 'operation_id': 'interrupted', 'request_digest': 'x',
                'input_digest': digest(content(state)), 'input_revision': 0, 'status': 'uncertain', 'reservation': 1, 'created_at': 'test'}
            state['operations']['interrupted'] = {'request_digest': 'x', 'response': None}
            self.service.store.save(state)
        async def lead(request): return copy.deepcopy(FIXTURE)
        await self.service.generate(self.request(intent='Retry explicitly', retry_of='attempt1'), lead=lead)
        self.assertEqual(self.service.show()['status'], 'awaiting_approval')
        self.assertEqual(self.service.show()['result']['usage']['codex']['reserved_calls'], 2)

    async def test_dirty_tracked_project_is_preserved_and_reported(self):
        git(self.project, 'init', '--quiet')
        git(self.project, 'add', 'main.py')
        code, _ = git(self.project, '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '-m', 'baseline')
        self.assertEqual(code, 0)
        path = self.project / 'main.py'
        path.write_text("print('uncommitted user work')\n", encoding='utf-8')
        before = path.read_bytes()
        service = PlanningService(self.root / 'dirty-session')
        service.create(self.create_request)
        shown = service.show()
        self.assertIn('main.py', shown['result']['source_context']['git']['dirty'])
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(git(self.project, 'diff', '--cached', '--name-only')[1], '')

    async def test_canonical_digest_and_invalid_confirmation_types(self):
        self.assertEqual(digest({'é': 1, 'a': 2}), digest({'a': 2, 'é': 1}))
        self.assertNotEqual(digest([1, 2]), digest([2, 1]))
        for invalid in (True, {}, 'wrong'):
            self.assert_code('invalid_input', self.service.confirm_planning, self.request(confirmed_digest=invalid))

    async def test_demo_is_explicitly_simulated_and_refuses_to_replace_existing_files(self):
        path = self.root / 'demo'
        argv = [sys.executable, '-B', '-m', 'duet.planning.demo', '--directory', str(path)]
        result = subprocess.run(argv, capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual((output['simulated_demo'], output['live_model_calls'], output['builder_calls']), (True, 0, 0))
        self.assertEqual((path / 'project/main.py').read_text(), "print('hello')\n")
        self.assertTrue((path / 'handoff/plan.json').exists())
        again = subprocess.run(argv, capture_output=True, text=True, timeout=15)
        self.assertNotEqual(again.returncode, 0)
        self.assertEqual((path / 'project/main.py').read_text(), "print('hello')\n")

    async def test_missing_git_preserves_draft_with_a_clear_blocker(self):
        service = PlanningService(self.root / 'missing-git')
        with patch('duet.planning.service.git', side_effect=PlanningError('tool_unavailable', 'missing')):
            service.create(self.create_request)
        shown = service.show()
        self.assertEqual(shown['status'], 'blocked')
        self.assertIn('git_tool_unavailable', shown['result']['blockers'])
        self.assertEqual(shown['result']['brief'], self.create_request['brief'])

    async def test_unrelated_parent_repository_edits_do_not_expand_planning_context(self):
        git(self.root, 'init', '--quiet')
        other = self.root / 'unrelated.txt'
        other.write_text('original', encoding='utf-8')
        git(self.root, 'add', 'project/main.py', 'unrelated.txt')
        code, _ = git(self.root, '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '-m', 'baseline')
        self.assertEqual(code, 0)
        scoped = PlanningService(self.root / 'scoped-session')
        scoped.create(self.create_request)
        other.write_text('changed outside selected project', encoding='utf-8')
        scoped.revise({'operation_id': 'plan', 'expected_state_version': 0, 'plan': FIXTURE})
        shown = scoped.show()
        result = scoped.approve({'operation_id': 'approve', 'expected_state_version': shown['state_version'],
                                 'confirmed_digest': shown['result']['plan_digest']})
        self.assertEqual(result['status'], 'approved')
        self.assertEqual(shown['result']['source_context']['git']['dirty'], '')

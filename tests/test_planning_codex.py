"""Offline tests for the planning-specific Codex adapter. Never runs the real CLI."""
import asyncio
import copy
import json
from pathlib import Path
import sys
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from duet.planning.codex import CodexLead, DISABLED_FEATURES, arguments, inspect_events, schema, verify_preflight_route
from duet.planning.lead import load_prompt
from duet.planning.models import PlanningError, settings
from duet.planning.service import PlanningService

FIXTURE = Path(__file__).parent / 'fixtures/planning/fake_codex.py'


class CodexPlanningTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.project = self.root / 'project'
        self.project.mkdir()
        (self.project / 'main.py').write_text("print('hello')\n", encoding='utf-8')
        self.selected = settings({'preset': 'basic-approvals', 'call_limits': {'codex': 2, 'agy': 0}})
        self.service = PlanningService(self.root / 'session')
        self.service.create({'operation_id': 'create', 'brief': 'Plan a bounded change', 'project_root': str(self.project),
                             'project_kind': 'python-cli', 'selected_files': ['main.py'], 'settings': self.selected})
        shown = self.service.show()
        self.service.confirm_planning({'operation_id': 'confirm', 'expected_state_version': 0,
                                       'confirmed_digest': shown['result']['planning_digest']})

    async def asyncTearDown(self):
        self.tmp.cleanup()

    async def adapter(self, mode='ok'):
        return await CodexLead.prepare(self.selected, self.root / ('evidence-' + mode), self.project,
                                       command=[sys.executable, str(FIXTURE), '--fixture-mode', mode])

    def generation(self, name='generate'):
        return {'operation_id': name, 'expected_state_version': self.service.show()['state_version'], 'intent': 'Make a plan'}

    async def test_zero_tools_preflight_and_adapter_plan_preserve_source_model_effort_usage(self):
        before = (self.project / 'main.py').read_bytes()
        adapter = await self.adapter()
        self.assertEqual(adapter.identity['probe_requests'], 1)
        self.assertEqual(adapter.identity['model'], self.selected['models']['codex'])
        self.assertEqual(adapter.identity['effort'], self.selected['efforts']['codex'])
        result = await self.service.generate(self.generation(), lead=adapter)
        self.assertTrue(result['result']['attached'])
        state = self.service._current()
        attempt = next(iter(state['attempts'].values()))
        self.assertEqual(attempt['usage']['input_tokens'], 7)
        self.assertEqual(attempt['usage']['output_tokens'], 11)
        self.assertGreaterEqual(attempt['usage']['elapsed_seconds'], 0)
        self.assertEqual(attempt['adapter_identity'], adapter.identity)
        self.assertEqual(state['usage'], {'codex': 1, 'agy': 0})
        self.assertEqual(self.service.show()['result']['usage']['codex']['tokens']['total_tokens'], 18)
        self.assertEqual((self.project / 'main.py').read_bytes(), before)
        self.assertFalse((self.project / '.git').exists())

    async def test_leaked_tools_fail_capability_check_before_reservation(self):
        with self.assertRaises(PlanningError) as error:
            await self.adapter('leaked-tool')
        self.assertEqual(error.exception.code, 'capability_unavailable')
        self.assertEqual(self.service._current()['usage']['codex'], 0)
        self.assertFalse(self.service._current()['attempts'])

    async def test_default_adapter_is_prepared_outside_state_lock_then_rechecked(self):
        real_prepare = CodexLead.prepare
        async def prepare(selected, root, project):
            # A separate transaction can proceed while preflight runs.
            request = {'operation_id': 'concurrent-change', 'expected_state_version': self.service.show()['state_version'],
                       'settings': {**self.selected, 'permissions': {**self.selected['permissions'], 'push': 'deny'}}}
            self.service.configure(request)
            return await real_prepare(selected, root, project, command=[sys.executable, str(FIXTURE)])
        with patch('duet.planning.codex.CodexLead.prepare', side_effect=prepare):
            with self.assertRaises(PlanningError) as error:
                await self.service.generate(self.generation())
        self.assertEqual(error.exception.code, 'stale_state')
        self.assertEqual(self.service._current()['usage']['codex'], 0)

    async def test_default_adapter_success_does_not_probe_or_call_again_on_replay(self):
        adapter = await self.adapter()
        request = self.generation()
        with patch('duet.planning.codex.CodexLead.prepare', return_value=adapter) as prepare:
            first = await self.service.generate(request)
            second = await self.service.generate(request)
        self.assertEqual(first, second)
        prepare.assert_awaited_once()
        self.assertEqual(self.service._current()['usage']['codex'], 1)

    async def test_invalid_plan_and_unexpected_tool_events_are_preserved_failures(self):
        for mode, expected in (('invalid', 'invalid_agent_output'), ('tool-activity', 'capability_unavailable')):
            adapter = await self.adapter(mode)
            with self.assertRaises(PlanningError) as error:
                await self.service.generate(self.generation(mode), lead=adapter)
            self.assertEqual(error.exception.code, expected)
        state = self.service._current()
        self.assertEqual(state['usage']['codex'], 2)
        self.assertTrue(all(a['status'] == 'failed' for a in state['attempts'].values()))
        self.assertIsNone(state['plan'])

    async def test_structured_account_failures_are_classified_without_guessing_from_text(self):
        for mode, expected in (('auth-error', 'authentication_required'), ('provider-limit', 'provider_limited')):
            adapter = await self.adapter(mode)
            with self.assertRaises(PlanningError) as error:
                await self.service.generate(self.generation(mode), lead=adapter)
            self.assertEqual(error.exception.code, expected)
        self.assertEqual(self.service.show()['status'], 'blocked')
        self.assertIn('provider_limited', self.service.show()['result']['blockers'])
        with self.assertRaises(PlanningError) as error:
            inspect_events(json.dumps({'type': 'turn.failed', 'error': {'message': 'ambiguous'}}))
        self.assertEqual(error.exception.code, 'unknown_agent_error')

    async def test_changed_command_file_is_rejected_without_launching_it(self):
        fixture = self.root / 'copy.py'
        fixture.write_bytes(FIXTURE.read_bytes())
        adapter = await CodexLead.prepare(self.selected, self.root / 'changed-evidence', self.project,
                                          command=[sys.executable, str(fixture)])
        fixture.write_text("raise RuntimeError('must not execute')\n", encoding='utf-8')
        with self.assertRaises(PlanningError) as error:
            await self.service.generate(self.generation(), lead=adapter)
        self.assertEqual(error.exception.code, 'capability_unavailable')
        self.assertEqual(self.service._current()['usage']['codex'], 1)

    async def test_cancellation_preserves_reservation_and_cleans_process(self):
        adapter = await self.adapter('slow')
        task = asyncio.create_task(self.service.generate(self.generation(), lead=adapter))
        await asyncio.sleep(0.2)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await asyncio.wait_for(task, 5)
        state = self.service._current()
        self.assertEqual(state['usage']['codex'], 1)
        self.assertEqual(next(iter(state['attempts'].values()))['status'], 'uncertain')
        self.assertEqual(self.service.show()['status'], 'blocked')

    def test_launch_policy_disables_tools_and_preserves_selected_model_and_effort(self):
        args = arguments(['codex'], self.selected, self.root)
        self.assertEqual(args[args.index('--model') + 1], self.selected['models']['codex'])
        self.assertIn('model_reasoning_effort="medium"', args)
        self.assertIn('model_provider="openai"', args)
        for feature in DISABLED_FEATURES:
            self.assertTrue(any(args[i:i + 2] == ['--disable', feature] for i in range(len(args) - 1)))
        self.assertNotIn('--ignore-rules', args)
        self.assertNotIn('--dangerously-bypass-approvals-and-sandbox', args)
        self.assertIn('additionalProperties', schema())
        with self.assertRaises(PlanningError):
            verify_preflight_route(args, 'http://127.0.0.1:1234/v1')
        with self.assertRaises(PlanningError):
            verify_preflight_route(args, 'https://api.openai.com/v1')

    def test_live_trial_refuses_to_run_without_explicit_authorization(self):
        destination = self.root / 'must-not-exist'
        script = Path(__file__).with_name('live_planning.py')
        result = subprocess.run([sys.executable, '-B', str(script), '--directory', str(destination)],
                                capture_output=True, text=True, timeout=10)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Explicit authorization is required', result.stderr)
        self.assertFalse(destination.exists())

    async def test_missing_cli_is_a_tool_blocker_without_reservation(self):
        with self.assertRaises(PlanningError) as error:
            await CodexLead.prepare(self.selected, self.root / 'missing-cli', self.project,
                                    command=['duet-nonexistent-codex-executable'])
        self.assertEqual(error.exception.code, 'tool_unavailable')
        self.assertEqual(self.service._current()['usage']['codex'], 0)

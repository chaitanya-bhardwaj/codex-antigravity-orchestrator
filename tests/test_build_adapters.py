"""Credential-free loopback capability tests. Never launch an account-backed CLI."""
import asyncio
import copy
from dataclasses import replace
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from duet.planning.models import PlanningError, settings


FIXTURE = Path(__file__).parent / 'fixtures/builds/fake_codex.py'


class BuildCapabilityTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from duet.builds.adapters import CapabilityRegistry
        self.registry = CapabilityRegistry()
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.project = self.root / 'source'
        self.project.mkdir()
        self.source = self.project / 'main.py'
        self.source.write_bytes(b"print('hello')\n")
        self.selected = settings({'preset': 'basic-approvals',
            'call_limits': {'codex': 0, 'agy': 0},
            'models': {'codex': 'selected-codex-model', 'agy': 'selected-builder-model'},
            'efforts': {'codex': 'low', 'agy': 'high'}})
        self.command_patch = patch('duet.builds.adapters.resolve_command',
            return_value=[sys.executable, str(FIXTURE), '--fixture-mode', 'ok'])
        self.resolve = self.command_patch.start()
        self.addCleanup(self.command_patch.stop)

    async def probe(self, mode='ok', purpose='review'):
        self.resolve.return_value = [sys.executable, str(FIXTURE), '--fixture-mode', mode]
        return await self.registry.probe('codex', purpose, self.selected,
            self.root / ('evidence-' + mode), self.project)

    async def code(self, expected, awaitable):
        with self.assertRaises(PlanningError) as caught:
            await awaitable
        self.assertEqual(caught.exception.code, expected)

    async def test_probe_binds_actual_request_and_preserves_source_settings_and_no_budget(self):
        before = copy.deepcopy(self.selected)
        proof = await self.probe()
        identity = await self.registry.revalidate(proof, 'codex', 'review', self.selected)
        self.assertEqual(identity['model'], 'selected-codex-model')
        self.assertEqual(identity['effort'], 'low')
        self.assertEqual(identity['offered_tools'], [])
        self.assertEqual(identity['probe_requests'], 1)
        self.assertTrue(identity['process_stopped'])
        self.assertFalse(identity['dispatch_available'])
        self.assertEqual(self.selected, before)
        self.assertEqual(self.source.read_bytes(), b"print('hello')\n")
        self.assertEqual(self.selected['call_limits'], {'codex': 0, 'agy': 0})
        # A displayed/saved description is not reusable authority.
        identity['model'] = 'forged'
        again = await self.registry.revalidate(proof, 'codex', 'review', self.selected)
        self.assertEqual(again['model'], 'selected-codex-model')

    async def test_tools_model_effort_schema_reply_and_multiple_requests_are_rejected(self):
        for mode in ('tools', 'model', 'effort', 'schema', 'non-strict', 'reply', 'repeat',
                     'tool-event', 'malformed-schema', 'malformed-request'):
            with self.subTest(mode=mode):
                await self.code('capability_unavailable', self.probe(mode))
        self.assertEqual(self.source.read_bytes(), b"print('hello')\n")

    async def test_unsupported_builder_never_resolves_executes_or_creates_artifacts(self):
        from duet.builds.adapters import capability_status
        before = copy.deepcopy(self.selected)
        with patch('duet.builds.adapters.run_process') as process:
            await self.code('capability_unavailable', self.registry.probe('agy', 'build',
                self.selected, self.root / 'builder-evidence', self.project))
            process.assert_not_called()
        self.resolve.assert_not_called()
        self.assertFalse((self.root / 'builder-evidence').exists())
        self.assertFalse(capability_status('agy', 'build')['probe_supported'])
        self.assertEqual(self.selected, before)

    async def test_unknown_roles_purposes_and_json_profiles_cannot_load_executors(self):
        for role, purpose in (('claude', 'review'), ('agy', 'review'), ('codex', 'build'),
                              ('codex', 'module:execute'), ({'available': True}, 'review')):
            with self.subTest(role=role, purpose=purpose):
                await self.code('invalid_input', self.registry.probe(role, purpose,
                    self.selected, self.root / 'invalid', self.project))
        self.resolve.assert_not_called()
        self.assertFalse((self.root / 'invalid').exists())

    async def test_foreign_serialized_copied_and_other_registry_proofs_are_rejected(self):
        from duet.builds.adapters import CapabilityRegistry
        proof = await self.probe()
        saved = json.loads((self.root / 'evidence-ok/capability.json').read_text())
        for forged in (saved, replace(proof), object()):
            await self.code('capability_unavailable', self.registry.revalidate(
                forged, 'codex', 'review', self.selected))
        await self.code('capability_unavailable', CapabilityRegistry().revalidate(
            proof, 'codex', 'review', self.selected))

    async def test_selection_schema_command_and_profile_changes_invalidate_proof(self):
        proof = await self.probe()
        for section, key, replacement in (('models', 'codex', 'different-model'),
                                            ('efforts', 'codex', 'high')):
            selected = copy.deepcopy(self.selected)
            selected[section][key] = replacement
            await self.code('capability_unavailable', self.registry.revalidate(
                proof, 'codex', 'review', selected))
        await self.code('capability_unavailable', self.registry.revalidate(
            proof, 'codex', 'escalate', self.selected))
        with patch('duet.builds.adapters.response_schema', return_value={'type': 'string'}):
            await self.code('capability_unavailable', self.registry.revalidate(
                proof, 'codex', 'review', self.selected))
        with patch('duet.builds.adapters.profile_digest', return_value='a' * 64):
            await self.code('capability_unavailable', self.registry.revalidate(
                proof, 'codex', 'review', self.selected))
        self.resolve.return_value = [sys.executable, str(FIXTURE), '--fixture-mode', 'model']
        await self.code('capability_unavailable', self.registry.revalidate(
            proof, 'codex', 'review', self.selected))

    async def test_command_file_change_after_probe_invalidates_proof(self):
        fixture = self.root / 'native_fixture.py'
        fixture.write_bytes(FIXTURE.read_bytes())
        self.resolve.return_value = [sys.executable, str(fixture), '--fixture-mode', 'ok']
        proof = await self.registry.probe('codex', 'review', self.selected,
            self.root / 'private-evidence', self.project)
        fixture.write_bytes(fixture.read_bytes() + b'\n# changed launch asset\n')
        await self.code('capability_unavailable', self.registry.revalidate(
            proof, 'codex', 'review', self.selected))

    async def test_evidence_overlap_and_existing_output_are_refused_before_processes(self):
        with patch('duet.builds.adapters.run_process') as process:
            await self.code('scope_unavailable', self.registry.probe('codex', 'review',
                self.selected, self.project / 'evidence', self.project))
            existing = self.root / 'existing'
            existing.mkdir()
            (existing / 'sentinel').write_bytes(b'keep')
            await self.code('operation_conflict', self.registry.probe('codex', 'review',
                self.selected, existing, self.project))
            process.assert_not_called()
        self.assertEqual((existing / 'sentinel').read_bytes(), b'keep')

    async def test_timeout_and_missing_cleanup_never_issue_proof(self):
        with patch('duet.builds.adapters.run_process', side_effect=TimeoutError):
            await self.code('capability_unavailable', self.probe())
        with patch('duet.builds.adapters.PROBE_TIMEOUT', 0.1):
            await self.code('capability_unavailable', self.probe('slow'))
        self.assertFalse((self.root / 'evidence-slow/capability.json').exists())

    async def test_missing_cleanup_proof_is_not_replaced_by_successful_reply(self):
        from duet.builds import adapters
        runner = adapters.run_process

        async def without_cleanup(*args, **kwargs):
            result = await runner(*args, **kwargs)
            if '--version' not in args[0]:
                result.pop('process_proof')
            return result

        with patch('duet.builds.adapters.run_process', side_effect=without_cleanup):
            await self.code('capability_unavailable', self.probe())
        self.assertFalse((self.root / 'evidence-ok/capability.json').exists())

    async def test_provider_credentials_proxies_and_agent_config_are_not_inherited(self):
        with patch.dict(os.environ, {'OPENAI_API_KEY': 'local-test-must-not-inherit',
            'GEMINI_API_KEY': 'local-test-must-not-inherit', 'HTTP_PROXY': 'http://invalid.invalid',
            'HTTPS_PROXY': 'http://invalid.invalid', 'CODEX_HOME': str(self.project)}):
            proof = await self.probe()
            self.assertTrue((await self.registry.revalidate(
                proof, 'codex', 'review', self.selected))['process_stopped'])

    async def test_cancelled_probe_never_mints_a_capability(self):
        entered = asyncio.Event()

        async def interrupted(*args, **kwargs):
            entered.set()
            await asyncio.Future()

        with patch('duet.builds.adapters.run_process', side_effect=interrupted):
            task = asyncio.create_task(self.probe())
            await entered.wait()
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
        self.assertFalse((self.root / 'evidence-ok/capability.json').exists())


class OfflineRouteTests(unittest.TestCase):
    def test_only_exact_numeric_loopback_route_is_allowed(self):
        from duet.builds.adapters import verify_probe_route
        for url in ('https://127.0.0.1:123/v1', 'http://localhost:123/v1',
                    'http://127.0.0.1.example:123/v1', 'http://127.0.0.1:123/v1?redirect=x',
                    'http://user@127.0.0.1:123/v1', 'http://127.0.0.1/v1',
                    'http://127.0.0.1:123/other', 'http://127.0.0.1:123/v1#fragment'):
            with self.subTest(url=url), self.assertRaises(PlanningError):
                verify_probe_route([], url)

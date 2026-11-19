"""Non-inference setup diagnostics: no installed account-backed CLI in tests."""
import asyncio
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from duet.builds import diagnostics
from duet.state import StopRun


HELP = '\n'.join('  ' + flag + '  supported option' for flag in diagnostics.REQUIRED_OPTIONS)


def result(stdout='', stderr='', **changes):
    return {'exit': 0, 'stdout': stdout, 'stderr': stderr,
            'process_proof': {'stopped': True,
                'mechanism': 'windows-job-empty' if os.name == 'nt' else 'posix-group-absent',
                'native_identity': 123, 'owner_nonce': '1'*32}, **changes}


class BuildDiagnosticTests(unittest.IsolatedAsyncioTestCase):
    async def inspect(self, replies=None):
        with patch.object(diagnostics, 'resolve_command', return_value=[sys.executable]), \
             patch.object(diagnostics, 'run_process', side_effect=replies or [result('1.5.9\n'), result(stderr=HELP)]):
            return await diagnostics.inspect_antigravity()

    async def test_present_options_do_not_enable_dispatch_or_verify_account(self):
        shown = await self.inspect()
        self.assertTrue(shown['cli_detected'])
        self.assertEqual(shown['version'], '1.5.9')
        self.assertEqual(shown['missing_options'], [])
        self.assertFalse(shown['dispatch_available'])
        self.assertFalse(shown['capability_verified'])
        self.assertFalse(shown['inference_requested'])
        self.assertFalse(shown['authentication_checked'])
        self.assertIn('effective_tool_restrictions_unverified', shown['blockers'])

    async def test_missing_cli_never_launches_and_redacts_error(self):
        with patch.object(diagnostics, 'resolve_command', side_effect=StopRun('secret/private/path')), \
             patch.object(diagnostics, 'run_process') as runner:
            shown = await diagnostics.inspect_antigravity()
        runner.assert_not_called()
        self.assertFalse(shown['cli_detected'])
        self.assertIn('cli_unavailable', shown['blockers'])
        self.assertNotIn('secret', json.dumps(shown))

    async def test_flag_names_in_prose_and_longer_names_do_not_count(self):
        help_text = HELP.replace('  --settings  supported option',
            'Documentation mentions --settings;\n  --settings-other  different flag')
        shown = await self.inspect([result('1.5.9'), result(help_text)])
        self.assertEqual(shown['missing_options'], ['--settings'])
        self.assertIn('required_options_missing', shown['blockers'])

    async def test_invalid_version_failed_help_and_missing_cleanup_refuse(self):
        for replies in ([result('1.5.9\nsecret')], [result('1.5.9'), result(HELP, exit=1)],
                        [result('1.5.9', process_proof={})]):
            with self.subTest(replies=replies):
                shown = await self.inspect(replies)
                self.assertIn('cli_inspection_failed', shown['blockers'])
                self.assertFalse(shown['capability_verified'])
                self.assertNotIn('secret', json.dumps(shown))

    async def test_changed_executable_and_deadline_never_become_capability(self):
        with patch.object(diagnostics, 'command_identity', side_effect=[{'exe':'a'}, {'exe':'b'}]):
            shown = await self.inspect()
        self.assertIn('cli_changed_during_inspection', shown['blockers'])
        shown = await self.inspect([TimeoutError('private timeout detail')])
        self.assertIn('cli_inspection_failed', shown['blockers'])

    async def test_cancellation_propagates(self):
        with self.assertRaises(asyncio.CancelledError):
            await self.inspect([asyncio.CancelledError()])

    async def test_only_version_help_use_private_cwd_and_environment(self):
        async def run(argv, cwd, log, timeout, **kwargs):
            self.assertIn(argv[-1], ('--version', '--help'))
            self.assertEqual(argv[:-1], [sys.executable])
            self.assertEqual(timeout, 10)
            self.assertTrue(kwargs['require_process_proof'])
            self.assertLessEqual(kwargs['output_limit'], 65536)
            self.assertNotIn('stdin', kwargs)
            env = kwargs['env']
            for key in ('OPENAI_API_KEY', 'GOOGLE_API_KEY', 'HTTPS_PROXY', 'CODEX_HOME', 'AGY_TOKEN'):
                self.assertNotIn(key, env)
            self.assertEqual(Path(env['HOME']), Path(cwd))
            self.assertEqual(Path(env['USERPROFILE']), Path(cwd))
            self.assertTrue(Path(env['APPDATA']).is_dir())
            self.assertEqual(Path(log).parent, Path(cwd))
            return result('1.5.9') if argv[-1] == '--version' else result(HELP)
        with patch.dict(os.environ, {'GOOGLE_API_KEY':'secret', 'AGY_TOKEN':'secret',
                                   'HTTPS_PROXY':'https://private.invalid'}), \
             patch.object(diagnostics, 'resolve_command', return_value=[sys.executable]), \
             patch.object(diagnostics, 'run_process', side_effect=run):
            shown = await diagnostics.inspect_antigravity()
        self.assertEqual(shown['missing_options'], [])

    async def test_native_fake_cli_rejects_any_non_inspection_argument(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Path(temporary) / 'fake_cli.py'
            fixture.write_text('import sys\n'
                'assert len(sys.argv)==2\n'
                'if sys.argv[1]=="--version": print("1.5.9")\n'
                'elif sys.argv[1]=="--help": print(' + repr(HELP) + ')\n'
                'else: raise SystemExit(99)\n', encoding='utf-8')
            with patch.object(diagnostics, 'resolve_command', return_value=[sys.executable, str(fixture)]):
                shown = await diagnostics.inspect_antigravity()
        self.assertEqual(shown['version'], '1.5.9')
        self.assertEqual(shown['missing_options'], [])
        self.assertFalse(shown['dispatch_available'])


class DiagnosticCliTests(unittest.TestCase):
    def test_cli_returns_structured_unavailable_without_private_error(self):
        output = io.StringIO()
        with patch.object(diagnostics, 'resolve_command', side_effect=StopRun('private')), \
             contextlib.redirect_stdout(output):
            self.assertEqual(diagnostics.main([]), 3)
        shown = json.loads(output.getvalue())
        self.assertEqual(shown['schema_version'], 1)
        self.assertFalse(shown['dispatch_available'])
        self.assertNotIn('private', output.getvalue())

    def test_cli_cannot_import_commands_or_supply_prompts(self):
        with contextlib.redirect_stderr(io.StringIO()), \
             patch.object(diagnostics, 'inspect_antigravity') as inspect:
            with self.assertRaises(SystemExit) as error:
                diagnostics.main(['--prompt', 'do work'])
        self.assertEqual(error.exception.code, 2)
        inspect.assert_not_called()

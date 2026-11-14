"""Native profile capabilities and unsupported states, never silently skipped."""
import os
from pathlib import Path
import sys
import subprocess
import asyncio
import copy
import unittest
from unittest.mock import patch

import test_workspace_capture as fixture
from duet.planning.models import PlanningError
from duet.workspaces.git import GitRepository, nul_records


class WorkspaceCapabilityTests(unittest.TestCase):
    setUp = fixture.WorkspaceCaptureTests.setUp
    fixture_git = fixture.WorkspaceCaptureTests.fixture_git
    request = fixture.WorkspaceCaptureTests.request
    prepare_run = fixture.WorkspaceCaptureTests.prepare_run
    create_input = fixture.WorkspaceCaptureTests.create_input
    code = fixture.WorkspaceCaptureTests.code
    workspace = fixture.WorkspaceCaptureTests.workspace
    capture_request = fixture.WorkspaceCaptureTests.capture_request

    def test_sha256_actual_candidate_and_retained_removal(self):
        original = self.fixture_git
        def sha256(*args):
            return original(*((*args, '--object-format=sha256') if args[0] == 'init' else args))
        self.fixture_git = sha256
        self.setUp()
        self.workspace(new_paths=['binary.dat'])
        raw = bytes(range(256))
        (self.work / 'binary.dat').write_bytes(raw)
        proposed, _ = self.capture_request()
        candidate = self.service.capture(proposed)['result']
        self.assertEqual(len(candidate['commit_id']), 64)
        self.assertEqual(len(candidate['parent_commit']), 64)
        self.assertEqual(self.fixture_git('show', candidate['commit_id'] + ':binary.dat'), raw)
        proposed = {'workspace_id': self.wid, 'expected_state_version': self.planning._current()['state_version']}
        preview = self.service.preview_remove(proposed)
        self.service.remove(self.request(workspace_id=self.wid, confirmed_digest=preview['result']['confirmation_digest']))
        self.assertFalse(self.work.exists())
        self.assertEqual((self.project / '.git/index').read_bytes(), self.original_index)

    def test_remaining_unsupported_configuration_operations_and_gitlinks(self):
        def inspect():
            with GitRepository(self.project):
                pass
        for key, value in (('core.worktree', str(self.project)), ('core.sparseCheckoutCone', 'true'),
                ('extensions.unknownDuet', 'true'), ('extensions.refStorage', 'reftable'),
                ('extensions.partialClone', 'origin'), ('submodule.fixture.url', 'https://invalid.invalid/')):
            with self.subTest(key=key):
                config = self.project / '.git/config'
                original_config = config.read_bytes()
                try:
                    self.fixture_git('config', key, value)
                    self.code('unsupported_repository', inspect)
                finally:
                    config.write_bytes(original_config)
        for relative, directory in (('refs/replace', True), ('rebase-merge', True),
                ('rebase-apply', True), ('sequencer', True), ('info/sparse-checkout', False),
                ('objects/info/http-alternates', False)):
            with self.subTest(marker=relative):
                path = self.project / '.git' / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                if directory:
                    path.mkdir()
                else:
                    path.write_bytes(b'')
                self.code('unsupported_repository', inspect)
                path.rmdir() if directory else path.unlink()
        shallow = self.project / '.git/shallow'
        shallow.write_bytes(self.original_head + b'\n')
        self.code('unsupported_repository', inspect)
        shallow.unlink()
        self.fixture_git('update-index', '--skip-worktree', 'main.py')
        self.code('unsupported_repository', inspect)
        self.fixture_git('update-index', '--no-skip-worktree', 'main.py')
        oid = self.fixture_git('rev-parse', 'HEAD:main.py').decode()
        with GitRepository(self.project) as git:
            entries = '0 ' + '0'*40 + '\tmain.py\0'
            entries += ''.join('100644 ' + oid + ' ' + str(stage) + '\tmain.py\0' for stage in (1, 2, 3))
            subprocess.run([*git.prefix, 'update-index', '-z', '--index-info'], cwd=self.project,
                env=git.env, input=entries.encode(), check=True, capture_output=True, timeout=30)
        conflict_index = (self.project / '.git/index').read_bytes()
        self.code('unsupported_repository', inspect)
        self.assertEqual((self.project / '.git/index').read_bytes(), conflict_index)
        self.fixture_git('read-tree', self.original_head.decode())
        bare = self.root / 'bare-source'
        bare.mkdir()
        self.fixture_git('-C', str(bare), 'init', '--bare', '--quiet')
        self.code('unsupported_repository', lambda: GitRepository(bare).__enter__())
        self.fixture_git('update-index', '--add', '--cacheinfo', '160000,' + self.original_head.decode() + ',dependency')
        self.fixture_git('commit', '--quiet', '-m', 'Unsupported gitlink fixture')
        head = self.fixture_git('rev-parse', 'HEAD')
        index = (self.project / '.git/index').read_bytes()
        self.code('unsupported_repository', inspect)
        self.assertEqual(self.fixture_git('rev-parse', 'HEAD'), head)
        self.assertEqual((self.project / '.git/index').read_bytes(), index)

    def test_native_attribute_controls_and_diff_helpers_are_suppressed(self):
        marker = self.root / 'must-not-run'
        trap = self.root / 'trap.py'
        trap.write_text('from pathlib import Path\nPath(' + repr(str(marker)) + ').write_text("unsafe helper ran")\n')
        self.fixture_git('config', 'diff.external', '"' + sys.executable + '" "' + str(trap) + '"')
        self.workspace()
        (self.work / 'main.py').write_bytes(b"print('capability change')\n")
        global_config = self.root / 'global-config'
        global_config.write_text('[filter "trap"]\n clean = must-not-run\n[core]\n attributesFile = wrong\n')
        record = self.planning._current()['workspace_state']['records'][self.wid]
        with patch.dict(os.environ, {'GIT_ATTR_NOSYSTEM': '0', 'GIT_CONFIG_GLOBAL': str(global_config),
                'GIT_CONFIG_SYSTEM': str(global_config)}), patch('duet.planning.service.git',
                side_effect=AssertionError('Workspace capability query used uncontrolled Git')):
            with GitRepository(self.project) as git:
                code, raw = git._read(('var', 'GIT_ATTR_SYSTEM'), allowed=(0, 1))
                self.assertEqual((code, raw), (1, b''))
                # Native counter-probe: the same Git exposes its system path when enabled.
                git.env['GIT_ATTR_NOSYSTEM'] = '0'
                self.assertTrue(git._text(('var', 'GIT_ATTR_SYSTEM')))
                git.env['GIT_ATTR_NOSYSTEM'] = '1'
                git._verify_attribute_profile()
                with patch.object(git, '_read', side_effect=PlanningError('unsupported_repository', 'fixture old Git')):
                    self.code('capability_unavailable', git._verify_attribute_profile)
                    self.code('capability_unavailable', git._capability_version)
                _, untracked = git._read(('ls-files', '--others', '--exclude-standard', '-z'), workspace=record)
                self.assertEqual(nul_records(untracked), [])
                _, cached = git._read(('diff-index', '--cached', '--raw', '-z', '--no-renames',
                    '--no-ext-diff', '--no-textconv', record['current_parent']), workspace=record)
                self.assertEqual(cached, b'')
                _, changed = git._read(('diff-files', '--raw', '-z', '--no-renames', '--no-ext-diff', '--no-textconv'),
                                       workspace=record)
                records = nul_records(changed)
                self.assertEqual(len(records) % 2, 0)
                self.assertIn(b'main.py', records[1::2])
                self.assertTrue(set(records[1::2]) <= {b'main.py', b'.gitignore'})
                # Git can report stat-only differences; the service hashes raw bytes.
                self.assertEqual(list(git.inspect_workspace(record)['changes']), ['main.py'])
        request, _ = self.capture_request()
        candidate = self.service.capture(request)['result']
        with GitRepository(self.project) as git:
            _, changed = git._read(('diff-tree', '--no-commit-id', '-r', '--raw', '-z', '--no-renames',
                '--no-ext-diff', '--no-textconv', candidate['parent_commit'], candidate['commit_id']))
            self.assertEqual(nul_records(changed)[1], b'main.py')
        self.assertFalse(marker.exists())
        self.assertEqual((self.project / '.git/index').read_bytes(), self.original_index)
        self.code('unsupported_repository', lambda: GitRepository(self.work).__enter__())

    def test_tracked_file_quota_refuses_complete_oversized_inventory(self):
        bulk = self.project / 'bulk'
        bulk.mkdir()
        for n in range(4999):
            (bulk / ('f%04d.txt' % n)).write_bytes(b'')
        self.fixture_git('add', '--', 'bulk')
        self.fixture_git('commit', '--quiet', '-m', 'Over-limit fixture inventory')
        head = self.fixture_git('rev-parse', 'HEAD')
        index = (self.project / '.git/index').read_bytes()
        def inspect():
            with GitRepository(self.project):
                pass
        self.code('quota_exceeded', inspect)
        self.assertEqual(self.fixture_git('rev-parse', 'HEAD'), head)
        self.assertEqual((self.project / '.git/index').read_bytes(), index)

    def test_fixture_planning_and_execution_use_only_the_injected_profile_inspector(self):
        from duet.planning.service import PlanningService
        from duet.execution.service import ExecutionService
        from duet.execution.fixtures import sample_plan
        from duet.workspaces.git import controlled_source
        calls = []
        def inspect(project, files):
            calls.append(tuple(files))
            return controlled_source(project, files)
        planning = PlanningService(self.root / 'profiled-session', source_inspector=inspect)
        counter = 0
        def req(**extra):
            nonlocal counter
            counter += 1
            return {'operation_id': 'profiled-' + str(counter),
                'expected_state_version': planning._current()['state_version'], **extra}
        with (patch('duet.planning.service.git', side_effect=AssertionError('uncontrolled Git')),
                patch('duet.planning.service.inspect_source', side_effect=AssertionError('old planning inspector')),
                patch('duet.execution.service.inspect_source', side_effect=AssertionError('old execution inspector'))):
            planning.create({'operation_id': 'profiled-create', 'brief': 'Owned offline profile fixture',
                'project_root': str(self.project), 'project_kind': 'python-cli', 'selected_files': ['main.py'],
                'settings': copy.deepcopy(self.planning._current()['settings'])})
            planning.confirm_planning(req(confirmed_digest=planning.show()['result']['planning_digest']))
            async def lead(_):
                return sample_plan()
            asyncio.run(planning.generate(req(intent='Fixed profile fixture'), lead=lead))
            planning.approve(req(confirmed_digest=planning.show()['result']['plan_digest']))
            execution = ExecutionService(planning.store.root, source_inspector=inspect)
            preview = execution.preview(req(manifest={}))
            execution.prepare(req(manifest={}, confirmed_digest=preview['result']['preparation_digest']))
        self.assertGreaterEqual(len(calls), 6)
        self.assertEqual((self.project / '.git/index').read_bytes(), self.original_index)

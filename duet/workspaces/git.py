"""Typed, bounded Git inspection with workspace-git-v1 from the first query.

The native Git toolchain and local OS user are trusted. This is not an OS sandbox.
No mutating Git form is exposed until the workspace journal can authorize it.
"""
import asyncio
import hashlib
import os
from pathlib import Path
import shutil
import tempfile
import time

from ..planning.models import PlanningError, digest, fail
from ..planning.service import read_selected_files
from ..process import run_process, ProcessFailure
from ..platform import validate_windows_command
from .models import object_id, portable_path
from .service import native_path

PROFILE = 'workspace-git-v1'
PREFIX = ('--no-pager', '--no-replace-objects', '--no-lazy-fetch',
          '--no-optional-locks', '--literal-pathspecs')
OVERRIDES = {'core.fsmonitor': 'false', 'core.autocrlf': 'false', 'core.ignoreStat': 'false',
    'core.eol': 'lf', 'i18n.commitEncoding': 'UTF-8', 'core.splitIndex': 'false',
    'core.untrackedCache': 'false', 'gc.auto': '0', 'maintenance.auto': 'false',
    'commit.gpgsign': 'false', 'tag.gpgSign': 'false', 'protocol.allow': 'never',
    'submodule.recurse': 'false'}


def nul_records(raw):
    if not raw:
        return []
    if not raw.endswith(b'\0'):
        fail('capability_unavailable', 'Git returned incomplete NUL records')
    return raw[:-1].split(b'\0')


class GitRepository:
    """Main-repository read handle; every operation has an exact internal argv form."""
    def __init__(self, project):
        self.project = Path(project)
        self.temporary = None

    def __enter__(self):
        native_path(self.project)
        self.common = self.project / '.git'
        if not self.common.is_dir():
            fail('unsupported_repository', 'Use the main repository top level with a normal .git directory')
        native_path(self.common)
        executable = shutil.which('git')
        if executable is None:
            fail('capability_unavailable', 'Native Git is unavailable')
        self.executable = str(Path(executable).resolve())
        validate_windows_command([self.executable])
        native_path(Path(self.executable), directory=False)
        self.executable_digest = hashlib.sha256(Path(self.executable).read_bytes()).hexdigest()
        self.temporary = tempfile.TemporaryDirectory(prefix='duet-git-profile-')
        self.private = Path(self.temporary.name)
        self.empty = self.private / 'empty'
        self.empty.write_bytes(b'')
        self.hooks = self.private / 'hooks'
        self.hooks.mkdir()
        self.env = {k: v for k, v in os.environ.items() if k in
            ('PATH', 'SYSTEMROOT', 'SystemRoot', 'WINDIR', 'COMSPEC', 'PATHEXT', 'TEMP', 'TMP')}
        self.env.update(LC_ALL='C', GIT_CONFIG_NOSYSTEM='1', GIT_ATTR_NOSYSTEM='1',
            GIT_CONFIG_GLOBAL=str(self.empty), GIT_CONFIG_SYSTEM=str(self.empty),
            GIT_TERMINAL_PROMPT='0', GIT_OPTIONAL_LOCKS='0', GIT_NO_LAZY_FETCH='1',
            GIT_NO_REPLACE_OBJECTS='1', GIT_LITERAL_PATHSPECS='1')
        overrides = dict(OVERRIDES, **{'core.hooksPath': str(self.hooks),
            'core.attributesFile': str(self.empty), 'core.excludesFile': str(self.empty)})
        self.prefix = [self.executable, *PREFIX]
        for key, value in overrides.items():
            self.prefix.extend(('-c', key + '=' + value))
        self.prefix.extend(('-C', str(self.project)))
        self.started = time.monotonic()
        self.sequence = 0
        try:
            self.version = self._text(('--version',))
            self._preflight()
            return self
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def __exit__(self, *args):
        if self.temporary:
            self.temporary.cleanup()
            self.temporary = None

    def _read(self, argv, *, limit=4 * 1024 * 1024, allowed=(0,)):
        """Private implementation detail, never a caller-controlled service interface."""
        remaining = 120 - (time.monotonic() - self.started)
        if remaining <= 0:
            fail('deadline_exceeded', 'Git inspection exceeded the total deadline')
        self.sequence += 1
        log = self.private / ('read-' + str(self.sequence))
        try:
            result = asyncio.run(run_process([*self.prefix, *argv], self.project, log,
                min(30, remaining), env=self.env, output_limit=limit + 65536))
            raw = log.with_suffix('.stdout').read_bytes()
            error_size = log.with_suffix('.stderr').stat().st_size
            if len(raw) > limit or error_size > 65536:
                fail('capability_unavailable', 'Git output exceeds its documented bound')
            if result['exit'] not in allowed:
                fail('unsupported_repository', 'Controlled Git query could not establish supported state')
            return result['exit'], raw
        except TimeoutError as exc:
            raise PlanningError('deadline_exceeded', 'Controlled Git query exceeded its deadline') from exc
        except (OSError, ProcessFailure) as exc:
            raise PlanningError('capability_unavailable', 'Controlled Git process unavailable or output incomplete') from exc

    def _text(self, argv, *, allowed=(0,)):
        code, raw = self._read(argv, allowed=allowed)
        try:
            text = raw.decode('utf-8').strip()
        except UnicodeError as exc:
            raise PlanningError('capability_unavailable', 'Git identity was not UTF-8') from exc
        if '\0' in text or '\n' in text or '\r' in text:
            fail('capability_unavailable', 'Malformed Git identity')
        return text

    def _preflight(self):
        # Identity/config/tree only until automation and special state are rejected.
        if Path(self._text(('rev-parse', '--show-toplevel'))).resolve() != self.project:
            fail('scope_unavailable', 'Project is not the main repository top level')
        for option in ('--absolute-git-dir', '--git-common-dir'):
            location = Path(self._text(('rev-parse', option)))
            location = location if location.is_absolute() else self.project / location
            if location.resolve() != self.common:
                fail('unsupported_repository', 'Custom Git directories are unsupported')
        if self._text(('rev-parse', '--is-bare-repository')) != 'false':
            fail('unsupported_repository', 'Bare repositories are unsupported')
        if self._text(('rev-parse', '--is-shallow-repository')) != 'false':
            fail('unsupported_repository', 'Shallow repositories are unsupported')
        self.object_format = self._text(('rev-parse', '--show-object-format'))
        if self.object_format not in ('sha1', 'sha256'):
            fail('unsupported_repository', 'Unsupported Git object format')
        self.base = object_id(self._text(('rev-parse', '--verify', 'HEAD^{commit}')), self.object_format)
        self.starting_ref = self._text(('symbolic-ref', '-q', 'HEAD'))
        if not self.starting_ref.startswith('refs/heads/'):
            fail('unsupported_repository', 'Use an attached local starting branch')
        _, config = self._read(('config', '--includes', '--null', '--list', '--show-origin'))
        entries = nul_records(config)
        if len(entries) % 2:
            fail('capability_unavailable', 'Incomplete Git configuration inventory')
        normalized = []
        for origin, entry in zip(entries[::2], entries[1::2]):
            if b'\n' not in entry:
                fail('capability_unavailable', 'Malformed Git configuration record')
            key, value = entry.split(b'\n', 1)
            key = key.decode('utf-8').lower()
            # Temporary profile paths vary per handle; their meaning is fixed.
            if origin == b'command line:' and key in ('core.hookspath', 'core.attributesfile', 'core.excludesfile'):
                value = b'<owned-empty-profile-resource>'
            normalized.append([origin.decode('utf-8'), key, value.decode('utf-8')])
            if (key.startswith('filter.') or (key.startswith('submodule.') and key != 'submodule.recurse')
                    or (key.startswith('remote.') and key.endswith('.promisor'))):
                fail('unsupported_repository', 'Filters, submodules or promisor settings are unsupported')
            if (key.startswith('extensions.') and not
                    (key == 'extensions.objectformat' and value == b'sha256' and self.object_format == 'sha256')):
                fail('unsupported_repository', 'Unsupported repository extension')
            if key in ('core.sparsecheckout', 'core.sparsecheckoutcone', 'core.worktree'):
                fail('unsupported_repository', 'Custom or sparse checkout configuration unsupported')
        self.configuration_digest = digest(normalized)
        for relative in ('objects/info/alternates', 'objects/info/http-alternates', 'info/grafts',
                         'MERGE_HEAD', 'CHERRY_PICK_HEAD', 'REVERT_HEAD', 'rebase-merge', 'rebase-apply',
                         'sequencer', 'shallow', 'info/sparse-checkout'):
            if (self.common / relative).exists():
                fail('unsupported_repository', 'Special repository state is unsupported')
        attributes = self.common / 'info/attributes'
        if attributes.exists():
            native_path(attributes, directory=False)
            if attributes.stat().st_size:
                fail('unsupported_repository', 'Repository attributes are unsupported')
        if (self.common / 'refs/replace').exists():
            fail('unsupported_repository', 'Replacement refs are unsupported')
        packed = self.common / 'packed-refs'
        if packed.exists():
            native_path(packed, directory=False)
            with packed.open('rb') as stream:
                raw = stream.read(4 * 1024 * 1024 + 1)
            if len(raw) > 4 * 1024 * 1024 or b' refs/replace/' in raw:
                fail('unsupported_repository', 'Unsupported or oversized ref inventory')
        self._reject_working_attributes()
        self.tree = self.read_tree(self.base)
        _, index = self._read(('ls-files', '-z', '--stage'))
        stage_entries = {}
        for entry in nul_records(index):
            try:
                metadata, name = entry.split(b'\t', 1)
                mode, oid, stage = metadata.decode('ascii').split(' ')
                name = name.decode('utf-8')
                portable_path(name, private=False)
                object_id(oid, self.object_format)
            except (ValueError, UnicodeError) as exc:
                raise PlanningError('capability_unavailable', 'Malformed Git index inventory') from exc
            if stage != '0' or name in stage_entries:
                fail('unsupported_repository', 'Conflicted index unsupported')
            stage_entries[name] = {'mode': mode, 'oid': oid}
        expected = {name: {k: value[k] for k in ('mode', 'oid')} for name, value in self.tree.items()}
        if stage_entries != expected:
            fail('workspace_dirty', 'Starting staged state differs from the committed base')
        _, flags = self._read(('ls-files', '-v', '-z'))
        if any(not entry.startswith(b'H ') for entry in nul_records(flags)):
            fail('unsupported_repository', 'Special index flags unsupported')
        total = 0
        for name, item in self.tree.items():
            path = self.project / name
            if not path.exists():
                fail('workspace_dirty', 'Starting tracked file is missing')
            native_path(path, directory=False)
            with path.open('rb') as stream:
                raw = stream.read(8 * 1024 * 1024 + 1)
            total += len(raw)
            if len(raw) > 8 * 1024 * 1024 or total > 128 * 1024 * 1024:
                fail('quota_exceeded', 'Starting source exceeds inventory bounds')
            blob_header = b'blob ' + str(len(raw)).encode() + b'\0'
            observed = hashlib.new(self.object_format, blob_header + raw).hexdigest()
            if observed != item['oid']:
                fail('workspace_dirty', 'Starting file bytes differ from the committed base')
            if os.name != 'nt' and bool(path.stat().st_mode & 0o111) != (item['mode'] == '100755'):
                fail('workspace_dirty', 'Starting executable mode differs from the committed base')

    def _reject_working_attributes(self):
        count = 0
        for directory, dirs, files in os.walk(self.project, followlinks=False):
            if Path(directory) == self.project:
                dirs[:] = [d for d in dirs if d != '.git']
            for name in (*dirs, *files):
                count += 1
                if count > 10000:
                    fail('quota_exceeded', 'Working path inventory exceeds its bound')
                path = Path(directory) / name
                if name == '.gitattributes':
                    fail('unsupported_repository', 'Repository attributes are unsupported')
                # Never descend a junction, symlink, device or ambiguous directory.
                if path.is_dir() or path.is_symlink():
                    native_path(path, directory=path.is_dir())

    def read_tree(self, commit):
        object_id(commit, self.object_format)
        if self._text(('cat-file', '-t', commit)) != 'commit':
            fail('unsupported_repository', 'Expected a commit object')
        _, raw = self._read(('ls-tree', '-r', '-z', '-l', '--full-tree', commit))
        result, total = {}, 0
        for entry in nul_records(raw):
            try:
                metadata, name = entry.split(b'\t', 1)
                mode, kind, oid, size = metadata.decode('ascii').split()
                name = name.decode('utf-8')
                portable_path(name, private=False)
                object_id(oid, self.object_format)
                size = int(size)
            except (ValueError, UnicodeError) as exc:
                raise PlanningError('unsupported_repository', 'Unsupported or malformed tree entry') from exc
            if (kind != 'blob' or mode not in ('100644', '100755') or size < 0
                    or size > 8 * 1024 * 1024 or name in result):
                fail('unsupported_repository', 'Tree has unsupported type, mode or size')
            if '.gitattributes' in name.split('/'):
                fail('unsupported_repository', 'Committed attributes unsupported')
            total += size
            result[name] = {'mode': mode, 'oid': oid, 'size': size}
            if len(result) > 5000 or total > 128 * 1024 * 1024:
                fail('quota_exceeded', 'Committed inventory exceeds its bound')
        if len({name.casefold() for name in result}) != len(result):
            fail('unsupported_repository', 'Case-colliding tree paths unsupported')
        return result

    def blob(self, oid):
        object_id(oid, self.object_format)
        if self._text(('cat-file', '-t', oid)) != 'blob':
            fail('unsupported_repository', 'Expected a blob object')
        _, raw = self._read(('cat-file', 'blob', oid), limit=8 * 1024 * 1024)
        return raw

    def source_context(self, selected_files):
        files = read_selected_files(str(self.project), selected_files)
        for name, value in files.items():
            if name not in self.tree or hashlib.sha256(self.blob(self.tree[name]['oid'])).hexdigest() != value['sha256']:
                fail('stale_context', 'Selected source is not reproducible from the committed base')
        return {'files': files, 'git': {'root': str(self.project), 'head': self.base, 'dirty': '',
            'available': True}, 'limitations': 'Selected files only; not a complete source audit'}

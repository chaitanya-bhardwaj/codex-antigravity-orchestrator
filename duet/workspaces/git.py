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
from concurrent.futures import ThreadPoolExecutor

from ..planning.models import PlanningError, digest, fail
from ..planning.service import read_selected_files
from ..process import run_process, ProcessFailure
from ..platform import validate_windows_command
from .models import object_id, portable_path, uuid_hex, root_header
from .service import native_path, bounded_json
from ..platform import FileLock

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


def controlled_source(project, selected_files):
    """Synchronous profile-backed inspector, including callers in an async loop."""
    def read():
        with GitRepository(Path(project)) as git:
            return git.source_context(selected_files)
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return read()
    with ThreadPoolExecutor(max_workers=1) as worker:
        return worker.submit(read).result()


class GitRepository:
    """Main-repository read handle; every operation has an exact internal argv form."""
    def __init__(self, project, *, require_clean=True):
        self.project = Path(project)
        self.require_clean = require_clean
        self.temporary = None

    def __enter__(self):
        self.project_directory_identity = native_path(self.project)
        self.common = self.project / '.git'
        if not self.common.is_dir():
            fail('unsupported_repository', 'Use the main repository top level with a normal .git directory')
        self.repository_directory_identity = native_path(self.common)
        self._open_profile()
        try:
            self.version = self._capability_version()
            self._preflight()
            self._verify_attribute_profile()
            return self
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def _open_profile(self):
        """Shared controlled toolchain setup, also used by the fresh demo bootstrap."""
        executable = shutil.which('git')
        if executable is None:
            fail('capability_unavailable', 'Native Git is unavailable')
        self.executable = str(Path(executable).resolve())
        validate_windows_command([self.executable])
        native_path(Path(self.executable), directory=False)
        self.executable_digest = hashlib.sha256(Path(self.executable).read_bytes()).hexdigest()
        self.temporary = tempfile.TemporaryDirectory(prefix='duet-git-profile-')
        self.private = Path(self.temporary.name).resolve()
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

    def __exit__(self, *args):
        if self.temporary:
            self.temporary.cleanup()
            self.temporary = None

    def _verify_attribute_profile(self):
        """Ask native Git whether system attributes are disabled and globals owned."""
        try:
            code, raw = self._read(('var', 'GIT_ATTR_SYSTEM'), allowed=(0, 1))
            if code != 1 or raw:
                fail('capability_unavailable', 'Git did not disable system attributes')
            path = self._text(('var', 'GIT_ATTR_GLOBAL'))
            if Path(path).resolve() != self.empty.resolve():
                fail('capability_unavailable', 'Git did not select the owned empty global attributes')
        except PlanningError as exc:
            if exc.code == 'unsupported_repository':
                raise PlanningError('capability_unavailable', 'Native Git cannot verify required attribute controls') from exc
            raise

    def _capability_version(self):
        try:
            return self._text(('--version',))
        except PlanningError as exc:
            if exc.code == 'unsupported_repository':
                raise PlanningError('capability_unavailable', 'Native Git cannot use the required fixed profile flags') from exc
            raise

    def _read(self, argv, *, limit=4 * 1024 * 1024, allowed=(0,), workspace=None, locked=True):
        """Private implementation detail, never a caller-controlled service interface."""
        remaining = 120 - (time.monotonic() - self.started)
        if remaining <= 0:
            fail('deadline_exceeded', 'Git inspection exceeded the total deadline')
        self.sequence += 1
        log = self.private / ('read-' + str(self.sequence))
        try:
            cwd = self.project if workspace is None else Path(workspace['path'])
            if workspace is not None:
                self.workspace_ownership(workspace, locked=locked)
            result = asyncio.run(run_process([*self.prefix[:-1], str(cwd), *argv], cwd, log,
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
        if (native_path(self.project) != self.project_directory_identity
                or native_path(self.common) != self.repository_directory_identity):
            fail('ownership_mismatch', 'Repository directory identity changed during the operation')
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
        if not self.require_clean:
            return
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
            raw = value['text'].encode('utf-8')
            oid = hashlib.new(self.object_format, b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
            if (name not in self.tree or oid != self.tree[name]['oid']
                    or hashlib.sha256(raw).hexdigest() != value['sha256']):
                fail('stale_context', 'Selected source is not reproducible from the committed base')
        return {'files': files, 'git': {'root': str(self.project), 'head': self.base, 'dirty': '',
            'available': True}, 'limitations': 'Selected files only; not a complete source audit'}

    def refs(self):
        _, raw = self._read(('for-each-ref', '--format=%(refname)%00%(objectname)%00', '--', 'refs/heads'))
        result = {}
        while raw:
            try:
                name, oid, raw = raw.split(b'\0', 2)
                if not raw.startswith(b'\n'):
                    raise ValueError('Missing LF separator')
                raw = raw[1:]
                name = name.decode('utf-8')
                oid = object_id(oid.decode('ascii'), self.object_format)
            except (ValueError, UnicodeError) as exc:
                raise PlanningError('capability_unavailable', 'Malformed ref inventory') from exc
            if name in result or not name.startswith('refs/heads/'):
                fail('capability_unavailable', 'Unexpected ref inventory')
            result[name] = oid
        return result

    def registrations(self):
        _, raw = self._read(('worktree', 'list', '--porcelain', '-z'))
        result, current = [], {}
        for entry in nul_records(raw):
            if not entry:
                if not current or 'worktree' not in current:
                    fail('capability_unavailable', 'Malformed worktree registration')
                result.append(current)
                current = {}
                continue
            try:
                key, _, value = entry.decode('utf-8').partition(' ')
            except UnicodeError as exc:
                raise PlanningError('capability_unavailable', 'Invalid worktree registration encoding') from exc
            if key not in ('worktree', 'HEAD', 'branch', 'locked', 'prunable', 'bare', 'detached') or key in current:
                fail('capability_unavailable', 'Unsupported worktree registration field')
            if key == 'HEAD':
                object_id(value, self.object_format)
            current[key] = value
        if current:
            fail('capability_unavailable', 'Unterminated worktree registration')
        return result


    def workspace_ownership(self, record, *, locked=True):
        path = Path(record['path'])
        ref = record['task_ref']
        reason = 'duet:' + record['session_id'] + ':' + record['id']
        native_path(path)
        pointer = path / '.git'
        native_path(pointer, directory=False)
        with pointer.open('rb') as stream:
            raw = stream.read(4097)
        if len(raw) > 4096 or not raw.startswith(b'gitdir: '):
            fail('ownership_mismatch', 'Worktree Git pointer is invalid')
        git_dir = Path(raw[8:].decode('utf-8').strip())
        git_dir = (path / git_dir).resolve() if not git_dir.is_absolute() else git_dir.resolve()
        native_path(git_dir)
        if git_dir.parent != self.common / 'worktrees':
            fail('ownership_mismatch', 'Worktree registration is outside its repository')
        common_pointer = git_dir / 'commondir'
        native_path(common_pointer, directory=False)
        with common_pointer.open('rb') as stream:
            common_raw = stream.read(4097)
        if len(common_raw) > 4096:
            fail('ownership_mismatch', 'Worktree common-directory pointer exceeds its bound')
        common = Path(common_raw.decode('utf-8').strip())
        common = (git_dir / common).resolve() if not common.is_absolute() else common.resolve()
        if common != self.common or (git_dir / 'config.worktree').exists():
            fail('ownership_mismatch', 'Worktree would load a different repository configuration')
        backlink = git_dir / 'gitdir'
        native_path(backlink, directory=False)
        with backlink.open('rb') as stream:
            back_raw = stream.read(4097)
        if len(back_raw) > 4096 or Path(back_raw.decode('utf-8').strip()).resolve() != pointer:
            fail('ownership_mismatch', 'Worktree registration does not point back to its owned path')
        matching = [r for r in self.registrations() if Path(r['worktree']).resolve() == path]
        if (len(matching) != 1 or matching[0].get('branch') != ref
                or locked and matching[0].get('locked') != reason
                or not locked and 'locked' in matching[0]):
            fail('ownership_mismatch', 'Worktree registration/ref/lock reason changed')
        if self.refs().get(ref) != matching[0]['HEAD']:
            fail('ownership_mismatch', 'Owned branch and worktree tip differ')
        code, _ = self._read(('symbolic-ref', '-q', ref), allowed=(0, 1))
        if code == 0:
            fail('ownership_mismatch', 'Owned task ref became symbolic')
        return {**matching[0], 'git_dir': str(git_dir)}

    def inspect_workspace(self, record, *, locked=True):
        """Read raw files and index; never refresh an index or run content filters."""
        proof = self.workspace_ownership(record, locked=locked)
        if (proof['git_dir'] != record['worktree_git_dir']
                or proof['HEAD'] != record['current_parent']):
            fail('ownership_mismatch', 'Task registration or tip differs from the saved candidate')
        git_dir = Path(proof['git_dir'])
        for name in ('MERGE_HEAD', 'CHERRY_PICK_HEAD', 'REVERT_HEAD', 'rebase-merge',
                     'rebase-apply', 'sequencer', 'info/sparse-checkout'):
            if (git_dir / name).exists():
                fail('unsupported_repository', 'Task has unsupported active Git state')
        parent = self.read_tree(record['current_parent'])
        index = self.index_bytes(git_dir)
        _, raw = self._read(('ls-files', '-z', '--stage'), workspace=record, locked=locked)
        actual = {}
        for entry in nul_records(raw):
            try:
                metadata, name = entry.split(b'\t', 1)
                mode, oid, stage = metadata.decode('ascii').split(' ')
                name = name.decode('utf-8')
                portable_path(name, private=False)
                object_id(oid, self.object_format)
            except (ValueError, UnicodeError) as exc:
                raise PlanningError('capability_unavailable', 'Malformed task index inventory') from exc
            if stage != '0' or name in actual:
                fail('workspace_staged', 'Task index contains conflicts or duplicate entries')
            actual[name] = {'mode': mode, 'oid': oid}
        if actual != {name: {key: item[key] for key in ('mode', 'oid')} for name, item in parent.items()}:
            fail('workspace_staged', 'Task index differs from its recorded parent')
        _, flags = self._read(('ls-files', '-v', '-z'), workspace=record, locked=locked)
        if any(not entry.startswith(b'H ') for entry in nul_records(flags)):
            fail('unsupported_repository', 'Task has unsupported index flags')
        _, ignored_raw = self._read(('ls-files', '--others', '--ignored', '--exclude-standard', '-z'),
                                   workspace=record, locked=locked)
        try:
            ignored = [name.decode('utf-8') for name in nul_records(ignored_raw)]
        except UnicodeError as exc:
            raise PlanningError('path_unsupported', 'Ignored path is not UTF-8') from exc
        files, total, count = {}, 0, 0
        root = Path(record['path'])
        for directory, dirs, names in os.walk(root, followlinks=False):
            for name in (*dirs, *names):
                if Path(directory) == root and name == '.git':
                    continue
                count += 1
                if count > 10000:
                    fail('quota_exceeded', 'Task inventory exceeds its path bound')
                path = Path(directory) / name
                relative = path.relative_to(root).as_posix()
                portable_path(relative, private=False)
                identity = native_path(path, directory=path.is_dir())
                if name.casefold() == '.gitattributes':
                    fail('unsupported_repository', 'Task attributes are unsupported')
                if path.is_dir():
                    continue
                before = path.stat()
                with path.open('rb') as stream:
                    content = stream.read(8 * 1024 * 1024 + 1)
                after = path.stat()
                if ((before.st_size, before.st_mtime_ns, before.st_ino) !=
                        (after.st_size, after.st_mtime_ns, after.st_ino)):
                    fail('stale_context', 'Task changed during inspection')
                total += len(content)
                if len(content) > 8 * 1024 * 1024 or total > 128 * 1024 * 1024 or len(files) >= 5000:
                    fail('quota_exceeded', 'Task content exceeds inventory bounds')
                mode = parent.get(relative, {}).get('mode', '100644')
                if os.name != 'nt' and bool(after.st_mode & 0o111) != (mode == '100755'):
                    fail('path_unsupported', 'Executable mode edits are unsupported')
                oid = hashlib.new(self.object_format, b'blob ' + str(len(content)).encode() + b'\0' + content).hexdigest()
                try:
                    content.decode('utf-8')
                    binary = b'\0' in content
                except UnicodeError:
                    binary = True
                files[relative] = {'mode': mode, 'oid': oid, 'size': len(content),
                    'sha256': hashlib.sha256(content).hexdigest(), 'binary': binary,
                    'file_identity': identity, 'mtime_ns': after.st_mtime_ns}
            if Path(directory) == root:
                dirs[:] = [name for name in dirs if name != '.git']
        if len({name.casefold() for name in files}) != len(files):
            fail('path_unsupported', 'Task contains case-colliding paths')
        def changes(tree):
            result = {}
            for name in sorted(set(tree) | set(files)):
                item, old = files.get(name), tree.get(name)
                if item is None:
                    result[name] = {'kind': 'delete', 'mode': old['mode'], 'oid': None,
                                    'size': 0, 'sha256': None, 'binary': False}
                elif old is None or item['oid'] != old['oid'] or item['mode'] != old['mode']:
                    result[name] = {'kind': 'add' if old is None else 'edit', **item}
            return result
        if self.index_bytes(git_dir) != index or self.workspace_ownership(record, locked=locked) != proof:
            fail('stale_context', 'Task index or tip changed during inspection')
        return {'registration': proof, 'index_digest': hashlib.sha256(index).hexdigest(),
            'changes': changes(parent), 'changes_from_base': changes(self.read_tree(record['base_commit'])),
            'ignored_paths': sorted(ignored), 'inventory_digest': digest(files)}

    @staticmethod
    def index_bytes(git_dir):
        path = Path(git_dir) / 'index'
        native_path(path, directory=False)
        with path.open('rb') as stream:
            raw = stream.read(4 * 1024 * 1024 + 1)
        if len(raw) > 4 * 1024 * 1024:
            fail('quota_exceeded', 'Task index exceeds its byte bound')
        if (Path(git_dir) / 'index.lock').exists():
            fail('workspace_busy', 'Task index has another writer')
        return raw


class GitWorkspaceWriter:
    """Internal typed writes under repository/root/workspace owners and a durable journal.

    No arbitrary command/ref/index/extra configuration API is provided. The service
    still owns permission checks, exact confirmations and candidate path selection.
    """
    def __init__(self, git, journal, work_root, session_id, workspace_id, *, owners=None):
        uuid_hex(workspace_id)
        self.git, self.journal = git, journal
        self.root = Path(work_root)
        self.session_id, self.workspace_id = session_id, workspace_id
        self.path = self.root / ('w-' + workspace_id)
        self.ref = 'refs/heads/duet/' + session_id + '/' + workspace_id
        self.reason = 'duet:' + session_id + ':' + workspace_id
        self.root_lock = self.workspace_lock = None
        self.owners = owners
        self.base, self.configuration_digest = git.base, git.configuration_digest

    def __enter__(self):
        receipt = self.journal.repository.receipt(self.journal.token)
        native_path(self.root)
        if not self.journal.repository.lock or receipt['session_id'] != self.session_id or receipt['workspace_id'] != self.workspace_id:
            fail('ownership_mismatch', 'Git writer differs from its held repository/session intent')
        if receipt['process_state'] not in ('not_started', 'stopped'):
            fail('workspace_uncertain', 'Prior process outcome is unresolved')
        for other in (self.git.project, self.journal.store.root):
            if self.root.is_relative_to(other) or other.is_relative_to(self.root):
                fail('scope_unavailable', 'Work root overlaps project or session')
        self.header = root_header(bounded_json(self.root / '.duet-root.json', 4096))
        with self.journal.store.transaction() as state:
            mutation, _ = self.journal._matching(state)
            if mutation['root_id'] != self.header['root_id']:
                fail('ownership_mismatch', 'Root differs from journal identity')
            self.kind = mutation['kind']
        if self.header['creation_token'] == self.journal.token:
            if receipt['expected_resources'].get('root_header') != self.header:
                fail('ownership_mismatch', 'New root has no matching creator receipt')
        else:
            from .service import RootOwnership
            if RootOwnership(self.root).preview()['header'] != self.header:
                fail('ownership_mismatch', 'Reused root creator proof changed')
        if (self.header['canonical_root'] != str(self.root)
                or self.header['directory_identity'] != native_path(self.root)):
            fail('ownership_mismatch', 'Root directory identity changed')
        try:
            if self.owners is not None:
                from .service import WorkspaceOwners
                if (type(self.owners) is not WorkspaceOwners or self.owners.repository is not self.journal.repository
                        or self.owners.root != self.root or self.owners.workspace_id != self.workspace_id
                        or self.owners.root_lock is None or self.owners.workspace_lock is None):
                    fail('ownership_mismatch', 'Preheld mutation owners do not match this workspace')
                self.root_lock, self.workspace_lock = self.owners.root_lock, self.owners.workspace_lock
                if bounded_json(self.root / '.duet-root.json', 4096) != self.header:
                    fail('ownership_mismatch', 'Root identity changed while acquiring ownership')
                return self
            root_lock_path = self.root / '.duet-root.lock'
            if root_lock_path.exists():
                native_path(root_lock_path, directory=False)
            self.root_lock = FileLock(root_lock_path)
            owner_path = self.git.common / ('duet-workspace-' + self.workspace_id + '.lock')
            if owner_path.exists():
                native_path(owner_path, directory=False)
            self.workspace_lock = FileLock(owner_path)
            if bounded_json(self.root / '.duet-root.json', 4096) != self.header:
                fail('ownership_mismatch', 'Root identity changed while acquiring ownership')
            return self
        except OSError as exc:
            self.__exit__(None, None, None)
            raise PlanningError('workspace_busy', 'Workspace or work root has another owner') from exc
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def __exit__(self, *args):
        if self.owners is not None:
            self.root_lock = self.workspace_lock = None
            return
        for key in ('workspace_lock', 'root_lock'):
            lock = getattr(self, key)
            if lock is not None:
                lock.close()
                setattr(self, key, None)

    def _effect(self, phase, argv, *, cwd=None, data=None, index=None, attribution=None):
        if not self.workspace_lock or not self.root_lock or not self.journal.repository.lock:
            fail('ownership_mismatch', 'All mutation owners must be held')
        self.git._preflight()
        if self.git.base != self.base or self.git.configuration_digest != self.configuration_digest:
            fail('stale_context', 'Starting repository identity or checkout settings changed')
        from .service import WorkspaceService
        with self.journal.store.transaction() as state:
            mutation, _ = self.journal._matching(state)
        service = WorkspaceService(self.journal.store.root)
        if self.kind == 'remove':
            record = state['workspace_state']['records'][self.workspace_id]
            service._removal_authorized(state, record, owning_operation=self.journal.operation_id)
            observed = self.git.inspect_workspace(record, locked=phase != 'remove-worktree')
            if observed['changes'] or observed['ignored_paths']:
                fail('workspace_dirty', 'Task content changed before clean removal')
        else:
            service.authorized(state, mutation['run_id'], mutation['task_id'],
                self.git, owning_operation=self.journal.operation_id)
        if (native_path(self.root) != self.header['directory_identity']
                or bounded_json(self.root / '.duet-root.json', 4096) != self.header):
            fail('ownership_mismatch', 'Root directory changed')
        if hashlib.sha256(Path(self.git.executable).read_bytes()).hexdigest() != self.git.executable_digest:
            fail('capability_unavailable', 'Git executable changed')
        if list(self.git.hooks.iterdir()) or self.git.empty.read_bytes():
            fail('capability_unavailable', 'Controlled profile resources changed')
        remaining = 120 - (time.monotonic() - self.git.started)
        if remaining <= 0:
            fail('deadline_exceeded', 'Workspace mutation exceeded its deadline')
        cwd = self.git.project if cwd is None else Path(cwd)
        if cwd not in (self.git.project, self.path):
            fail('scope_unavailable', 'Git mutation location is not its owned workspace')
        env = dict(self.git.env)
        if index is not None:
            index = Path(index)
            if index != self.journal.artifacts / 'index':
                fail('scope_unavailable', 'Private index must belong to this operation')
            native_path(index.parent)
            if index.exists():
                native_path(index, directory=False)
            env['GIT_INDEX_FILE'] = str(index)
        if attribution is not None:
            env.update(attribution)
        command_digest = digest({'phase': phase, 'argv': argv, 'cwd': str(cwd),
            'input_digest': hashlib.sha256(data).hexdigest() if data is not None else None,
            'index': str(index) if index else None, 'attribution': attribution})
        self.journal.before(phase, command_digest, self.git.executable_digest)
        # Acquiring this short transaction here is also a guard against invoking
        # a Git process from inside a session transaction accidentally.
        with self.journal.store.transaction():
            pass
        remaining = 120 - (time.monotonic() - self.git.started)
        if remaining <= 0:
            fail('deadline_exceeded', 'Workspace deadline expired before Git launch')
        self.git.sequence += 1
        log = self.journal.artifacts / ('git-' + str(self.git.sequence))
        try:
            result = asyncio.run(run_process([*self.git.prefix[:-1], str(cwd), *argv], cwd, log,
                min(30, remaining), stdin=data, env=env, output_limit=131072, require_process_proof=True))
        except (OSError, TimeoutError, ProcessFailure) as exc:
            raise PlanningError('workspace_uncertain', 'Git did not provide conclusive process cleanup evidence') from exc
        self.journal.after(result)
        if result['exit'] != 0:
            fail('workspace_uncertain', 'Git stopped with unverified partial resource effects')
        raw = log.with_suffix('.stdout').read_bytes()
        if len(raw) > 65536 or log.with_suffix('.stderr').stat().st_size > 65536:
            fail('workspace_uncertain', 'Git diagnostics exceed their bound')
        return raw

    def ownership(self):
        return self.git.workspace_ownership({'path': str(self.path), 'task_ref': self.ref,
            'session_id': self.session_id, 'id': self.workspace_id})

    def create(self):
        if self.kind != 'create':
            fail('permission_denied', 'This intent cannot create a workspace')
        if self.path.exists() or self.path.is_symlink() or self.ref in self.git.refs():
            fail('resource_conflict', 'Task location or ref already exists')
        self._effect('register', ('worktree', 'add', '--no-checkout', '--lock', '--reason', self.reason,
            '-b', self.ref.removeprefix('refs/heads/'), str(self.path), self.git.base))
        if self.ownership()['HEAD'] != self.git.base:
            fail('ownership_mismatch', 'New workspace did not start at the approved base')

    def materialize(self):
        proof = self.ownership()
        if self.kind != 'create' or proof['HEAD'] != self.git.base:
            fail('permission_denied', 'Only a new exact-base workspace can be materialized')
        if set(p.name for p in self.path.iterdir()) != {'.git'}:
            fail('resource_conflict', 'New workspace already contains files')
        if (Path(proof['git_dir']) / 'index').exists():
            fail('workspace_uncertain', 'A new workspace index appeared before controlled materialization')
        self._effect('seed-worktree-index', ('read-tree', self.git.base), cwd=self.path)
        self._effect('materialize', ('checkout-index', '--all'), cwd=self.path)
        for name, item in self.git.tree.items():
            path = self.path / name
            native_path(path, directory=False)
            with path.open('rb') as stream:
                raw = stream.read(8 * 1024 * 1024 + 1)
            oid = hashlib.new(self.git.object_format, b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
            if len(raw) > 8 * 1024 * 1024 or oid != item['oid']:
                fail('workspace_uncertain', 'Materialized source does not match the approved base')

    def candidate(self, record, captured, manifest, attribution, message):
        if self.kind != 'capture' or self.ownership()['HEAD'] != record['current_parent']:
            fail('ownership_mismatch', 'Candidate intent does not own the recorded parent')
        index = self.journal.artifacts / 'index'
        if index.exists():
            fail('resource_conflict', 'Candidate private index already exists')
        self._effect('seed-candidate-index', ('read-tree', record['current_parent']), index=index)
        entries = []
        for name, item in captured['changes'].items():
            portable_path(name)
            if item['kind'] == 'delete':
                mode, oid = '0', '0' * len(record['current_parent'])
            else:
                path = self.journal.artifacts / manifest[name]
                native_path(path, directory=False)
                with path.open('rb') as stream:
                    raw = stream.read(8 * 1024 * 1024 + 1)
                if len(raw) != item['size'] or hashlib.sha256(raw).hexdigest() != item['sha256']:
                    fail('evidence_conflict', 'Private captured bytes changed')
                oid = object_id(self._effect('write-blob', ('hash-object', '-w', '--no-filters', '--stdin'),
                    data=raw).decode('ascii').strip(), self.git.object_format)
                if oid != item['oid']:
                    fail('evidence_conflict', 'Written blob differs from the captured identity')
                mode = item['mode']
            entries.append((mode + ' ' + oid + '\t' + name + '\0').encode('utf-8'))
        self._effect('populate-candidate-index', ('update-index', '-z', '--index-info'),
                     index=index, data=b''.join(entries))
        tree = object_id(self._effect('write-tree', ('write-tree',), index=index).decode('ascii').strip(),
                         self.git.object_format)
        seconds = attribution['GIT_AUTHOR_DATE']
        body = ('tree ' + tree + '\nparent ' + record['current_parent']
            + '\nauthor Duet <checkpoint@duet.invalid> ' + seconds
            + '\ncommitter Duet <checkpoint@duet.invalid> ' + seconds + '\n\n' + message).encode('utf-8')
        commit = hashlib.new(self.git.object_format,
            b'commit ' + str(len(body)).encode() + b'\0' + body).hexdigest()
        # The exact commit is durable before commit-tree, including lost stdout cases.
        self.journal.checkpoint('expected-candidate', expected_tree=tree, expected_commit=commit)
        actual = self._effect('write-commit', ('commit-tree', tree, '-p', record['current_parent']),
            data=message.encode('utf-8'), attribution=attribution).decode('ascii').strip()
        if actual != commit:
            fail('evidence_conflict', 'Git candidate identity differs from the saved intent')
        expected_tree = self.git.read_tree(record['current_parent'])
        for name, item in captured['changes'].items():
            if item['kind'] == 'delete':
                expected_tree.pop(name, None)
            else:
                expected_tree[name] = {k: item[k] for k in ('mode', 'oid', 'size')}
        if self.git.read_tree(commit) != expected_tree:
            fail('evidence_conflict', 'Candidate tree differs from captured paths')
        return tree, commit

    def publish(self, record, commit):
        if self.kind != 'capture' or self.ownership()['HEAD'] != record['current_parent']:
            fail('ownership_mismatch', 'Owned task ref changed before publication')
        self._effect('publish-candidate', ('update-ref', '--no-deref', self.ref, commit, record['current_parent']))
        if self.ownership()['HEAD'] != commit:
            fail('workspace_uncertain', 'Candidate publication could not be verified')

    def sync_index(self, record, expected_digest):
        """Replace only the owned index under Git's exclusive index.lock protocol."""
        from .service import WorkspaceService
        self.git._preflight()
        with self.journal.store.transaction() as state:
            mutation, _ = self.journal._matching(state)
        WorkspaceService(self.journal.store.root).authorized(state, record['run_id'], record['task_id'],
            self.git, owning_operation=self.journal.operation_id)
        proof = self.ownership()
        if proof['HEAD'] != mutation.get('expected_commit'):
            fail('ownership_mismatch', 'Task tip changed before index synchronization')
        index = Path(proof['git_dir']) / 'index'
        prepared = self.git.index_bytes(self.journal.artifacts)
        new_digest = hashlib.sha256(prepared).hexdigest()
        self.journal.checkpoint('sync-index', index_digest=new_digest, index_synced=False)
        lock_path = index.with_name('index.lock')
        try:
            stream = lock_path.open('xb')
        except FileExistsError as exc:
            raise PlanningError('workspace_busy', 'Task index has another writer') from exc
        try:
            with stream:
                native_path(index, directory=False)
                with index.open('rb') as source:
                    existing = source.read(4 * 1024 * 1024 + 1)
                if hashlib.sha256(existing).hexdigest() != expected_digest:
                    fail('workspace_staged', 'Task index changed; external staging is retained')
                stream.write(prepared)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(lock_path, index)
        finally:
            if lock_path.exists():
                lock_path.unlink()
        if hashlib.sha256(self.git.index_bytes(Path(proof['git_dir']))).hexdigest() != new_digest:
            fail('workspace_uncertain', 'Task index changed after synchronization')
        self.journal.checkpoint('index-synced', index_digest=new_digest, index_synced=True)
        return new_digest

    def remove(self, record):
        if self.kind != 'remove':
            fail('permission_denied', 'Only a removal intent can remove its working copy')
        proof = self.ownership()
        if proof['HEAD'] != record['current_parent']:
            fail('ownership_mismatch', 'Task tip changed before removal')
        self._effect('unlock-worktree', ('worktree', 'unlock', str(self.path)))
        self.git.workspace_ownership(record, locked=False)
        self._effect('remove-worktree', ('worktree', 'remove', str(self.path)))
        if (self.path.exists() or self.path.is_symlink() or Path(proof['git_dir']).exists()
                or any(Path(r['worktree']).resolve() == self.path for r in self.git.registrations())
                or self.git.refs().get(self.ref) != record['current_parent']):
            fail('workspace_uncertain', 'Removed worktree absence and retained ref could not be verified')

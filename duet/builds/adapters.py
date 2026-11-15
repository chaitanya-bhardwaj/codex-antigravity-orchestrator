"""Closed, credential-free capability probes. This module cannot dispatch work."""
import asyncio
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import tempfile
from types import MappingProxyType
from urllib.parse import urlsplit
from weakref import WeakKeyDictionary

from .. import platform as platform_module, process as process_module, profiles as profiles_module
from ..planning import codex as planning_codex
from ..planning.models import PlanningError, digest, fail, settings
from ..planning.store import read_json
from ..platform import minimal_env, validate_windows_command
from ..process import run_process
from ..profiles import resolve_command
from ..state import StopRun, atomic_json
from .protocol import response_schema, probe_reply


PROBE_TIMEOUT = 40
MAX_OUTPUT = 2 * 1024 * 1024
_ROLES = MappingProxyType({'codex': ('review', 'escalate'), 'agy': ('build',)})


def _role(role, purpose):
    if (not isinstance(role, str) or not isinstance(purpose, str)
            or role not in _ROLES or purpose not in _ROLES[role]):
        fail('invalid_input', 'Unsupported build agent role/purpose')


def capability_status(role, purpose):
    _role(role, purpose)
    return {'role': role, 'purpose': purpose, 'probe_supported': role == 'codex',
            'dispatch_available': False,
            'reason': 'build_adapter_not_implemented' if role == 'codex'
                      else 'verified_antigravity_profile_unavailable'}


def verify_probe_route(argv, url):
    try:
        endpoint = urlsplit(url)
        safe = (endpoint.scheme == 'http' and endpoint.hostname == '127.0.0.1'
                and endpoint.port is not None and 1 <= endpoint.port <= 65535
                and endpoint.username is None and endpoint.password is None
                and endpoint.path == '/v1' and not endpoint.query and not endpoint.fragment)
    except ValueError:
        safe = False
    if not safe:
        fail('capability_unavailable', 'Probe requires its exact numeric loopback route')
    planning_codex.verify_preflight_route(argv, url)


def profile_digest():
    """Include reused launch controls and schema implementation in proof identity."""
    files = (Path(__file__), Path(__file__).with_name('protocol.py'), Path(planning_codex.__file__),
             Path(platform_module.__file__), Path(process_module.__file__), Path(profiles_module.__file__),
             Path(process_module.__file__).with_name('windows_gate.py'))
    return digest({'profile': 'build-codex-zero-tools-probe-v1',
        'assets': {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
        'disabled_features': planning_codex.DISABLED_FEATURES,
        'probe_timeout': PROBE_TIMEOUT, 'output_limit': MAX_OUTPUT})


@dataclass(frozen=True, eq=False)
class CapabilityProof:
    """A registry-issued in-memory observation, not a serializable permission grant."""
    identity_json: str


class _Provider(planning_codex.OfflineProvider):
    def __init__(self, schema):
        super().__init__()
        self.expected_schema = schema
        self.schema_matches = []

    def events_for(self, request):
        text = request.get('text')
        supplied = text.get('format') if isinstance(text, dict) else None
        if not isinstance(supplied, dict):
            raise ValueError('Invalid structured-output request')
        self.schema_matches.append(supplied.get('type') == 'json_schema'
                                   and supplied.get('strict') is True
                                   and supplied.get('schema') == self.expected_schema)
        return planning_codex.completion_events(probe_reply())

    async def handle(self, reader, writer):
        try:
            await super().handle(reader, writer)
        except (AttributeError, TypeError, KeyError):
            # The shared transport already closes the writer and detaches its
            # handler. Malformed nested request data is still a failed probe.
            self.errors.append('invalid_request_shape')


class CapabilityRegistry:
    """Only built-in profiles. Caller JSON cannot register executors or import proof."""

    def __init__(self):
        self._proofs = WeakKeyDictionary()

    async def probe(self, role, purpose, selected, evidence_root, project_root):
        _role(role, purpose)
        selected = settings(selected)
        # No fall-through to the investigation's plan/sandbox flags. Missing
        # independently verified controls must refuse before resolution or launch.
        if role == 'agy':
            fail('capability_unavailable', 'Verified Antigravity build profile unavailable')
        root, project = Path(evidence_root).resolve(), Path(project_root).resolve()
        if root.is_relative_to(project) or project.is_relative_to(root):
            fail('scope_unavailable', 'Capability artifacts must not overlap project inputs')
        try:
            root.mkdir(mode=0o700, parents=True, exist_ok=False)
        except FileExistsError as exc:
            raise PlanningError('operation_conflict', 'Capability output exists; preserve it') from exc
        except OSError as exc:
            raise PlanningError('capability_unavailable', 'Private capability output unavailable') from exc
        try:
            command = tuple(resolve_command(['codex']))
            validate_windows_command(command)
            before = await asyncio.to_thread(planning_codex.command_identity, command)
            profile = profile_digest()
            schema = response_schema()
            # The complete probe (including CLI version and cleanup) is bounded.
            async with asyncio.timeout(PROBE_TIMEOUT):
                version = await run_process([*command, '--version'], root, root / 'version',
                    min(10, PROBE_TIMEOUT), env=minimal_env(), output_limit=16384,
                    require_process_proof=True)
                if (version['exit'] or not version['stdout'].strip().startswith('codex-cli ')
                        or not self._stopped(version)):
                    fail('capability_unavailable', 'Codex version/cleanup could not be verified')
                with tempfile.TemporaryDirectory(prefix='duet-build-probe-') as temporary:
                    work = Path(temporary).resolve()
                    if work.is_relative_to(project) or project.is_relative_to(work):
                        fail('capability_unavailable', 'Probe scratch overlaps project inputs')
                    atomic_json(work / 'schema.json', schema)
                    async with _Provider(schema) as provider:
                        argv = planning_codex.arguments(command, selected, work, probe_url=provider.url)
                        verify_probe_route(argv, provider.url)
                        # Inherit no HOME, provider key, proxy, or agent config env.
                        # No authentication material is needed by the local fixture.
                        env = {**minimal_env(), 'DUET_PREFLIGHT_KEY': 'offline-fixture-only',
                               'NO_PROXY': '127.0.0.1,localhost', 'no_proxy': '127.0.0.1,localhost'}
                        result = await run_process(argv, work, root / 'probe', PROBE_TIMEOUT,
                            stdin='Return only the supplied offline fixture JSON. No tools.\n'
                                  + json.dumps(probe_reply()), env=env,
                            output_limit=MAX_OUTPUT, require_process_proof=True)
                    planning_codex.inspect_events(result['stdout'])
                    expected = [{'model': selected['models'][role], 'tools': [],
                                 'effort': selected['efforts'][role]}]
                    if (result['exit'] or not self._stopped(result) or provider.errors
                            or provider.requests != expected or provider.schema_matches != [True]
                            or read_json(work / 'reply.json', MAX_OUTPUT) != probe_reply()):
                        fail('capability_unavailable', 'Tool-free build protocol probe failed')
            if (before != await asyncio.to_thread(planning_codex.command_identity, command)
                    or profile != profile_digest() or schema != response_schema()):
                fail('capability_unavailable', 'Launch assets or controls changed during probe')
            identity = {'profile': 'build-codex-zero-tools-probe-v1', 'role': role,
                'purpose': purpose, 'model': selected['models'][role],
                'effort': selected['efforts'][role], 'command_files': before,
                'profile_digest': profile, 'schema_digest': digest(schema),
                'version': version['stdout'].strip(), 'offered_tools': [],
                'probe_requests': 1, 'process_stopped': True, 'dispatch_available': False,
                'limitations': ['Trusted installed CLI/host; not OS isolation',
                                'Offline protocol observation; no live build adapter']}
            process_evidence = {name: {k: v for k, v in item.items()
                                      if k not in ('stdout', 'stderr')}
                                for name, item in (('version', version), ('probe', result))}
            identity['process_evidence_digest'] = digest(process_evidence)
            atomic_json(root / 'process.json', process_evidence)
            atomic_json(root / 'capability.json', identity)
            proof = CapabilityProof(json.dumps(identity, sort_keys=True))
            self._proofs[proof] = (role, purpose, command, before, profile, digest(schema),
                                  selected['models'][role], selected['efforts'][role])
            return proof
        except asyncio.CancelledError:
            raise
        except (OSError, ValueError, RuntimeError, TimeoutError, StopRun) as exc:
            raise PlanningError('capability_unavailable',
                                'Offline build capability probe failed; no live call was reserved') from exc

    @staticmethod
    def _stopped(result):
        proof = result.get('process_proof', {})
        return (proof.get('stopped') is True
                and proof.get('mechanism') in ('windows-job-empty', 'posix-group-absent')
                and type(proof.get('native_identity')) is int
                and proof['native_identity'] > 0
                and isinstance(proof.get('owner_nonce'), str)
                and re.fullmatch('[0-9a-f]{32}', proof['owner_nonce']) is not None)

    async def revalidate(self, proof, role, purpose, selected):
        _role(role, purpose)
        selected = settings(selected)
        if type(proof) is not CapabilityProof or proof not in self._proofs:
            fail('capability_unavailable', 'Only this registry can validate its own issued observation')
        saved_role, saved_purpose, command, files, profile, schema, model, effort = self._proofs[proof]
        try:
            current = tuple(resolve_command([role]))
            if (role != saved_role or purpose != saved_purpose or current != command
                    or selected['models'][role] != model or selected['efforts'][role] != effort
                    or profile_digest() != profile or digest(response_schema()) != schema
                    or await asyncio.to_thread(planning_codex.command_identity, current) != files):
                fail('capability_unavailable', 'Agent selection, launch assets or controls changed')
        except (OSError, ValueError, RuntimeError, StopRun) as exc:
            raise PlanningError('capability_unavailable', 'Offline capability observation is stale') from exc
        return json.loads(proof.identity_json)

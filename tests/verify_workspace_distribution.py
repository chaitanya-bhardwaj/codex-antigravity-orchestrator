"""Installed-only Git demo; run with python -I -S and a fresh wheel target.

No SDK, Spec Kit installation or agent account is needed or invoked.
"""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile

repository = Path(__file__).resolve().parents[1]
target = Path(sys.argv[1]).resolve()
sys.path = [str(target), *[p for p in sys.path if p and Path(p).resolve() != repository]]
import duet
assert Path(duet.__file__).resolve().is_relative_to(target)
assert importlib.util.find_spec('mcp') is None
code = ('import sys,runpy,importlib.util; target=sys.argv[1]; sys.path.insert(0,target); '
        'assert importlib.util.find_spec("mcp") is None; '
        'sys.argv=["duet.workspaces",*sys.argv[2:]]; runpy.run_module("duet.workspaces",run_name="__main__")')
with tempfile.TemporaryDirectory(prefix='duet-installed-workspace-') as temporary:
    root = Path(temporary).resolve()
    help_result = subprocess.run([sys.executable, '-B', '-I', '-S', '-c', code, str(target), '--help'],
        cwd=root, capture_output=True, timeout=30, check=True)
    assert b'preview-remove' in help_result.stdout and b'demo' in help_result.stdout
    request = root / 'request.json'
    request.write_text(json.dumps({'operation_id': 'installed-workspace-demo',
        'destination': str(root / 'owned-demo')}), encoding='utf-8')
    result = subprocess.run([sys.executable, '-B', '-I', '-S', '-c', code, str(target), 'demo', '--input', str(request)],
        cwd=root, capture_output=True, timeout=240, check=True)
    response = json.loads(result.stdout)
    report = response['result']
    assert report['actual_git'] and report['simulated_lead'] and report['agent_calls'] == 0
    assert all(report[k] for k in ('source_preserved', 'index_preserved', 'starting_refs_preserved',
        'candidate_exact', 'separate_workspaces', 'clean_copy_removed', 'usage_preserved', 'retained_refs'))
    assert report['candidate']['review_status'] == 'unreviewed'
    assert report['candidate']['task_id'] == 'T1'
    assert response['real_builder_available'] is False and response['project_execution_complete'] is False
    assert (root / 'owned-demo/report.json').exists()
    print(json.dumps({'installed_wheel':True,'site_packages_disabled':True,'optional_mcp_available':False,
        'runtime_spec_kit':False,'actual_git_demo':True,'exact_unreviewed_candidate':True,
        'clean_copy_removed':True,'originals_preserved':True,'live_agent_calls':0,'git_version':report['git_version']}))

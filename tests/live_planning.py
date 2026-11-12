"""One explicitly authorized live planning call. Never part of offline tests."""
import argparse
import asyncio
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from duet.planning.service import PlanningService
from duet.planning.models import CAPABILITIES


async def run(args):
    root = Path(args.directory).resolve()
    root.mkdir(parents=True, exist_ok=False)
    project = root / 'sample-project'
    project.mkdir()
    source = project / 'main.py'
    original = b"print('hello')\n"
    source.write_bytes(original)
    service = PlanningService(root / 'session')
    selected = {'preset': 'basic-approvals', 'call_limits': {'codex': 1, 'agy': 0},
                'permissions': {key: 'allow' if key == 'read' else 'deny' for key in CAPABILITIES},
                'models': {'codex': 'gpt-6.1-sol', 'agy': 'gemini-3.8-flash-high'},
                'efforts': {'codex': args.effort, 'agy': 'high'}}
    service.create({'operation_id': 'trial-create', 'brief': 'Plan a tiny Python CLI name option. Preserve the default hello output. Do not build it.',
                    'project_root': str(project), 'project_kind': 'python-cli', 'selected_files': ['main.py'], 'settings': selected})
    shown = service.show()
    print(json.dumps({'trial': 'LIVE, one Codex CLI planning invocation maximum',
                      'model': selected['models']['codex'], 'effort': selected['efforts']['codex'], 'builder_calls': 0,
                      'model_call_deadline_seconds': 90, 'selected_source': 'Generated main.py only',
                      'permissions': selected['permissions']}), flush=True)
    service.confirm_planning({'operation_id': 'trial-consent', 'expected_state_version': shown['state_version'],
                              'confirmed_digest': shown['result']['planning_digest']})
    result = await service.generate({'operation_id': 'trial-generate', 'expected_state_version': service.show()['state_version'],
                                     'intent': 'Produce a minimal, reviewable plan only. No questions are needed for this disposable greeting example.'})
    assert source.read_bytes() == original, 'Original sample source changed'
    assert service._current()['usage'] == {'codex': 1, 'agy': 0}
    service.export({'destination': str(root / 'handoff')})
    # Deliberately do not approve the generated build plan or start execution.
    print(json.dumps({'status': result['status'], 'attached': result['result']['attached'],
                      'usage': service.show()['result']['usage'], 'builder_calls': 0,
                      'source_unchanged': True, 'plan_approved_for_building': False,
                      'handoff': str(root / 'handoff')}))


def main():
    parser = argparse.ArgumentParser(description='LIVE one-call Codex planning trial, requires explicit user authorization')
    parser.add_argument('--directory', required=True, help='New private trial directory; existing destinations are refused')
    parser.add_argument('--effort', choices=('low', 'medium', 'high'), default='medium', help='Explicitly authorized Codex reasoning effort')
    parser.add_argument('--authorize-one-call', action='store_true', help='Only use after explicit approval of the displayed trial scope and budget')
    args = parser.parse_args()
    if not args.authorize_one_call:
        parser.error('Explicit authorization is required; no trial directory or model call was created')
    asyncio.run(run(args))


if __name__ == '__main__':
    main()

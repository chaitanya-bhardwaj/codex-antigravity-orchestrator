"""Disposable planning demonstration with an explicitly simulated lead."""
import argparse
import asyncio
import json
from pathlib import Path
from .service import PlanningService


async def demo(directory):
    root = Path(directory).resolve()
    root.mkdir(parents=True, exist_ok=False)
    project = root / 'project'
    project.mkdir()
    (project / 'main.py').write_text("print('hello')\n", encoding='utf-8')
    service = PlanningService(root / 'session')
    service.create({'operation_id': 'demo-create', 'brief': 'Plan a greeting CLI change; do not build it',
                    'project_root': str(project), 'project_kind': 'python-cli', 'selected_files': ['main.py'],
                    'settings': {'preset': 'basic-approvals', 'call_limits': {'codex': 1, 'agy': 0},
                                 'models': {'codex': 'simulated-lead', 'agy': 'not-invoked'}}})
    shown = service.show()
    service.confirm_planning({'operation_id': 'demo-consent', 'expected_state_version': shown['state_version'],
                              'confirmed_digest': shown['result']['planning_digest']})
    async def simulated_lead(request):
        return {'requirements': [{'id': 'R1', 'intent': 'Greeting option', 'description': 'Support a named greeting',
                 'priority': 'required', 'verification': ['A future command check observes the requested name']}],
                'tasks': [{'id': 'T1', 'intent': 'Implement greeting option', 'title': 'Add and test a name option',
                 'requirement_ids': ['R1'], 'dependency_ids': [], 'acceptance_criteria': ['Default greeting is preserved',
                                                                                         'Named greeting passes its check']}],
                'questions': [], 'assumptions': ['Keep the CLI small'],
                'observed_behavior': ['Supplied main.py prints hello'], 'requested_changes': ['Plan a name option']}
    await service.generate({'operation_id': 'demo-generate', 'expected_state_version': service.show()['state_version'],
                            'intent': 'Simulated plan only'}, lead=simulated_lead)
    shown = service.show()
    service.approve({'operation_id': 'demo-approve', 'expected_state_version': shown['state_version'],
                     'confirmed_digest': shown['result']['plan_digest']})
    service.export({'destination': str(root / 'handoff')})
    return {'simulated_demo': True, 'status': service.show()['status'], 'live_model_calls': 0,
            'simulated_lead_reservations': 1, 'builder_calls': 0,
            'handoff': str(root / 'handoff'), 'message': 'Approved sample plan only; no code was built'}


def main():
    parser = argparse.ArgumentParser(description='Simulated planning journey; no real model or builder calls')
    parser.add_argument('--directory', required=True, help='New disposable directory, never an existing project')
    args = parser.parse_args()
    print(json.dumps(asyncio.run(demo(args.directory))))


if __name__ == '__main__':
    main()

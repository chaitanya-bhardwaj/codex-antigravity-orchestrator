"""JSON CLI adapter for the planning prototype. Never starts builder execution."""
import argparse
import asyncio
import json
import sys
from .models import PlanningError
from .service import PlanningService
from .store import read_json


def main():
    parser = argparse.ArgumentParser(description='Duet planning-only prototype')
    parser.add_argument('command', choices=('create', 'show', 'configure', 'confirm-planning', 'generate',
                                          'answer', 'revise', 'confirm-git-init', 'approve', 'export'))
    parser.add_argument('--session', required=True)
    parser.add_argument('--input')
    args = parser.parse_args()
    try:
        if args.command != 'show' and not args.input:
            raise PlanningError('invalid_input', '--input is required for this command')
        if args.command == 'show' and args.input:
            raise PlanningError('invalid_input', 'show takes no input file')
        service = PlanningService(args.session)
        request = read_json(args.input, 256 * 1024) if args.input else None
        method = getattr(service, args.command.replace('-', '_'))
        if args.command == 'generate':
            result = asyncio.run(method(request))
        else:
            result = method(request) if request is not None else method()
        print(json.dumps(result, ensure_ascii=True, allow_nan=False))
        return 0
    except PlanningError as exc:
        code = exc.code
        exit_code = (6 if code in ('invalid_state', 'unsupported_schema') else
                     4 if code in ('session_busy', 'planning_in_progress', 'operation_conflict') else
                     2 if code in ('invalid_input', 'scope_unavailable') else
                     3 if code in ('stale_state', 'stale_context', 'stale_approval', 'planning_consent_required',
                                   'budget_exhausted', 'unresolved_questions', 'readiness_blocked',
                                   'git_init_confirmation_required', 'git_scope_conflict') else 5)
        print(json.dumps({'schema_version': 1, 'error': {'code': code, 'message': str(exc),
              'retryable': code in ('session_busy', 'planning_in_progress'), 'affected_items': [],
              'current_state_version': exc.current_state_version}}))
        return exit_code
    except (ValueError, TypeError, KeyError, OSError):
        print(json.dumps({'schema_version': 1, 'error': {'code': 'invalid_input',
              'message': 'Invalid request or inaccessible input/output path', 'retryable': False,
              'affected_items': [], 'current_state_version': None}}))
        return 2


if __name__ == '__main__':
    sys.exit(main())

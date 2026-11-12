"""JSON controls for execution metadata and the explicit offline demonstration."""
import argparse
import asyncio
import json
import sys
from ..planning.models import PlanningError
from ..planning.store import read_json
from .service import ExecutionService


def main():
    parser = argparse.ArgumentParser(description='Duet execution contracts; real dispatch unavailable')
    parser.add_argument('command', choices=('preview', 'prepare', 'show', 'request-action', 'decide',
                                          'reconcile', 'resolve-escalation', 'demo'))
    parser.add_argument('--session')
    parser.add_argument('--input')
    args = parser.parse_args()
    try:
        if args.command == 'demo':
            if args.session or not args.input:
                raise PlanningError('invalid_input', 'demo takes --input only, without --session')
            from .fixtures import demo
            result = asyncio.run(demo(read_json(args.input, 256 * 1024)))
        else:
            if not args.session or (args.command != 'show' and not args.input) or (args.command == 'show' and args.input):
                raise PlanningError('invalid_input', 'Use --session and --input; show takes no input')
            service = ExecutionService(args.session)
            method = getattr(service, args.command.replace('-', '_'))
            result = method(read_json(args.input, 256 * 1024)) if args.input else method()
        print(json.dumps(result, ensure_ascii=True, allow_nan=False))
        return 0
    except PlanningError as exc:
        code = exc.code
        exit_code = (6 if code in ('invalid_state', 'unsupported_schema', 'upgrade_conflict') else
                     4 if code in ('session_busy', 'task_busy', 'operation_conflict') else
                     2 if code in ('invalid_input', 'scope_unavailable', 'quota_exceeded') else
                     5 if code in ('attempt_uncertain', 'evidence_unavailable', 'evidence_conflict', 'executor_failed') else 3)
        result = {'schema_version': 1, 'error': {'code': code, 'message': str(exc),
                  'retryable': code in ('session_busy', 'task_busy'), 'affected_items': [],
                  'current_state_version': exc.current_state_version}}
    except (ValueError, TypeError, KeyError, OSError):
        exit_code = 2
        result = {'schema_version': 1, 'error': {'code': 'invalid_input', 'message': 'Invalid request or inaccessible path',
                  'retryable': False, 'affected_items': [], 'current_state_version': None}}
    print(json.dumps(result, ensure_ascii=True, allow_nan=False))
    return exit_code


if __name__ == '__main__':
    sys.exit(main())

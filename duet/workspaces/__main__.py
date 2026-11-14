"""Bounded JSON controls for task working copies; no agent dispatch."""
import argparse
import json
import sys

from ..planning.models import PlanningError
from ..planning.store import read_json
from .service import WorkspaceService


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise PlanningError('invalid_input', 'Invalid workspace command arguments')


def main():
    try:
        parser = Parser(description='Duet task workspaces; builders and integration unavailable')
        parser.add_argument('command', choices=('show', 'preview-create', 'create',
            'inspect', 'preview-capture', 'capture', 'reconcile', 'preview-remove', 'remove', 'demo'))
        parser.add_argument('--session')
        parser.add_argument('--input')
        args = parser.parse_args()
        if args.command == 'demo':
            if args.session is not None or args.input is None:
                raise PlanningError('invalid_input', 'demo requires only --input, without --session')
            from .fixtures import demo
            result = demo(read_json(args.input, 256 * 1024))
            print(json.dumps(result, ensure_ascii=True, allow_nan=False))
            return 0
        if args.session is None:
            raise PlanningError('invalid_input', 'Workspace controls require --session')
        if (args.command == 'show') != (args.input is None):
            raise PlanningError('invalid_input', 'show takes no input; other controls require --input')
        service = WorkspaceService(args.session)
        if args.command == 'show':
            result = service.show()
        else:
            request = read_json(args.input, 256 * 1024)
            controls = {'preview-create': service.preview_create, 'create': service.create,
                'inspect': service.inspect, 'preview-capture': service.preview_capture, 'capture': service.capture,
                'reconcile': service.reconcile, 'preview-remove': service.preview_remove, 'remove': service.remove}
            result = controls[args.command](request)
        print(json.dumps(result, ensure_ascii=True, allow_nan=False))
        return 0
    except PlanningError as exc:
        code = exc.code
        exit_code = (6 if code in ('invalid_state', 'unsupported_schema', 'upgrade_conflict') else
                     4 if code in ('session_busy', 'repository_busy', 'root_busy', 'workspace_busy',
                                   'operation_conflict', 'resource_conflict', 'workspace_exists') else
                     5 if code in ('workspace_uncertain', 'repository_uncertain', 'git_failed',
                                   'deadline_exceeded', 'evidence_conflict') else
                     2 if code in ('invalid_input', 'scope_unavailable', 'quota_exceeded', 'path_unsupported') else 3)
        error = {'code': code, 'message': str(exc), 'retryable': code in
            ('session_busy', 'repository_busy', 'root_busy', 'workspace_busy'), 'affected_items': [],
            'current_state_version': exc.current_state_version}
    except (OSError, TypeError, ValueError, KeyError):
        exit_code = 2
        error = {'code': 'invalid_input', 'message': 'Invalid request or inaccessible path',
                 'retryable': False, 'affected_items': [], 'current_state_version': None}
    print(json.dumps({'schema_version': 1, 'error': error}, ensure_ascii=True, allow_nan=False))
    return exit_code


if __name__ == '__main__':
    sys.exit(main())

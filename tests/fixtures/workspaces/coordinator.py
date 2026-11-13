"""Fixed offline contender. Never invokes an agent or executes caller commands."""
import json
from pathlib import Path
import sys
import os
import subprocess
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from duet.workspaces.service import RepositoryCoordinator
from duet.planning.models import PlanningError

try:
    if len(sys.argv) == 4 and sys.argv[3] == '--orphan':
        with RepositoryCoordinator(Path(sys.argv[1]), 'sha1', sys.argv[2], 'orphan', initialize=True) as coordinator:
            token = coordinator.begin(session_id=sys.argv[2], session_root=str(Path(sys.argv[1]).parent / 'missing-session'),
                operation_id='orphan', workspace_id=uuid.uuid4().hex, request_digest='a'*64,
                intent_digest='b'*64, kind='create', expected_resources={})
            receipt = coordinator.receipt(token)
            receipt.update(process_state='may_run', process_evidence={'command_id': uuid.uuid4().hex,
                'command_digest': 'c'*64, 'runner': 'duet-native-v1', 'profile': 'workspace-git-v1',
                'executable_digest': 'd'*64})
            coordinator.save_receipt(receipt)
            child = subprocess.Popen([sys.executable, '-I', '-c', 'import time; time.sleep(3)'],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            print(json.dumps({'child_pid': child.pid, 'token': token}), flush=True)
            os._exit(0)
    with RepositoryCoordinator(Path(sys.argv[1]), 'sha1', sys.argv[2], 'probe', initialize=False) as coordinator:
        coordinator.require_clear()
    print(json.dumps({'clear': True}))
except PlanningError as exc:
    print(json.dumps({'code': exc.code}))
    sys.exit(3)

"""Fixed offline contender. Never invokes an agent or executes caller commands."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from duet.workspaces.service import RepositoryCoordinator
from duet.planning.models import PlanningError

try:
    with RepositoryCoordinator(Path(sys.argv[1]), 'sha1', sys.argv[2], 'probe', initialize=False) as coordinator:
        coordinator.require_clear()
    print(json.dumps({'clear': True}))
except PlanningError as exc:
    print(json.dumps({'code': exc.code}))
    sys.exit(3)

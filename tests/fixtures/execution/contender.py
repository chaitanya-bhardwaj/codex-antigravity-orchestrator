"""Offline cross-process contention worker, never a real agent."""
import asyncio
import json
from pathlib import Path
import sys
import time
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from duet.planning.models import PlanningError
from duet.planning.service import PlanningService
from duet.execution.service import ExecutionService
from duet.execution.fixtures import FixtureExecutor, sample_plan


async def main():
    kind, session, request_file, gate, ready = sys.argv[1:]
    request = json.loads(Path(request_file).read_text())
    Path(ready).write_text('ready')
    deadline = time.monotonic() + 15
    while not Path(gate).exists():
        if time.monotonic() >= deadline:
            raise RuntimeError('Fixture gate timed out')
        await asyncio.sleep(.01)
    try:
        if kind == 'planning':
            async def lead(_):
                return sample_plan()
            await PlanningService(session).generate(request, lead=lead)
        else:
            await ExecutionService(session).dispatch(request, executor=FixtureExecutor())
        print(json.dumps({'outcome': 'completed'}))
    except PlanningError as exc:
        print(json.dumps({'outcome': exc.code}))


asyncio.run(main())

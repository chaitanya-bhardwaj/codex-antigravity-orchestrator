"""Run one configured package recipe without any agent calls or public operations."""
import asyncio
import json
from pathlib import Path
import sys

from duet.actions import Actions, source_hash
from duet.config import load_config
from duet.profiles import get_profile
from duet.state import State, fingerprint


async def main():
    config = load_config(sys.argv[1])
    task = config["tasks"][0]
    profile = get_profile(config)
    state = State(sys.argv[2], {"config": fingerprint(config), "tools": profile.identity(config),
                              "sources": {task["name"]: source_hash(task["path"])}})
    try:
        result = await Actions(config, state).execute(task, profile.baseline, "baseline")
        print(json.dumps({"task": task["name"], "passed": profile.passed(task, [result]),
                          "stages": [{"name": r["name"], "exit": r["exit"]} for r in result.get("records", [])],
                          "evidence": result["evidence"]}, indent=2))
        if not profile.passed(task, [result]):
            raise SystemExit(1)
    finally:
        state.close()


asyncio.run(main())

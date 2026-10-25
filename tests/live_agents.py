"""One authorized supervised round trip, never part of offline tests."""
import asyncio
from pathlib import Path
import sys

from duet.agents import Agents
from duet.coordinator import load_config
from duet.state import State, fingerprint


async def main():
    config = load_config(Path(__file__).resolve().parents[1] / "config.example.json")
    state = State(sys.argv[1], {"trial": "adapter round trip v1", "config": fingerprint(config)})
    try:
        agents = Agents(config, state)
        worker = await agents.call("agy", {
            "instructions": "Adapter smoke test only. Do not use any tool. Return status blocked with summary 'Adapter ready; no compiler evidence was requested.' Other fields empty. This is not a package investigation."})
        reviewer = await agents.call("codex", {
            "instructions": "Adapter smoke test only. Do not use any tool. Review the following response. Return blocked and explain it correctly makes no compiler claim. Other fields empty.",
            "worker": worker})
        assert worker["status"] == reviewer["status"] == "blocked"
        print("Antigravity -> Codex structured round trip PASS")
        print("Calls:", state.data["calls"])
        print("Evidence:", state.root)
    finally:
        state.close()


asyncio.run(main())

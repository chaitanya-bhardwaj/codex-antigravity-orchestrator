"""Explicit real-Pixi/bubblewrap check, outside ordinary dependency-free unit tests."""
import asyncio
import json
import os
from pathlib import Path
import sys

from duet.actions import Actions, differential, package_passed, source_hash
from duet.config import load_config
from duet.profiles import LFortranProfile
from duet.state import State, fingerprint


async def main():
    root = Path(__file__).resolve().parents[1]
    config = load_config(root / "config.example.json")
    package = {"name": "tiny", "path": str(root / "tests/fixtures/tiny")}
    config["tasks"] = [package]
    state = State(Path(sys.argv[1]), {"config": fingerprint(config), "tools": LFortranProfile().identity(config),
                                    "sources": {"tiny": source_hash(package["path"])}})
    os.environ["DUET_TEST_SECRET"] = "must-not-be-inherited"
    try:
        actions = Actions(config, state)
        result = await actions.execute(package, {"type": "package"}, "package")
        assert package_passed([result]), json.dumps(result, indent=2)
        hidden = str(Path.home() / ".duet-host-marker")
        program = """program isolation
implicit none
logical :: found
character(80) :: value
integer :: status
inquire(file='""" + hidden + """', exist=found)
if (found) error stop 1
call get_environment_variable('DUET_TEST_SECRET', value, status=status)
if (status == 0) error stop 2
print '(a)', 'sandbox ok'
end program
"""
        result = await actions.execute(package, {"type": "probe", "files": [
            {"path": "isolation.f90", "content": program}]}, "probe")
        assert not differential(result), json.dumps(result, indent=2)
        records = {item["name"]: item for item in result["records"]}
        for mode in ("reference", "normal", "fast", "f23"):
            assert records[mode + "_compile"]["exit"] == 0, result
            assert records[mode + "_run"]["exit"] == 0, result
            assert records[mode + "_run"]["stdout"].strip() == "sandbox ok", result
        print("Real Pixi CMake fixture: reference + LFortran PASS")
        print("Isolation probe: reference / normal / fast / f23 PASS")
        print("Evidence:", state.root)
    finally:
        state.close()


asyncio.run(main())

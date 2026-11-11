"""Create an explicitly simulated investigation; also supplies its offline agent double."""
import argparse
import json
from pathlib import Path
import sys


def agent(role, args):
    prompt = sys.stdin.read() if role == "codex" else args[args.index("-p") + 1]
    context = json.loads(prompt.split("\nReview the actual evidence, not the prior agent's confidence.\n", 1)[1])
    passed = all(record.get("passed") for item in context["history"]
                 for record in item["result"].get("records", []))
    reply = {"status": "passed" if passed else "blocked", "summary": "Simulated configured-check result.",
             "instructions": "", "action_json": "", "validity": "", "issue_title": "", "issue_body": ""}
    if role == "codex":
        Path(args[args.index("--output-last-message") + 1]).write_text(json.dumps(reply), encoding="utf-8")
        print(json.dumps({"type": "turn.completed", "usage": {"input_tokens": 0, "output_tokens": 0}}))
    else:
        print(json.dumps({"status": "SUCCESS", "response": json.dumps(reply)}))


def create_demo(directory):
    root = Path(directory).resolve()
    # Refuse replacement of any previous demo or user directory contents.
    root.mkdir(parents=True, exist_ok=False)
    project = root / "project"
    project.mkdir()
    (project / "main.py").write_text("print('demo check passed')\n", encoding="utf-8")
    config = {"version": 1,
              "profile": {"name": "checks", "repository": "example/demo", "execution": "trusted-host", "search": "disabled"},
              "models": {"codex": "demo-codex", "agy": "demo-antigravity"},
              "agents": {role + "_command": [sys.executable, str(Path(__file__).resolve()), role]
                         for role in ("codex", "agy")},
              "limits": {"codex_calls": 2, "agy_calls": 2},
              "tasks": [{"name": "simulated-failure", "path": str(project), "checks": [
                  {"name": "check", "argv": ["{python}", "main.py"], "stdout_contains": "intentionally absent"}]},
                        {"name": "simulated-success", "path": str(project), "checks": [
                  {"name": "check", "argv": ["{python}", "main.py"], "stdout_contains": "demo check passed"}]}]}
    (root / "demo.local.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    registry = {"version": 1, "investigations": [{"id": "demo", "description": "Offline simulated investigation, no live models",
                                                 "config": "demo.local.json", "demo": True}]}
    (root / "registry.local.json").write_text(json.dumps(registry, indent=2), encoding="utf-8")
    return root / "registry.local.json"


def main():
    if len(sys.argv) > 1 and sys.argv[1] in {"codex", "agy"}:
        agent(sys.argv[1], sys.argv[2:])
        return
    parser = argparse.ArgumentParser(description="Create a Duet demo with simulated agents and no paid calls")
    parser.add_argument("--directory", required=True, help="New private demo directory; must not already exist")
    args = parser.parse_args()
    print(create_demo(args.directory))


if __name__ == "__main__":
    main()

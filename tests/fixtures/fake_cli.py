"""Offline protocol double. No model service, credentials, network, or project tools."""
import json
from pathlib import Path
import sys


role, args = sys.argv[1], sys.argv[2:]
prompt = sys.stdin.read() if role == "codex" else args[args.index("-p") + 1]
context = json.loads(prompt.split("\nReview the actual evidence, not the prior agent's confidence.\n", 1)[1])
reply = {"status": "blocked", "summary": "Configured check fails; local investigation only.",
         "instructions": "", "action_json": "", "validity": "", "issue_title": "", "issue_body": ""}
if role == "codex":
    if all(record.get("passed") for item in context["history"] for record in item["result"].get("records", [])):
        reply.update(status="passed", summary="Configured fixture checks passed.")
    Path(args[args.index("--output-last-message") + 1]).write_text(json.dumps(reply), encoding="utf-8")
    print(json.dumps({"type": "turn.completed", "usage": {"input_tokens": 0, "output_tokens": 0}}))
else:
    if not any(item["action"]["type"] == "read" for item in context["history"]):
        reply.update(status="action", action_json=json.dumps({"type": "read", "paths": ["main.py"]}))
    print(json.dumps({"status": "SUCCESS", "response": json.dumps(reply), "usage": {"total_tokens": 0}}))

import json
import os
from pathlib import Path
import re
import string


DEFAULT_LIMITS = {"codex_calls": 2, "agy_calls": 2, "rounds_per_package": 8,
                  "agent_seconds": 600, "action_seconds": 600,
                  "run_seconds": 7200, "jobs": 4, "memory_mb": 4096}


def expand_path(value, base):
    if not isinstance(value, str) or not value:
        raise ValueError("expected a nonempty path")
    try:
        value = string.Template(value).substitute(os.environ)
    except KeyError as exc:
        raise ValueError(f"missing path environment variable: {exc.args[0]}") from None
    path = Path(value).expanduser()
    return str((base / path if not path.is_absolute() else path).resolve(strict=True))


def load_config(path):
    path = Path(path).resolve(strict=True)
    config = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(config, dict) or set(config) - {"version", "profile", "models", "agents", "limits", "tasks"}:
        raise ValueError("unknown configuration fields")
    if config.get("version") != 1:
        raise ValueError("configuration version must be 1")
    limits = config.get("limits", {})
    if not isinstance(limits, dict) or set(limits) - set(DEFAULT_LIMITS):
        raise ValueError("unknown limit")
    config["limits"] = {**DEFAULT_LIMITS, **limits}
    for name, value in config["limits"].items():
        if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 100000:
            raise ValueError(f"invalid positive integer limit: {name}")
    if config["limits"]["jobs"] > 8 or not 128 <= config["limits"]["memory_mb"] <= 16384:
        raise ValueError("local physical resource cap exceeded")
    models = config.get("models")
    if not isinstance(models, dict) or set(models) != {"codex", "agy"}:
        raise ValueError("configure both model names explicitly")
    if any(not isinstance(v, str) or not re.fullmatch(r"[a-zA-Z0-9._/-]{1,100}", v) for v in models.values()):
        raise ValueError("model names must be bounded identifiers; no fallback is supported")
    agents = config.setdefault("agents", {})
    if not isinstance(agents, dict) or set(agents) - {"codex_command", "agy_command"}:
        raise ValueError("unknown agent setting")
    for command in agents.values():
        if not isinstance(command, list) or not command or any(not isinstance(a, str) or not a for a in command):
            raise ValueError("agent commands must be nonempty argv arrays")
    profile = config.get("profile")
    if not isinstance(profile, dict) or profile.get("name") not in {"checks", "lfortran"}:
        raise ValueError("profile must be checks or lfortran")
    fields = {"name", "repository", "execution"}
    if profile["name"] == "lfortran":
        fields |= {"compiler_root"}
    if not fields <= set(profile) or set(profile) - (fields | {"search"}):
        raise ValueError("unexpected or missing profile fields")
    profile.setdefault("search", "public" if profile["name"] == "lfortran" else "disabled")
    if profile["search"] not in {"public", "disabled"}:
        raise ValueError("search must be public or disabled")
    if not isinstance(profile["repository"], str) or not re.fullmatch(r"[\w.-]+/[\w.-]+", profile["repository"]):
        raise ValueError("repository must be an explicit owner/repo")
    if profile["execution"] not in {"bubblewrap", "trusted-host"}:
        raise ValueError("choose an explicit execution policy; there is no unsafe fallback")
    if profile["name"] == "checks" and profile["execution"] != "trusted-host":
        raise ValueError("generic checks currently require explicit trusted-host execution")
    if profile["name"] == "lfortran":
        profile["compiler_root"] = expand_path(profile["compiler_root"], path.parent)
        if not (Path(profile["compiler_root"]) / "pixi.toml").is_file():
            raise ValueError("compiler_root must contain the selected Pixi manifest")
    tasks = config.get("tasks")
    if not isinstance(tasks, list) or not 1 <= len(tasks) <= 20:
        raise ValueError("provide a bounded catalog of 1 to 20 tasks")
    names = set()
    for task in tasks:
        required = {"name", "path"} | ({"checks"} if profile["name"] == "checks" else set())
        if not isinstance(task, dict) or set(task) - (required | {"instructions"}) or not required <= set(task):
            raise ValueError("invalid task entry")
        name = task["name"]
        if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", name):
            raise ValueError("invalid task name")
        if name.casefold() in names:
            raise ValueError("duplicate task name")
        names.add(name.casefold())
        task["path"] = expand_path(task["path"], path.parent)
        if not Path(task["path"]).is_dir():
            raise ValueError("task path must be a directory")
        instructions = task.setdefault("instructions", "Investigate the first verified failure, then move on.")
        if not isinstance(instructions, str) or len(instructions) > 4000:
            raise ValueError("task instructions must be a bounded string")
        if profile["name"] == "lfortran":
            if not (Path(task["path"]) / "CMakeLists.txt").is_file():
                raise ValueError("LFortran profile currently supports CMake packages")
        else:
            checks = task["checks"]
            if not isinstance(checks, list) or not 1 <= len(checks) <= 10:
                raise ValueError("each task needs 1 to 10 named checks")
            seen = set()
            for check in checks:
                if (not isinstance(check, dict) or not {"name", "argv"} <= set(check)
                        or set(check) - {"name", "argv", "stdout_contains"}):
                    raise ValueError("invalid check fields")
                name = check["name"]
                if not isinstance(name, str) or not re.fullmatch(r"[\w-]{1,50}", name) or name.casefold() in seen:
                    raise ValueError("invalid or duplicate check name")
                seen.add(name.casefold())
                if (not isinstance(check["argv"], list) or not 1 <= len(check["argv"]) <= 50
                        or any(not isinstance(a, str) or len(a) > 10000 or "\0" in a for a in check["argv"])):
                    raise ValueError("check argv must be a bounded string array")
                if not check["argv"][0]:
                    raise ValueError("check executable is required")
                if "stdout_contains" in check and (not isinstance(check["stdout_contains"], str)
                                                   or len(check["stdout_contains"]) > 1000):
                    raise ValueError("stdout assertion must be a bounded string")
    return config

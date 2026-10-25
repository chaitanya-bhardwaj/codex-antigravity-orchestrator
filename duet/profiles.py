import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys

from .actions import Actions, differential, package_passed
from .platform import executable_name
from .state import StopRun


def hash_files(paths):
    result = {}
    for path in paths:
        path = Path(path)
        if not path.is_file():
            raise StopRun(f"missing selected tool: {path}")
        with path.open("rb") as handle:
            result[str(path)] = hashlib.file_digest(handle, "sha256").hexdigest()
    return result


def agent_tools(config):
    paths = []
    for role in ("codex", "agy"):
        command = resolve_command(config.get("agents", {}).get(role + "_command", [role]))
        paths += [Path(a) for a in command if Path(a).is_file()]
    return paths


def resolve_command(argv):
    values = [str(sys.executable) if value == "{python}" else value for value in argv]
    executable = shutil.which(values[0])
    if not executable:
        raise StopRun(f"executable unavailable: {values[0]}")
    return [executable, *values[1:]]


def failure_signature(result):
    return [(r["name"], r["exit"], r.get("stdout_sha256"), r.get("stderr_sha256"), r.get("passed"))
            for r in result.get("records", []) if not r["name"].endswith("_identity")]


def candidate_text(response):
    return all(response.get(field, "").strip() for field in ("validity", "issue_title", "issue_body"))


def searched(history):
    return any(item["action"].get("type") == "search" and "total" in item["result"]
               and "error" not in item["result"] for item in history)


class ChecksProfile:
    action_docs = """Profile: general project checks. Only these bounded actions are available:
{"type":"checks"} reruns the task's preconfigured checks in a fresh snapshot.
{"type":"read","paths":["src/example.py"],"start_line":1,"line_count":150} reads source ranges.
{"type":"search","query":"specific symptom keywords"} searches the configured repository's open/closed issues and PRs.
Models cannot supply shell or change the configured commands. A candidate is a local investigation draft,
not a proven new bug. Explain the expected project behavior and evidence; do not imply test failures alone
prove the source is incorrect. Passing means only that the configured checks passed.
"""
    baseline = {"type": "checks"}
    scope_note = "Only explicitly configured project checks were run. Passing is not complete project coverage."

    def identity(self, config):
        commands = [resolve_command(check["argv"])[0] for task in config["tasks"] for check in task["checks"]]
        return hash_files(sorted(set([Path(p) for p in commands] + agent_tools(config))))

    def actions(self, config, state):
        return Actions(config, state)

    def passed(self, task, results):
        expected = {check["name"] for check in task["checks"]}
        for result in reversed(results):
            if result.get("execution_failed"):
                return False
            if "records" in result:
                return ({r["name"] for r in result["records"]} == expected
                        and all(r.get("passed") is True for r in result["records"]))
        return False

    def confirmation(self, task, history, response):
        if not candidate_text(response) or not searched(history):
            return None
        return next((item for item in reversed(history) if item["action"]["type"] == "checks"
                     and item["result"].get("records")
                     and any(r.get("passed") is False for r in item["result"]["records"])), None)

    def confirmed(self, task, first, second):
        return failure_signature(first) == failure_signature(second)

    def lock_paths(self, config):
        return [task["path"] for task in config["tasks"]]


class LFortranProfile(ChecksProfile):
    action_docs = """Profile: LFortran package investigation. Only these actions are available:
{"type":"read","paths":["src/example.f90"],"start_line":1,"line_count":150} reads source ranges.
{"type":"package"} builds/tests with Pixi GFortran and LFortran using the CMake recipe.
{"type":"probe","files":[{"path":"mre.f90","content":"program..."}]} compiles/runs standalone
Fortran with GFortran and LFortran normal, --fast and --std=f23, with per-pass ASR checks.
{"type":"search","query":"specific symptom keywords"} searches open/closed issues and PRs.
Package-name searches alone are NOT sufficient deduplication. Explain Fortran language validity and
how the minimized case relates to the real package failure. Reference acceptance is not a standards proof.
"""
    baseline = {"type": "package"}
    scope_note = "UTC CMake package testing and standalone Fortran probes only. No compiler fixes or full compiler suites were run."

    def identity(self, config):
        root = Path(config["profile"]["compiler_root"])
        env = root / ".pixi/envs/llvm11"
        bindir = env / ("Library/bin" if os.name == "nt" else "bin")
        paths = [root / "build/llvm11/src/bin" / executable_name("lfortran"), root / "pixi.toml"]
        paths += [bindir / executable_name(name) for name in ("gfortran", "cmake", "ctest")]
        paths += [env / ("python.exe" if os.name == "nt" else "bin/python")]
        runtime = root / "build/llvm11/src/runtime"
        paths += sorted(p for p in runtime.iterdir() if p.is_file() and
                        (".so" in p.name or p.suffix.lower() in {".dll", ".dylib", ".lib", ".a"}))
        result = hash_files([*paths, *agent_tools(config)])
        result["git_head"] = subprocess.check_output(["git", "-c", "core.fsmonitor=false", "-C", str(root),
                                                      "rev-parse", "HEAD"], text=True).strip()
        result["git_diff"] = hashlib.sha256(subprocess.check_output([
            "git", "-c", "core.fsmonitor=false", "-C", str(root), "diff", "HEAD", "--", "src", "pixi.toml"])).hexdigest()
        return result

    def passed(self, task, results):
        return package_passed(results)

    def confirmation(self, task, history, response):
        if not candidate_text(response) or not searched(history):
            return None
        package_failure = False
        for item in history:
            records = {r["name"]: r for r in item["result"].get("records", [])}
            reference_ok = all(records.get("reference_" + phase, {}).get("exit") == 0
                               for phase in ("configure", "build", "test"))
            normal_failed = any(records.get("normal_" + phase, {}).get("exit", 0) != 0
                                for phase in ("configure", "build", "test"))
            package_failure |= reference_ok and normal_failed
        if not package_failure:
            return None
        return next((item for item in reversed(history) if item["action"]["type"] == "probe"
                     and differential(item["result"])), None)

    def confirmed(self, task, first, second):
        return differential(second) and failure_signature(first) == failure_signature(second)

    def lock_paths(self, config):
        return [config["profile"]["compiler_root"], *super().lock_paths(config)]


def get_profile(config):
    return LFortranProfile() if config["profile"]["name"] == "lfortran" else ChecksProfile()

import asyncio
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import urllib.parse
import urllib.request

from .process import run_process
from .platform import executable_name, minimal_env
from .state import StopRun, atomic_json, fingerprint


SKIP = {".git", ".pixi", "build", "_build", "__pycache__", ".fix-issue", ".venv"}


def source_files(root, *, snapshot=False):
    root = Path(root).resolve(strict=True)
    files = []
    size = 0
    if (root / ".git").exists():
        tracked = subprocess.check_output(["git", "-c", "core.fsmonitor=false", "-C", str(root),
                                           "ls-files", "-z"]).decode().split("\0")
        for name in sorted(filter(None, tracked)):
            path = safe_path(root, name)
            if not path.is_file():
                raise ValueError("tracked package input is missing or not a regular file")
            size += path.stat().st_size
            files.append(Path(name))
            if len(files) > 20000 or size > 100_000_000:
                raise ValueError("package exceeds snapshot size budget")
        return files
    for base, dirs, names in os.walk(root, followlinks=False):
        dirs[:] = sorted(d for d in dirs if snapshot or d not in SKIP)
        for name in dirs + sorted(names):
            path = Path(base) / name
            if path.is_symlink() or getattr(path, "is_junction", lambda: False)():
                raise ValueError(f"package symlinks are not allowed: {path}")
        for name in sorted(names):
            path = Path(base) / name
            if name == ".git":
                continue
            if not path.is_file():
                raise ValueError("package contains a non-regular file")
            size += path.stat().st_size
            relative = path.relative_to(root)
            safe_path(root, relative.as_posix())
            files.append(relative)
            if len(files) > 20000 or size > 100_000_000:
                raise ValueError("package exceeds snapshot size budget")
    return sorted(files)


def source_hash(root, *, snapshot=False):
    result = hashlib.sha256()
    for relative in source_files(root, snapshot=snapshot):
        result.update(relative.as_posix().encode() + b"\0")
        if os.name != "nt":
            result.update(str((Path(root) / relative).stat().st_mode & 0o111).encode() + b"\0")
        with (Path(root) / relative).open("rb") as handle:
            result.update(hashlib.file_digest(handle, "sha256").digest())
    return result.hexdigest()


def safe_path(root, relative):
    if (not isinstance(relative, str) or re.search(r'[<>:"\\|?*\x00-\x1f]', relative)
            or relative.startswith("/")):
        raise ValueError("unsafe portable relative path")
    part = PurePosixPath(relative)
    reserved = {"con", "prn", "aux", "nul", *[f"com{i}" for i in range(1, 10)], *[f"lpt{i}" for i in range(1, 10)]}
    if not relative or part.is_absolute() or any(
            p.casefold() in {"..", ".git", ".pixi"} or p.endswith((".", " "))
            or p.split(".")[0].casefold() in reserved for p in part.parts):
        raise ValueError("unsafe relative path")
    root = Path(root).resolve()
    path = root / relative
    cursor = root
    for piece in part.parts:
        cursor /= piece
        if cursor.is_symlink() or getattr(cursor, "is_junction", lambda: False)():
            raise ValueError("symlinks are not allowed")
    if not path.resolve().is_relative_to(root):
        raise ValueError("path escapes root")
    return path


def validate_action(action, profile="lfortran"):
    if not isinstance(action, dict):
        raise ValueError("action must be an object")
    kind = action.get("type")
    fields = {"read": {"type", "paths"}, "search": {"type", "query"}}
    fields.update({"probe": {"type", "files"}, "package": {"type"}} if profile == "lfortran" else {"checks": {"type"}})
    optional = {"start_line", "line_count"} if kind == "read" else set()
    if kind not in fields or not fields[kind] <= set(action) or set(action) - (fields[kind] | optional):
        raise ValueError("unknown action or unsupported action fields")
    if kind == "read":
        if not isinstance(action["paths"], list) or not 1 <= len(action["paths"]) <= 5:
            raise ValueError("read needs 1 to 5 paths")
        if any(not isinstance(p, str) for p in action["paths"]):
            raise ValueError("read paths must be strings")
        for field, limit, default in (("start_line", 100000, 1), ("line_count", 250, 150)):
            value = action.get(field, default)
            if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= limit:
                raise ValueError("invalid bounded source range")
    elif kind == "search":
        if not isinstance(action["query"], str) or not 3 <= len(action["query"]) <= 200:
            raise ValueError("search needs bounded symptom keywords")
        if ":" in action["query"] or re.search(r"\b(?:OR|AND|NOT)\b", action["query"]):
            raise ValueError("search qualifiers are coordinator-owned")
    elif kind == "probe":
        if not isinstance(action["files"], list) or not 1 <= len(action["files"]) <= 5:
            raise ValueError("probe needs 1 to 5 Fortran files")
        seen = set()
        for item in action["files"]:
            if not isinstance(item, dict) or set(item) != {"path", "content"}:
                raise ValueError("bad probe file")
            name, content = item["path"], item["content"]
            if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]*\.(f90|f|F90)", name):
                raise ValueError("probe filename must be a plain Fortran basename")
            if name.casefold() in seen or not isinstance(content, str) or not 1 <= len(content) <= 50000:
                raise ValueError("duplicate or oversized probe")
            seen.add(name.casefold())
        if sum(len(item["content"]) for item in action["files"]) > 50000:
            raise ValueError("combined probe exceeds size budget")
    return kind


def search_github(query, repository):
    url = "https://api.github.com/search/issues?" + urllib.parse.urlencode({
        "q": "repo:" + repository + " " + query, "per_page": 10, "sort": "updated"})
    request = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json",
                                                  "User-Agent": "local-fortran-duet"})
    with urllib.request.urlopen(request, timeout=20) as response:
        raw = response.read(1_000_001)
    if len(raw) > 1_000_000:
        raise ValueError("GitHub response too large")
    data = json.loads(raw)
    if data.get("incomplete_results"):
        raise ValueError("GitHub search returned incomplete results")
    return {"total": data["total_count"], "query": query,
            "items": [{"url": i["html_url"], "title": i["title"], "state": i["state"],
                       "body": (i.get("body") or "")[:2500]} for i in data["items"]],
            "note": "Only the first 10 results are included; absence is not proof of newness."}


class Actions:
    def __init__(self, config, state):
        self.config, self.state = config, state
        self.profile = config["profile"]
        if self.profile["name"] == "lfortran":
            self.compiler_root = Path(self.profile["compiler_root"]).resolve()
            self.env = self.compiler_root / ".pixi/envs/llvm11"
            self.compiler = self.compiler_root / "build/llvm11/src/bin" / executable_name("lfortran")

    def snapshot(self, package):
        target = self.state.root / "snapshots" / package["name"]
        expected = self.state.data["identity"]["sources"][package["name"]]
        if target.exists():
            if source_hash(target, snapshot=True) != expected:
                raise StopRun("saved package snapshot changed")
            return target
        target.mkdir(parents=True)
        for relative in source_files(package["path"]):
            output = target / relative
            output.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(safe_path(package["path"], relative.as_posix()), output)
        if source_hash(target, snapshot=True) != expected:
            raise StopRun("package changed during snapshot; start a new run")
        return target

    async def execute(self, package, action, attempt, *, repeat=False):
        kind = validate_action(action, self.profile["name"])
        snapshot = self.snapshot(package)
        key = fingerprint({"package": package["name"], "action": action})
        cache = self.state.root / "cache" / (key + ".json")
        if cache.exists() and not repeat:
            return json.loads(cache.read_text(encoding="utf-8"))
        directory = self.state.root / "evidence" / f"{package['name']}-{attempt}"
        if directory.exists():
            completed = directory / "result.json"
            if completed.is_file():
                return json.loads(completed.read_text(encoding="utf-8"))
            raise RuntimeError("interrupted action has no committed result; refusing a blind expensive rerun")
        directory.mkdir(parents=True)
        if kind == "read":
            import itertools
            files = {}
            for name in action["paths"]:
                path = safe_path(snapshot, name)
                if not path.is_file() or path.stat().st_size > 2_000_000:
                    raise ValueError("read target missing or larger than 2MB")
                start = action.get("start_line", 1) - 1
                with path.open(encoding="utf-8", errors="replace") as handle:
                    files[name] = "".join(itertools.islice(handle, start, start + action.get("line_count", 150)))[:6000]
            result = {"files": files}
        elif kind == "search":
            if self.profile["search"] != "public":
                raise ValueError("public issue search is disabled for this profile; no query was sent")
            result = await asyncio.to_thread(search_github, action["query"], self.profile["repository"])
        elif kind == "checks":
            result = await self.checks(package, snapshot, directory)
        else:
            if kind == "package":
                shutil.copytree(snapshot, directory / "source")
            else:
                for item in action["files"]:
                    (directory / item["path"]).write_text(item["content"], encoding="utf-8")
            spec = {**action, "env": str(self.env), "compiler": str(self.compiler),
                    "jobs": self.config["limits"]["jobs"],
                    "memory_mb": self.config["limits"]["memory_mb"],
                    "seconds": self.config["limits"]["action_seconds"], "work": str(directory)}
            result = await self.fortran(spec, directory)
        result["evidence"] = str(directory)
        atomic_json(directory / "result.json", result)
        cache.parent.mkdir(exist_ok=True)
        atomic_json(cache, result)
        self.state.event("action_completed", package=package["name"], action=kind, evidence=str(directory))
        return result

    async def checks(self, task, snapshot, directory):
        from .profiles import resolve_command
        source = directory / "source"
        shutil.copytree(snapshot, source)
        home = directory / "home"
        home.mkdir()
        env = minimal_env()
        env.update({"HOME": str(home), "USERPROFILE": str(home), "TMP": str(home), "TEMP": str(home),
                    "TMPDIR": str(home), "TZ": "UTC", "OMP_NUM_THREADS": str(self.config["limits"]["jobs"])})
        records = []
        for check in task["checks"]:
            argv = resolve_command([a.replace("{source}", str(source)).replace("{workspace}", str(directory))
                                    for a in check["argv"]])
            result = await run_process(argv, source, directory / check["name"],
                                       self.config["limits"]["action_seconds"], env=env,
                                       memory_mb=self.config["limits"]["memory_mb"])
            result["name"] = check["name"]
            result["passed"] = result["exit"] == 0 and check.get("stdout_contains", "") in result["stdout"]
            for field in ("stdout", "stderr"):
                value = result[field]
                result[field] = value[:2000] + ("\n[...]\n" + value[-2000:] if len(value) > 4000 else value[2000:])
            records.append(result)
        return {"records": records}

    async def fortran(self, spec, directory):
        if self.profile["execution"] == "trusted-host":
            env_python = self.env / ("python.exe" if os.name == "nt" else "bin/python")
            argv = ["pixi", "run", "--manifest-path", str(self.compiler_root / "pixi.toml"), "-e", "llvm11",
                    str(env_python), "-I", str(Path(__file__).with_name("guest.py")), json.dumps(spec)]
        else:
            if os.name != "posix" or not shutil.which("bwrap"):
                raise RuntimeError("bubblewrap isolation unavailable; choose trusted-host explicitly for trusted code only")
            argv = ["pixi", "run", "--manifest-path", str(self.compiler_root / "pixi.toml"),
                    "-e", "llvm11", "/usr/bin/bwrap", "--unshare-all", "--die-with-parent",
                    "--new-session", "--clearenv"]
            for path in ("/usr", "/bin", "/lib", "/lib64"):
                if Path(path).exists():
                    argv += ["--ro-bind", path, path]
            argv += ["--tmpfs", "/home", "--dir", "/home/runner"]
            for path in (self.env, self.compiler_root / "build/llvm11"):
                argv += ["--ro-bind", str(path), str(path)]
            guest = Path(__file__).with_name("guest.py").resolve()
            spec = {**spec, "work": "/work"}
            argv += ["--ro-bind", str(guest), "/driver.py", "--bind", str(directory), "/work",
                     "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
                     "--setenv", "HOME", "/home/runner",
                     "--setenv", "PATH", str(self.env / "bin") + ":/usr/bin:/bin",
                     "--setenv", "LD_LIBRARY_PATH", str(self.env / "lib") + ":" + str(self.compiler_root / "build/llvm11/src/runtime"),
                     "--setenv", "TZ", "UTC", "--setenv", "LC_ALL", "C",
                     "--setenv", "OMP_NUM_THREADS", str(spec["jobs"]), "--chdir", "/work",
                     str(self.env / "bin/python"), "-I", "/driver.py", json.dumps(spec)]
        from .profiles import resolve_command
        argv = resolve_command(argv)
        env = minimal_env()
        if "HOME" in os.environ:
            env["HOME"] = os.environ["HOME"]
        if os.name == "nt":
            for key in ("USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP"):
                if key in os.environ:
                    env[key] = os.environ[key]
        raw = await run_process(argv, self.compiler_root, directory / "sandbox", spec["seconds"], env=env,
                                memory_mb=self.config["limits"]["memory_mb"])
        if raw["exit"]:
            raise RuntimeError(f"execution failed: {raw['stderr'][-1500:]}")
        return json.loads(raw["stdout"])


def package_passed(results):
    for result in reversed(results):
        if result.get("execution_failed"):
            return False
        records = {r["name"]: r for r in result.get("records", [])}
        if not any(name.endswith(("_configure", "_build", "_test", "_identity")) for name in records):
            continue
        expected = [mode + "_" + phase for mode in ("reference", "normal")
                    for phase in ("configure", "build", "test")]
        return all(name in records and records[name]["exit"] == 0 for name in expected)
    return False


def differential(result):
    records = {r["name"]: r for r in result.get("records", [])}
    if any(name not in records or records[name]["exit"] != 0
           for name in ("reference_compile", "reference_run")):
        return False
    for mode in ("normal", "fast", "f23"):
        compile_record, run = records.get(mode + "_compile"), records.get(mode + "_run")
        if compile_record and (compile_record["exit"] != 0 or (run and (
                run["exit"] != 0 or run["stdout_sha256"] != records["reference_run"]["stdout_sha256"]))):
            return True
    return False

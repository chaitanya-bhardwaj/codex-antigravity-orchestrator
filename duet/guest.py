"""Trusted driver executed inside the networkless package sandbox."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


def main():
    spec = json.loads(sys.argv[1])
    work = Path(spec["work"])
    if os.name != "nt":
        import resource
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_FSIZE, (128 * 1024 * 1024,) * 2)
        resource.setrlimit(resource.RLIMIT_AS, (spec["memory_mb"] * 1024 * 1024,) * 2)
        resource.setrlimit(resource.RLIMIT_CPU, (spec["seconds"],) * 2)
    home = work / "empty-home"
    home.mkdir(exist_ok=True)
    allowed = {"PATH", "LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH", "SystemRoot", "SYSTEMROOT", "WINDIR",
               "COMSPEC", "PATHEXT", "INCLUDE", "LIB", "LIBPATH"}
    env = {k: v for k, v in os.environ.items() if k in allowed}
    env.update({"HOME": str(home), "USERPROFILE": str(home), "TMP": str(home), "TEMP": str(home),
                "TMPDIR": str(home), "TZ": "UTC", "LC_ALL": "C", "OMP_NUM_THREADS": str(spec["jobs"])})
    records = []

    def command(name, argv, directory=None):
        with (work / (name + ".out")).open("wb") as out, (work / (name + ".err")).open("wb") as err:
            proc = subprocess.run(argv, cwd=directory or work, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=err)
        record = {"name": name, "exit": proc.returncode, "argv": argv}
        for suffix, field in (("out", "stdout"), ("err", "stderr")):
            path = work / f"{name}.{suffix}"
            with path.open("rb") as handle:
                digest = hashlib.file_digest(handle, "sha256").hexdigest()
            with path.open("rb") as handle:
                start = handle.read(4000)
                if path.stat().st_size > 8000:
                    handle.seek(-4000, 2)
                tail = handle.read(4000)
            record[field] = (start + (b"\n[... log truncated ...]\n" if path.stat().st_size > 8000 else b"") + tail).decode("utf-8", "replace")
            record[field + "_sha256"] = digest
        records.append(record)
        return proc.returncode

    env_root = Path(spec["env"])
    bin_root = env_root / ("Library/bin" if os.name == "nt" else "bin")
    extension = ".exe" if os.name == "nt" else ""
    reference = str(bin_root / ("gfortran" + extension))
    compiler = spec["compiler"]
    for name, executable in (("reference_identity", reference), ("compiler_identity", compiler)):
        if command(name, [executable, "--version"]):
            print(json.dumps({"records": records}))
            return
    if spec["type"] == "probe":
        inputs = [item["path"] for item in spec["files"]]
        for mode, executable, flags in (
                ("reference", reference, ["-fcheck=all"]),
                ("normal", compiler, ["--verify-all-passes"]),
                ("fast", compiler, ["--verify-all-passes", "--fast"]),
                ("f23", compiler, ["--verify-all-passes", "--std=f23"])):
            directory = work / mode
            directory.mkdir()
            for name in inputs:
                shutil.copy2(work / name, directory / name)
            output = str(directory / (mode + ".exe"))
            if command(mode + "_compile", [executable, *flags, *inputs, "-o", output], directory) == 0:
                command(mode + "_run", [output], directory)
    elif spec["type"] == "package":
        for mode, executable in (("reference", reference), ("normal", compiler)):
            source = work / ("source-" + mode)
            shutil.copytree(work / "source", source)
            build = str(work / ("build-" + mode))
            cmake = str(bin_root / ("cmake" + extension))
            configure = [cmake, "-S", str(source), "-B", build,
                         "-DCMAKE_BUILD_TYPE=Debug", "-DBUILD_TESTING=ON", "-DBUILD_TESTS=ON",
                         "-DCMAKE_Fortran_COMPILER=" + executable, "-DCMAKE_Fortran_MODDIR_FLAG=-J "]
            if os.name == "nt":
                configure += ["-G", "Ninja"]
            if command(mode + "_configure", configure):
                continue
            if command(mode + "_build", [cmake, "--build", build,
                                         "--parallel", str(spec["jobs"])]):
                continue
            command(mode + "_test", [str(bin_root / ("ctest" + extension)), "--test-dir", build,
                                     "--output-on-failure", "--no-tests=error", "-j", str(spec["jobs"])])
    print(json.dumps({"records": records}))


if __name__ == "__main__":
    main()

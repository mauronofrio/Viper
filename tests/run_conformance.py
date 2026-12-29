#!/usr/bin/env python3
"""Runs every tests/cases/*.py with CPython and with Viper and compares output and exit code.

Usage: python tests/run_conformance.py [name-filter ...]
"""
import concurrent.futures
import difflib
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path[:0] = [str(HERE.parent), str(HERE / "net")]
import build  # noqa: E402
import server  # noqa: E402

ENV = dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1", VIPER_JOBS="2")
PARALLEL = max(1, (os.cpu_count() or 2) // (1 if os.environ.get("GITHUB_ACTIONS") else 4))      # programs at a time, two compilers each: half of the machine


def step_aside():
    """Low priority, inherited by every process started from here: the machine stays usable."""
    if sys.platform == "win32":
        import ctypes
        k = ctypes.WinDLL("kernel32")
        k.GetCurrentProcess.restype = ctypes.c_void_p
        k.SetPriorityClass(ctypes.c_void_p(k.GetCurrentProcess()), 0x4000)
    else:
        os.nice(10)


def execute(cmd, cwd):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=cwd, env=ENV,
                       timeout=60, input="")
    return r.returncode, r.stdout, r.stderr


def check(case, tmp):
    exe = Path(tmp) / (case.stem + ".exe")
    b = subprocess.run([sys.executable, HERE.parent / "viper.py", case, "-o", exe], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=ENV)
    if b.returncode:
        return "build failed\n" + b.stderr[:3000]
    dirs = [Path(tmp) / f"{case.stem}_{x}" for x in ("py", "cpp")]
    for d in dirs:
        d.mkdir()
    try:
        want = execute([sys.executable, str(case)], dirs[0])
        got = execute([str(exe)], dirs[1])
    except subprocess.TimeoutExpired as e:
        return f"timeout: {Path(e.cmd[0]).name}\n{(e.stdout or b'')[-600:].decode(errors='replace')}\n{(e.stderr or b'')[-600:].decode(errors='replace')}"
    if want[:2] == got[:2]:
        return None
    diff = difflib.unified_diff(want[1].splitlines(), got[1].splitlines(), "cpython", "viper", lineterm="", n=0)
    return "\n".join(list(diff)[:30]) + f"\nexit code: cpython {want[0]}, viper {got[0]}\n{got[2][-600:]}"


def main():
    step_aside()
    cases = [c for c in sorted((HERE / "cases").glob("*.py")) if not sys.argv[1:] or any(a in c.stem for a in sys.argv[1:])]
    if any(c.stem.startswith("net_") for c in cases):
        ENV.update(server.start())
    build.runtime_object(build.find_compiler())
    failed, problems = 0, []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp, \
            concurrent.futures.ThreadPoolExecutor(PARALLEL) as pool:
        for case, problem in zip(cases, pool.map(lambda c: check(c, tmp), cases)):
            print(f"  {'FAIL' if problem else 'PASS'}  {case.stem}")
            if problem:
                failed += 1
                print("        " + problem.replace("\n", "\n        "))
                problems.append(f"{case.stem}: {problem.strip()}")
    if os.environ.get("GITHUB_ACTIONS") and problems:      # can be read without signing in: ten at most, of 4 KB each
        causes = {}
        for p in problems:                                 # the same error of the compiler or the linker only once
            name, _, text = p.partition(": ")
            errors = [re.sub(r"\S*[/\\](?=[\w.-]+:)|(?<=[_-])[0-9a-f]{12,20}(?=\.)|(?<=:)\d+:\d+: |\(\.text\+\w+\): ", "", x.split("ld.exe: ")[-1]) for x in text.splitlines() if re.search(r"error:|undefined reference|multiple definition", x)] if text.startswith("build failed") else []
            causes.setdefault("\n".join(errors[:3])[:900] or text[:900], []).append(name)
        text = "\n".join(f"== {', '.join(names)}\n{cause}" for cause, names in causes.items())[:34000]
        for i in range(0, len(text), 3800):
            print("::error title=failed::" + text[i:i + 3800].replace("%", "%25").replace("\r", "").replace("\n", "%0A"))
    print(f"\n{len(cases) - failed} passed, {failed} failed, {len(cases)} total")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

"""Compare Viper with CPython, Nuitka and hand-written C++, Go and JavaScript: python benchmarks/run.py

Tools that are not installed are skipped. Every program must print the same as CPython. Times are the best of 10
runs of the whole process, start-up included.
"""
import ctypes
import platform
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXE = ".exe" if sys.platform == "win32" else ""


def nuitka():
    return subprocess.run([sys.executable, "-m", "nuitka", "--version"], capture_output=True).returncode == 0


def build(tool, src, out):
    """Command that runs `src` (path without suffix) with `tool`, after compiling it if needed."""
    exe = out / f"{src.name}_{tool}{EXE}"
    command = {
        "CPython": None,
        "Node.js": None,
        "Viper": [sys.executable, HERE.parent / "viper.py", f"{src}.py", "-o", exe],
        "Nuitka": [sys.executable, "-m", "nuitka", "--standalone", "--assume-yes-for-downloads",
                   f"--output-dir={out}", f"--output-filename={exe.name}", f"{src}.py"],
        "C++": ["g++", "-O2", "-static", f"{src}.cpp", "-o", exe],
        "Go": ["go", "build", "-o", exe, f"{src}.go"],
    }[tool]
    if command is None:         # in a virtual environment sys.executable only launches the real interpreter
        return [sys._base_executable, f"{src}.py"] if tool == "CPython" else ["node", f"{src}.js"]
    r = subprocess.run(command, capture_output=True, text=True, errors="replace")
    if r.returncode:
        sys.exit(f"{tool}: build of {src.name} failed\n{r.stdout[-1500:]}{r.stderr[-1500:]}")
    return [out / f"{src.name}.dist" / exe.name] if tool == "Nuitka" else [exe]


def full_speed(process):
    """Windows may run background processes at a low clock speed: ask it not to, for every tool alike."""
    if sys.platform == "win32":
        state = (ctypes.c_ulong * 3)(1, 1, 0)       # PROCESS_POWER_THROTTLING_STATE: never throttle execution speed
        ctypes.windll.kernel32.SetProcessInformation(ctypes.c_void_p(int(process._handle)), 4, state, ctypes.sizeof(state))


def measure(command):
    best, text = 1e9, ""
    for _ in range(10):
        t = time.perf_counter()
        p = subprocess.Popen(command, stdout=subprocess.PIPE, text=True)
        full_speed(p)
        text = p.communicate()[0]
        best = min(best, time.perf_counter() - t)
        if p.returncode:
            sys.exit(f"{command[0]}: exit code {p.returncode}")
    return best, text.strip()


def main():
    tools = ["CPython", "Viper"] + ["Nuitka"] * nuitka()
    tools += [n for n, c in (("Node.js", "node"), ("Go", "go"), ("C++", "g++")) if shutil.which(c)]
    print(f"Python {platform.python_version()}, {platform.system()} {platform.release()}\n")
    print("| Program | " + " | ".join(tools) + " |\n|---|" + "---:|" * len(tools))
    with tempfile.TemporaryDirectory() as tmp:
        for name in ("fib", "loops", "nbody", "words"):
            row, expected = [], None
            for tool in tools:
                seconds, text = measure(build(tool, HERE / name / name, Path(tmp)))
                expected = expected or text
                row.append(f"{seconds:.2f} s" + ("" if text == expected else " (WRONG OUTPUT)"))
            print(f"| {name} | " + " | ".join(row) + " |", flush=True)


if __name__ == "__main__":
    main()

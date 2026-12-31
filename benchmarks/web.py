"""Flask, Django and FastAPI, compiled by Viper and in CPython: python benchmarks/web.py [folder with the packages] [names] [--train]

Requests per second without network (the test client of each framework; FastAPI is called as a server does) and through a server (waitress with 8 threads; FastAPI: uvicorn) with 8 clients,
each a process with one connection; time of a whole run that answers one request of each kind; memory after 12000 requests to the server. Best of 3 runs. Both must send the same pages.
--train builds each program for what its first measurement does.
"""
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from run import EXE, full_speed

HERE = Path(__file__).resolve().parent
PATHS = "/page", "/json/20?q=a"


def get(port, path):
    with socket.create_connection(("127.0.0.1", port), timeout=20) as s:
        s.sendall(f"GET {path} HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n".encode())
        parts = []
        while part := s.recv(65536):
            parts.append(part)
    head, _, body = b"".join(parts).partition(b"\r\n\r\n")
    if b" 200 " not in head.split(b"\r\n")[0]:
        raise RuntimeError(head.decode(errors="replace"))
    return body


def memory(pid):
    """Private megabytes (Windows), resident ones elsewhere."""
    if sys.platform == "win32":
        r = subprocess.run(["powershell", "-NoProfile", "-Command", f"(Get-Process -Id {pid}).PrivateMemorySize64"], capture_output=True, text=True)
        return int(r.stdout) / 1e6
    return int(Path(f"/proc/{pid}/statm").read_text().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 1e6


def calls(command, env, n=1000):
    p = subprocess.Popen([*command, "calls", str(n)], stdout=subprocess.PIPE, text=True, env=env)
    full_speed(p)
    lines = [x.split() for x in p.communicate()[0].splitlines()]
    if p.returncode or len(lines) != 2:
        sys.exit(f"{command}: exit code {p.returncode}")
    return [float(x[2]) for x in lines]


def start(command, env):
    t = time.perf_counter()
    calls(command, env, 0)
    return time.perf_counter() - t


def serve(command, env):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    t = time.perf_counter()
    p = subprocess.Popen([*command, "serve", str(port)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)
    try:
        full_speed(p)
        while True:
            try:
                bodies = [get(port, PATHS[0])]
                break
            except OSError:
                if p.poll() is not None or time.perf_counter() - t > 60:
                    sys.exit(f"{command}: the server does not start")
                time.sleep(0.005)
        out = []
        bodies.append(get(port, PATHS[1]))
        for path in PATHS:
            clients = [subprocess.Popen([sys._base_executable, HERE / "web" / "client.py", str(port), path, "750"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) for _ in range(8)]
            for c in clients:
                c.stdout.readline()
            t = time.perf_counter()
            for c in clients:
                c.stdin.write("go\n")
                c.stdin.flush()
            if any([c.wait() for c in clients]):
                sys.exit(f"{command}: a client failed")
            out.append(6000 / (time.perf_counter() - t))
        return bodies, [*out, memory(p.pid)]
    finally:
        p.kill()
        p.wait()


def main():
    args = [a for a in sys.argv[1:] if a != "--train"]
    train = ["--train", "calls 300"] if len(args) < len(sys.argv) - 1 else []
    folder = args[0] if args else None
    names = args[1:] or ("flask", "django", "fastapi")
    env = dict(os.environ, PYTHONPATH=os.path.abspath(folder)) if folder else None
    print("| | page, calls/s | JSON, calls/s | page, HTTP/s | JSON, HTTP/s | start | memory | size |\n|---|" + "---:|" * 7)
    with tempfile.TemporaryDirectory() as tmp:
        for name in names:
            src, exe, pages = HERE / "web" / f"{name}_app.py", Path(tmp) / f"{name}{EXE}", []
            subprocess.run([sys.executable, HERE.parent / "viper.py", src, "-o", exe, *(["-I", folder] if folder else []), *train], check=True, capture_output=True)
            for tool, command in (("CPython", [sys._base_executable, src]), ("Viper", [exe])):
                a = [max(x) for x in zip(*(calls(command, env) for _ in range(3)))]
                runs = [serve(command, env) for _ in range(3)]
                pages.append(runs[0][0])
                page, data, mb = zip(*(x[1] for x in runs))
                size = f"{exe.stat().st_size / 1e6:.0f} MB" if tool == "Viper" else ""
                print(f"| {name}, {tool} | {a[0]:.0f} | {a[1]:.0f} | {max(page):.0f} | {max(data):.0f} | {min(start(command, env) for _ in range(5)):.2f} s | {min(mb):.0f} MB | {size} |", flush=True)
            if pages[0] != pages[1]:
                sys.exit(f"{name}: the pages are different")


if __name__ == "__main__":
    main()

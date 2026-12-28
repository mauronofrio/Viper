"""Ctrl+C on a compiled program does what it does on CPython: KeyboardInterrupt, finally blocks, exit status."""
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROGRAM = '''
import asyncio, sys, threading, time
def fib(n): return n if n < 2 else fib(n - 1) + fib(n - 2)
def loop():
    n = 0
    while True: n += 1
async def napping():
    try: await asyncio.sleep(20)
    finally: print("cancelled")
def join():
    t = threading.Thread(target=time.sleep, args=(20,), daemon=True); t.start(); t.join(15)
what = {"rec": lambda: fib(60), "loop": loop, "sleep": lambda: time.sleep(20), "input": input, "join": join,
        "asyncio": lambda: asyncio.run(napping()), "uncaught": loop}[sys.argv[1]]
print("ready", flush=True)
if sys.argv[1] == "uncaught": what()
try: what()
except KeyboardInterrupt: print("interrupted")
finally: print("finally")
'''
# Runs in a console of its own, since Ctrl+C reaches everybody there.
SENDER = '''
import os, signal, subprocess, sys, time
signal.signal(signal.SIGINT, lambda *a: None)
if os.name == 'nt':
    import ctypes; ctypes.windll.kernel32.SetConsoleCtrlHandler(None, False)          # Ctrl+C may be off in the shell that started the tests
p = subprocess.Popen(sys.argv[1:], stdin=open("CONIN$") if os.name == "nt" else subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
first = p.stdout.readline(); time.sleep(0.5); start = time.time()
os.kill(0, signal.CTRL_C_EVENT) if os.name == "nt" else p.send_signal(signal.SIGINT)
try: out, err = p.communicate(timeout=30)
except subprocess.TimeoutExpired: p.kill(); out, err = p.communicate(); out += b' HANGS'
print((first + out).split(), err.split()[-1:], p.returncode, time.time() - start < 5)
'''


class CtrlC(unittest.TestCase):
    def test_like_cpython(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            d = Path(d)
            (d / "a.py").write_text(PROGRAM)
            subprocess.run([sys.executable, ROOT / "viper.py", d / "a.py", "-o", d / "a.exe"], check=True, capture_output=True)
            flags = subprocess.CREATE_NEW_CONSOLE if os.name == "nt" else 0
            hide = None
            if os.name == "nt":
                hide = subprocess.STARTUPINFO(dwFlags=subprocess.STARTF_USESHOWWINDOW, wShowWindow=0)

            def run(*cmd):
                # stdin stays the new console; the answer comes back in a file
                helper = "import sys; sys.stdout = open(sys.argv.pop(1), 'w')\n" + SENDER
                out = d / "out.txt"
                subprocess.run([sys.executable, "-c", helper, out, *cmd], creationflags=flags, startupinfo=hide, timeout=60)
                return out.read_text()
            for what in sys.argv[1:] or ("rec", "loop", "sleep", "join", "asyncio", "uncaught"):
                with self.subTest(what):
                    ours, theirs = run(d / "a.exe", what), run(sys.executable, d / "a.py", what)

                    self.assertIn("Interrupt" if what == "uncaught" else "interrupted", ours)
                    self.assertIn("True", ours)
                    if what != "join":              # CPython waits for the thread on Windows
                        self.assertEqual(ours, theirs)


if __name__ == "__main__":
    unittest.main()

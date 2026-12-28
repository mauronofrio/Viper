# The usual way for a program to start itself again: [sys.executable, sys.argv[0], ...]. Compiled, both are the same file.
import os, subprocess, sys, tempfile, time
step = sys.argv[1:]
if not step:
    r = subprocess.run([sys.executable, *sys.argv, "a", "b c"], capture_output=True, text=True); print(r.stdout, r.stderr, r.returncode)
    r = subprocess.run([sys.executable, os.path.abspath(sys.argv[0]), "a"], capture_output=True, text=True); print(r.stdout, r.returncode, len(r.args))
    out = os.path.join(tempfile.mkdtemp(), "o")              # on Windows the standard output of a program started by execv may get lost
    subprocess.run((sys.executable, sys.argv[0], "exec", out)); end = time.time() + 20
    while not os.path.exists(out) and time.time() < end: time.sleep(0.05)
    time.sleep(0.2); print(open(out).read()); os.remove(out); os.rmdir(os.path.dirname(out))
    print(os.spawnv(os.P_WAIT, sys.executable, [sys.executable, sys.argv[0], "code"]))
    print(os.spawnl(os.P_WAIT, sys.executable, sys.executable, sys.argv[0], "code"))
    for bad in (lambda: os.execv("no such program", ["x"]), lambda: os.execv(sys.executable, []), lambda: os.execv(sys.executable, [""])):
        try: bad()
        except (OSError, ValueError) as e: print(type(e).__name__, e)
elif step[0] == "exec": os.execv(sys.executable, [sys.executable, sys.argv[0], "env", step[1]])
elif step[0] == "env": os.environ["VIPER_X"] = "1"; os.execv(sys.executable, [sys.executable, sys.argv[0], "last", step[1]])     # not execve: it crashes CPython on Windows
elif step[0] == "last":
    with open(step[1], "w") as f: print(step[:1], os.environ.get("VIPER_X"), file=f)
elif step[0] == "code": sys.exit(7)
else: print(step, os.environ.get("VIPER_X"))

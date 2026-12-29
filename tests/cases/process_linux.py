# What os and subprocess offer only on Linux.
import asyncio, os, re, shutil, signal, subprocess, sys, time
if sys.platform == "win32":
    print("only Linux"); raise SystemExit


def show(name, f, *a, **k):
    try: r = f(*a, **k)
    except Exception as e: r = type(e).__name__, str(e)
    print(name, re.sub(r"after [\d.]+", "after", str(r)))


r = subprocess.run(["sh", "-c", "echo $0 $1; echo err >&2; exit 3", "a b", "c"], capture_output=True, text=True); print(r)
p = subprocess.Popen(["sleep", "30"]); print(p.poll(), os.getpgid(p.pid) == os.getpgrp()); p.terminate(); print(p.wait(), p)
p = subprocess.Popen(["sleep", "30"], start_new_session=True); print(os.getsid(p.pid) == p.pid, os.getpgid(p.pid) == p.pid); os.killpg(p.pid, signal.SIGKILL); print(p.wait())
p = subprocess.Popen(["sleep", "30"], process_group=0); print(os.getpgid(p.pid) == p.pid); p.kill(); print(p.wait())
show("missing", subprocess.run, ["no-such-program"]); show("missing path", subprocess.run, ["/no/such"]); show("no folder", subprocess.run, ["true"], cwd="/no/such"); show("folder", subprocess.run, ["/tmp"]); show("nul", subprocess.run, ["a\0b"])
show("check", subprocess.run, ["false"], check=True); show("signal", subprocess.run, "kill -9 $$", shell=True, check=True); show("timeout", subprocess.run, ["sleep", "5"], timeout=0.2)
print(subprocess.run("echo $X; pwd; umask", shell=True, env={"X": "è"}, cwd="/", umask=0o27, capture_output=True, text=True).stdout)
os.environ["VIPER_Y"] = "changed"; print(subprocess.check_output("echo $VIPER_Y", shell=True)); print(subprocess.getstatusoutput("echo x; exit 4"))
print(subprocess.run(["sh", "-c", "cat"], input=b"x" * 300000, capture_output=True).stdout.count(b"x"))
a, b = os.pipe(); q = subprocess.Popen(["sh", "-c", f"echo kept >&{b}"], pass_fds=(b,)); os.close(b); print(q.wait(), os.read(a, 100)); os.close(a)
a, b = os.pipe(); os.set_inheritable(b, True); q = subprocess.run(["sh", "-c", f"echo lost >&{b}"], capture_output=True); print(q.returncode != 0); os.close(a); os.close(b)
def before(): os.write(1, b"before\n")
def broken(): raise ValueError("x")
sys.stdout.flush(); print(subprocess.run(["echo", "after"], preexec_fn=before, stdout=subprocess.PIPE).stdout); show("preexec", subprocess.run, ["true"], preexec_fn=broken)
one = subprocess.Popen(["echo", "piped"], stdout=subprocess.PIPE); two = subprocess.Popen(["tr", "a-z", "A-Z"], stdin=one.stdout, stdout=subprocess.PIPE); one.stdout.close(); print(two.communicate(), one.wait())
q = subprocess.Popen(["sh", "-c", "exit 5"]); pid, st = os.waitpid(q.pid, 0); print(pid == q.pid, st, os.WIFEXITED(st), os.WEXITSTATUS(st), os.WIFSIGNALED(st), os.waitstatus_to_exitcode(st)); show("no child", os.waitpid, -1, 0); print(q.wait())
q = subprocess.Popen(["sleep", "9"]); print(os.waitpid(q.pid, os.WNOHANG)); os.kill(q.pid, signal.SIGSTOP if hasattr(signal, "SIGSTOP") else 19); st = os.waitpid(q.pid, os.WUNTRACED)[1]; print(os.WIFSTOPPED(st), os.WSTOPSIG(st)); show("stopped", os.waitstatus_to_exitcode, st); q.kill(); print(q.wait())
f = os.popen("echo popen; exit 2"); print(f.read(), f.close(), os.system("exit 3"))
u = os.uname(); print(u.sysname, u[0], len(u), type(u).__name__, os.getuid() == os.geteuid(), os.getgid() == os.getegid())
s = os.statvfs("/"); print(len(s), s.f_bsize > 0, s.f_blocks >= s.f_bfree, s.f_namemax); show("statvfs", os.statvfs, "/no/such"); print(shutil.disk_usage("/")._fields)
sys.stdout.flush(); fast = subprocess.run(["yes"], stdout=subprocess.PIPE, timeout=None) if False else subprocess.run("yes | head -1", shell=True, capture_output=True); print(fast)
r, w = os.pipe(); print(os.get_blocking(r)); os.set_blocking(r, False); print(os.get_blocking(r)); show("would block", os.read, r, 5); os.close(r); os.close(w)
print(os.sysconf("SC_PAGE_SIZE") >= 4096, os.sysconf("SC_NPROCESSORS_ONLN") > 0); show("sysconf", os.sysconf, "SC_NOTHING")
for s in signal.Signals: print(s.name, s.value, signal.strsignal(s))
print(signal.strsignal(40), signal.strsignal(33), len(signal.valid_signals()), signal.getsignal(signal.SIGPIPE))
def rang(n, f): raise TimeoutError("alarm")
signal.signal(signal.SIGALRM, rang); print(signal.alarm(1)); show("alarm", time.sleep, 9)
async def served():
    loop = asyncio.get_running_loop(); got = asyncio.Event(); loop.add_signal_handler(signal.SIGUSR1, got.set); os.kill(os.getpid(), signal.SIGUSR1); await asyncio.wait_for(got.wait(), 5); print(loop.remove_signal_handler(signal.SIGUSR1))
    p = await asyncio.create_subprocess_exec("cat", stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE); print(len((await p.communicate(b"y" * 200000))[0]), p.returncode)
asyncio.run(served())

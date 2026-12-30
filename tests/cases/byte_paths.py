import os, shutil, tarfile, tempfile, sys
def t(n, f, *a, **k):
    try: print(n, repr(f(*a, **k)).replace(os.path.basename(d), "D")[-70:])
    except BaseException as e: print(n, type(e).__name__, str(e).replace(os.path.basename(d), "D").replace(os.path.dirname(d), "")[:120], type(getattr(e, "filename", None)).__name__)
d = tempfile.mkdtemp(); b = os.fsencode(d)
for m in ("pwd", "grp", "fcntl", "resource", "termios", "syslog"):
    try: __import__(m); print(m, "there")
    except ImportError as e: print(m, e)
try: import pwd
except ImportError: pwd = None
print(pwd is None)
f = os.path.join(d, "f.txt"); open(f, "w").write("hi")
os.mkdir(os.path.join(d, "s")); open(os.path.join(d, "s", "g.txt"), "w").write("yo")
with tarfile.open(os.path.join(d, "a.tar"), "w") as z: z.add(f, "f.txt"); z.add(os.path.join(d, "s"), "s")
with tarfile.open(os.path.join(d, "a.tar")) as z: print(z.getnames())
bj = os.path.join
t(1, os.listdir, b); t(2, os.mkdir, bj(b, b"n")); t(3, os.path.isdir, bj(b, b"n")); t(4, os.stat, bj(b, b"zz")); t(5, os.rmdir, bj(b, b"zz")); t(6, os.mkdir, bj(b, b"n")); t(7, os.rename, bj(b, b"zz"), bj(b, b"y")); t(8, lambda: open(bj(b, b"zz"))); t(9, lambda: open(bj(b, b"f.txt")).read())
t(10, lambda: sorted(e.name for e in os.scandir(b))); t(11, lambda: [type(e.path).__name__ for e in os.scandir(b)][:1]); t(12, lambda: sorted((type(r).__name__, sorted(ds), sorted(fs)) for r, ds, fs in os.walk(b))); t(13, shutil.copytree, bj(b, b"s"), bj(b, b"s2")); t(14, shutil.rmtree, bj(b, b"s2")); t(15, shutil.rmtree, bj(b, b"zz")); t(16, os.path.exists, bj(b, b"s2"))
t(17, os.chdir, b); t(18, lambda: os.getcwdb() == os.path.realpath(b)); t(19, os.path.abspath, b"x"); t(20, os.chdir, b"nope"); t(21, os.remove, b"nope"); t(22, os.listdir, b"nope"); t(23, os.utime, b"nope"); t(24, os.truncate, b"nope", 0); t(25, os.path.getsize, b"f.txt"); t(26, os.path.realpath, b"."); t(27, shutil.copy, b"f.txt", b"h.txt"); t(28, shutil.move, b"h.txt", b"i.txt"); t(29, os.access, b"i.txt", 0); t(30, os.chmod, b"nope", 0); t(31, os.replace, b"nope", b"x"); t(32, os.link, b"nope", b"x")
exe = b"prog.exe" if os.name == "nt" else b"prog"; open(exe, "w").close(); os.chmod(exe, 0o755)
t(38, shutil.which, b"prog", path=b); t(39, shutil.which, "prog", path=d); t(40, shutil.which, bj(b, exe)); t(41, shutil.which, b"prog", path=b""); t(42, shutil.which, "nothing", path=d); t(43, shutil.which, "prog"); t(44, shutil.which, ".\\prog")
t(45, shutil.disk_usage, "nothing/x"); t(46, lambda: shutil.disk_usage(b".").total > 0)
os.chdir(os.path.dirname(d)); shutil.rmtree(d)

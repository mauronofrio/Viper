import os
import shutil
import stat
import tempfile

d = tempfile.mkdtemp()
n = os.path.join(d, "f")
open(n, "w").close()
os.utime(n, (1000000000, 1100000000.5))
s = os.stat(n)
print(s.st_atime, s.st_mtime, s.st_mtime_ns, s[7], s[8], len(s), s.st_size, stat.S_ISREG(s.st_mode), oct(s.st_mode))
os.utime(n, ns=(1_200_000_000_123_456_700, 1_300_000_000_765_432_100))
s = os.stat(n)
print(s.st_atime_ns, s.st_mtime_ns)
os.utime(d, (5e8, 6e8))
print(os.path.getmtime(d), os.path.getatime(d), os.stat(d).st_mtime_ns)
for bad in ((n, (1,)), (n, 5), (n, (1, 2, 3)), (n, ("a", 1))):
    try:
        os.utime(*bad)
    except TypeError as e:
        print(e)
try:
    os.utime(n, (1, 2), ns=(1, 2))
except ValueError as e:
    print(e)
try:
    os.utime(n + "x")
except FileNotFoundError as e:
    print("missing", e.filename == n + "x")
os.utime(n)
print(abs(os.stat(n).st_mtime - __import__("time").time()) < 5)
os.chmod(n, stat.S_IREAD)
print(oct(os.stat(n).st_mode), os.access(n, os.W_OK), stat.filemode(os.stat(n).st_mode))
try:
    open(n, "w")
except PermissionError as e:
    print(e.errno, e.filename == n)
os.chmod(n, stat.S_IWRITE | stat.S_IREAD)
os.makedirs(os.path.join(d, "a", "b"))
os.makedirs(os.path.join(d, "c"))
open(os.path.join(d, "a", "x"), "w").close()
rel = lambda p: os.path.relpath(p, d).replace("\\", "/")
print([(rel(t), sorted(a), sorted(b)) for t, a, b in os.walk(d)])
print([rel(t) for t, a, b in os.walk(d, topdown=False)])
seen = []
for t, a, b in os.walk(d):
    a[:] = [x for x in a if x != "a"]
    seen.append(rel(t))
print(seen, list(os.walk("nowhere")))
os.walk("nowhere", onerror=lambda e: print(type(e).__name__)).__next__ and list(os.walk("nowhere", onerror=lambda e: print(type(e).__name__)))
s = os.stat(d)
print(stat.S_ISDIR(s.st_mode), s.st_nlink >= 1, s.st_ino > 0, s.st_dev > 0, type(s).__name__, repr(s)[:22], s.st_uid, s.st_ctime > 0)
print(sorted((e.name, e.is_dir(), e.is_file(), e.stat().st_size) for e in os.scandir(d)), os.path.samefile(d, os.path.join(d, "a", "..")))
print(os.stat_result(range(10)).st_mtime, os.stat_result(range(10)) == tuple(range(10)))
shutil.rmtree(d)

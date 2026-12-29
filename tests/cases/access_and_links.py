# os.access() of read-only files and directories, permissions of links and of what they point to, the codec "charmap", digests too long.
import codecs, hashlib, os, shutil, stat, tempfile


def t(f, *a, **k):
    try: print(repr(f(*a, **k))[:110])
    except BaseException as e: print(type(e).__name__, str(e)[:60].split(":")[0])


d = tempfile.mkdtemp()
f, sub, link, dlink = (os.path.join(d, x) for x in ("f", "sub", "link", "dlink"))
open(f, "w").close(); os.mkdir(sub)
for p in (f, sub):
    os.chmod(p, stat.S_IREAD if os.name == "nt" or p == f else 0o500)
    print(os.access(p, os.R_OK), os.access(p, os.W_OK), os.access(p, os.X_OK), os.access(p, os.F_OK), oct(stat.S_IMODE(os.stat(p).st_mode)))
    os.chmod(p, 0o700); print(os.access(p, os.W_OK), oct(stat.S_IMODE(os.stat(p).st_mode)))
print(os.access(f + "x", os.F_OK), os.access(f + "x", os.W_OK))
try: os.symlink(f, link); os.symlink(sub, dlink, target_is_directory=True)
except (OSError, NotImplementedError): links = []
else: links = [link, dlink]
if links and os.chmod in os.supports_follow_symlinks:
    for p in links:
        os.chmod(p, 0, follow_symlinks=False); print(oct(stat.S_IMODE(os.lstat(p).st_mode)), oct(stat.S_IMODE(os.stat(p).st_mode)))
        os.chmod(p, 0o700, follow_symlinks=False); print(oct(stat.S_IMODE(os.lstat(p).st_mode)))
    for target in (f, sub, "nothing"):
        for mode in (0, 0o600):
            x = tempfile.TemporaryDirectory(dir=d); y = os.path.join(x.name, "l"); os.symlink(target, y, target_is_directory=target == sub); os.chmod(y, mode, follow_symlinks=False)
            t(x.cleanup); print(os.path.lexists(x.name), os.path.exists(f), os.path.exists(sub))
shutil.rmtree(d, ignore_errors=True); print(os.path.exists(d))
c = codecs.lookup("charmap"); print(c.name, c.encode("a\xe9"), c.decode(b"a\xe9")); t(codecs.encode, "\u20ac", "charmap"); print("a\xe9".encode("charmap"), b"\xff".decode("charmap"))
for n in (-1, 2 ** 64): t(hashlib.shake_128(b"a").digest, n)
t(hashlib.shake_128(b"a").hexdigest, 2 ** 64)
for n, a, k in (("mkdir", ("x",), {"dir_fd": 1}), ("mkdir", ("x",), {"dir_fd": "a"}), ("rename", ("x", "y"), {"src_dir_fd": 1}), ("replace", ("x", "y"), {"dst_dir_fd": 1}), ("link", ("x", "y"), {"src_dir_fd": 1}), ("stat", (1,), {"follow_symlinks": False}), ("stat", ("x",), {"dir_fd": 1}), ("lstat", ("x",), {"dir_fd": 1}), ("access", ("x", 0), {"effective_ids": True}), ("access", ("x", 0), {"follow_symlinks": False}), ("access", ("x", 0), {"dir_fd": 2}), ("utime", ("x",), {"follow_symlinks": False}), ("open", ("x", 0), {"dir_fd": 2}), ("symlink", ("x", "y"), {"dir_fd": 2}), ("readlink", ("x",), {"dir_fd": 2}), ("unlink", ("x",), {"dir_fd": 2}), ("rmdir", ("x",), {"dir_fd": 1.5}), ("rename", ("x", "y"), {"nothing": 1}), ("access", (1, 0), {}), ("access", (None, 0), {}), ("access", ("a\0b", 0), {})):
    if os.name == "nt" or n == "access" and a[0] != "x": t(getattr(os, n), *a, **k)
if os.name == "nt": print(sorted(f.__name__ for f in os.supports_follow_symlinks), sorted(f.__name__ for f in os.supports_fd), os.supports_dir_fd, os.supports_effective_ids)

# Paths that start from an open directory: only Unix has them
import os, shutil, stat, sys, tempfile
def t(n, f, *a, **k):
    try: print(n, repr(f(*a, **k)).replace(d, "D")[:170])
    except BaseException as e: print(n, type(e).__name__, str(e).replace(d, "D"))
d = os.path.realpath(tempfile.mkdtemp()); j = os.path.join
if sys.platform != "win32":
    os.mkdir(j(d, "a")); open(j(d, "a", "f"), "w").close(); fd = os.open(d, os.O_RDONLY)
    t(1, os.listdir, fd); t(2, os.mkdir, "b", dir_fd=fd); t(3, os.mkdir, "b", dir_fd=fd); t(4, lambda: stat.S_ISDIR(os.stat("b", dir_fd=fd).st_mode)); x = os.open("b/g", os.O_CREAT | os.O_WRONLY, 0o600, dir_fd=fd); os.write(x, b"hey"); os.close(x); print(open(j(d, "b", "g")).read())
    t(5, os.symlink, "b", "lb", dir_fd=fd); t(6, os.readlink, "lb", dir_fd=fd); t(7, lambda: stat.S_ISLNK(os.stat("lb", dir_fd=fd, follow_symlinks=False).st_mode)); t(8, os.rename, "a", "c", src_dir_fd=fd, dst_dir_fd=fd); t(9, os.rename, "zz", "y", src_dir_fd=fd); t(10, os.unlink, "nope", dir_fd=fd); t(11, os.unlink, b"b/g", dir_fd=fd); t(12, os.rmdir, "b", dir_fd=fd); t(13, os.stat, "a", dir_fd=9999); t(14, os.stat, "a", dir_fd="x"); t(15, os.stat, 0, dir_fd=fd); t(16, lambda: type(os.stat(d, dir_fd=fd))); t(17, os.access, "c", os.R_OK, dir_fd=fd); t(18, os.access, "cc", os.R_OK, dir_fd=fd); t(19, os.link, "c/f", "h", src_dir_fd=fd, dst_dir_fd=fd); t(20, os.chmod, "h", 0o400, dir_fd=fd); print(oct(os.stat("h", dir_fd=fd).st_mode & 0o777)); t(21, os.utime, "h", (1, 2), dir_fd=fd); print(os.stat("h", dir_fd=fd).st_mtime)
    with os.scandir(fd) as it: print(sorted((e.name, e.path, e.is_dir(), e.is_file(), e.is_symlink(), e.stat(follow_symlinks=False).st_size >= 0) for e in it))
    os.mkdir(j(d, "c", "deep")); open(j(d, "c", "deep", "z"), "w").close(); print([(r.replace(d, "D"), sorted(a), sorted(b), type(q)) for r, a, b, q in os.fwalk(d)]); print([r for r, *_ in os.fwalk("c", dir_fd=fd, topdown=False)]); t(22, lambda: list(os.fwalk("nope", dir_fd=fd))); t(23, os.listdir, 9999)
    print(shutil.rmtree.avoids_symlink_attacks, os.open in os.supports_dir_fd, os.listdir in os.supports_fd, sorted(f.__name__ for f in os.supports_dir_fd)); c = os.getcwd(); os.chdir(fd); print(os.getcwd() == d); os.chdir(c)
    t(24, shutil.rmtree, "c", dir_fd=fd); print(os.path.exists(j(d, "c"))); t(25, shutil.rmtree, j(d, "lb")); t(26, shutil.rmtree, j(d, "nope")); t(27, shutil.rmtree, os.fsencode(j(d, "nope"))); t(28, shutil.rmtree, j(d, "h")); os.close(fd)
else:
    t(1, os.stat, "a", dir_fd=3); t(2, os.mkdir, "a", dir_fd="x"); t(3, os.rename, "a", "b", src_dir_fd=1); t(4, os.symlink, "a", "b", dir_fd=1); t(5, os.link, "a", "b", dst_dir_fd=1); print(os.supports_dir_fd, hasattr(os, "fwalk")); t(6, os.scandir, 5); t(7, os.listdir, 5); t(8, os.open, "a", 0, dir_fd=1); t(9, shutil.rmtree, "a", dir_fd=1); t(10, os.access, "a", 0, dir_fd=1)
shutil.rmtree(d); print(os.path.exists(d))

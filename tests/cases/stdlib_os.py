import os, shutil, glob, tempfile, sys, atexit, time
from os.path import join
os.makedirs(join("d", "e", "f"), exist_ok=True)
for n in ("a.txt", "b.py", join("e", "c.txt")):
    with open(join("d", n), "w") as f: f.write(n * 3)
print(sorted((r.replace(os.sep, "/"), sorted(ds), sorted(fs)) for r, ds, fs in os.walk("d")))
print(sorted(e.name for e in os.scandir("d") if e.is_file()), os.stat(join("d", "a.txt")).st_size, os.path.getmtime("d") > 1e9)
print(sorted(x.replace(os.sep, "/") for x in glob.glob("d/*.txt")), sorted(x.replace(os.sep, "/") for x in glob.glob("d/**/*.txt", recursive=True)))
shutil.copy(join("d", "a.txt"), "z.txt"); print(open("z.txt").read()); shutil.copytree("d", "d2"); shutil.move("z.txt", join("d2", "m.txt")); print(sorted(os.listdir("d2")), os.path.exists("z.txt"))
shutil.rmtree("d"); shutil.rmtree("d2"); print(os.path.exists("d"), os.listdir("."))
print(os.path.normpath("a/./b/../c").replace(os.sep, "/"), os.path.relpath("a/b", "a/c").replace(os.sep, "/"), os.path.isabs("a"), os.path.commonprefix(["abc", "abd"]), os.path.isabs(os.path.abspath("x")), os.path.splitdrive("a/b"))
with tempfile.TemporaryDirectory() as t:
    p = join(t, "q.bin")
    with open(p, "wb") as f: f.write(bytes(range(5)))
    with open(p, "rb") as f: print(f.read())
print(os.path.exists(t), os.fspath("a"), os.environ.get("NOPE_X"), "PATH" in os.environ, os.getenv("NOPE_X", "d"))
try: os.mkdir(".")
except OSError as e: print(type(e).__name__)
print(time.strftime("%Y-%m-%d", time.gmtime(0)), time.gmtime(86400).tm_mday, time.strptime("2024-03-01", "%Y-%m-%d").tm_yday)
atexit.register(print, "bye")

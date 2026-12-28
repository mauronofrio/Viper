# File functions that must refuse what CPython refuses, and never touch anything else.
import os, shutil, signal, stat, subprocess, sys, tempfile, time
from pathlib import Path


def show(name, f, *a, **k):
    try:
        r = f(*a, **k)
    except (OSError, ValueError) as e:
        r = type(e).__name__, getattr(e, "errno", None), getattr(e, "winerror", None)
    print(name, r)


def touch(p):
    with open(p, "w") as f:
        f.write("x")


def child():
    signal.signal(signal.SIGBREAK, lambda *a: (print("break seen", flush=True), os._exit(3)))
    print("ready", flush=True)
    time.sleep(20)


def main():
    home = os.getcwd()
    base = tempfile.mkdtemp()
    os.chdir(base)
    try:
        touch("file")
        os.mkdir("dir")
        show("rmdir a file", os.rmdir, "file")
        show("remove a folder", os.remove, "dir")
        show("unlink a folder", Path("dir").unlink)
        show("remove nothing", os.remove, "nothing")
        show("rmdir nothing", os.rmdir, "nothing")
        print(sorted(os.listdir(".")))
        show("mkdir again", os.mkdir, "dir")
        show("makedirs over a file", os.makedirs, "file", exist_ok=True)
        show("makedirs under a file", os.makedirs, "file/a/b", exist_ok=True)
        show("makedirs again", os.makedirs, "dir")
        show("makedirs exist_ok", os.makedirs, "dir", exist_ok=True)
        show("makedirs deep", os.makedirs, "deep/a/b")
        print(os.path.isdir("deep/a/b"))
        touch("other")
        show("replace", os.replace, "other", "file")
        show("rename a folder", os.rename, "deep", "deeper")
        print(sorted(os.listdir(".")))
        for f in (os.remove, os.stat, os.lstat, os.listdir, os.mkdir, os.rmdir, os.chdir, os.makedirs, open, os.readlink):
            show("NUL " + f.__name__, f, "file\0.txt")
        print(os.path.exists("file\0.txt"), os.path.isfile("file\0.txt"), os.path.exists("file"))
        show("NUL rename", os.rename, "file", "a\0b")
        show("NUL system", os.system, "echo a\0b")
        show("NUL environ", os.environ.__setitem__, "VIPER_X", "a\0b")
        os.system("mkdir caffè_日本")
        print(os.path.isdir("caffè_日本"))
        if os.name == "nt":
            windows(base)
    finally:
        os.chdir(home)
        shutil.rmtree(base)
    print(os.path.exists(base))


def windows(base):
    show("invalid name", os.makedirs, "a<b/c", exist_ok=True)
    show("rename over a file", os.rename, "dir", "file")
    os.mkdir("outside")
    touch("outside/keep")
    os.makedirs("tree/sub")
    subprocess.run(["cmd", "/c", "mklink", "/J", "tree\\link", "outside"], capture_output=True, check=True)
    print(os.path.isjunction("tree/link"), os.path.isjunction("tree/sub"), os.path.islink("tree/link"), os.path.isdir("tree/link"))
    os.path.exists("missing")
    print(os.path.lexists("tree/link"), os.lstat("tree/link").st_reparse_tag == stat.IO_REPARSE_TAG_MOUNT_POINT)
    print([(e.name, e.is_dir(), e.is_dir(follow_symlinks=False), e.is_junction(), e.is_symlink()) for e in sorted(os.scandir("tree"), key=lambda e: e.name)])
    print([(d, sorted(s), f) for d, s, f in os.walk("tree")])
    print(sorted(str(p) for p in Path("tree").rglob("*")))
    print(os.readlink("tree/link").replace(os.path.realpath(base), "BASE").replace(base, "BASE"))
    show("readlink of a file", os.readlink, "file")
    shutil.rmtree("tree")
    print(os.path.exists("tree"), os.listdir("outside"))
    subprocess.run(["cmd", "/c", "mklink", "/J", "link", "outside"], capture_output=True, check=True)
    show("rmtree of a junction", shutil.rmtree, "link")
    os.unlink("link")
    print(os.path.lexists("link"), os.listdir("outside"))
    try:
        os.symlink("file", "sym")
        print(os.path.islink("sym"), os.readlink("sym") == "file")
        os.symlink("outside", "symdir")
        print(os.path.islink("symdir"), os.listdir("symdir"))
        os.unlink("symdir")
        print(os.listdir("outside"))
    except OSError as e:
        print("symlink", e.winerror)
    os.mkdir("private", 0o700)
    os.mkdir("shared")
    acl = lambda d: subprocess.run(["icacls", d], capture_output=True, text=True).stdout.count("(I)")
    print(acl("private"), acl("shared") > 0, acl(tempfile.mkdtemp(dir=".")))
    show("pid 0", os.kill, 0x7FFFFFF0, signal.SIGTERM)
    me = [sys.executable, "child"] if not sys.argv[0].endswith(".py") else [sys.executable, home_file, "child"]
    p = subprocess.Popen(me, stdout=subprocess.PIPE, text=True, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    print(p.stdout.readline().strip())
    os.kill(p.pid, signal.CTRL_BREAK_EVENT)
    print(p.stdout.read().strip(), p.wait(10))
    print(shutil.which("cmd") is not None, shutil.which("no-such-program"))


home_file = os.path.abspath(sys.argv[0])
if sys.argv[1:] == ["child"]:
    child()
else:
    main()

import os, shutil, tempfile
d = os.path.realpath(tempfile.mkdtemp()); j = os.path.join; os.chdir(d)
os.mkdir("sub"); open(j("sub", "a"), "w").close(); os.symlink("sub", "ls", target_is_directory=True); os.mkdir("to")
print(shutil.move("ls", "moved"), os.path.islink("moved"), os.path.isdir("moved"), os.path.lexists("ls"))
print(shutil.move("moved", "to"), os.path.islink(j("to", "moved")), os.path.lexists("moved"))
os.symlink(j(d, "sub"), "abs", target_is_directory=True); print(shutil.move("abs", "to"), os.path.islink(j("to", "abs")), os.path.samefile(j("to", "abs"), "sub"), os.listdir(j("to", "abs")))
os.symlink("to", "lt", target_is_directory=True); os.symlink("sub", "x", target_is_directory=True); print(shutil.move("x", "lt"), sorted(os.listdir("to")))
os.rename("lt", "lt2"); print(os.path.islink("lt2"), os.path.lexists("lt"))
print(shutil.copytree("to", "tree", symlinks=True, dirs_exist_ok=True), sorted((e.name, e.is_symlink(), e.is_dir()) for e in os.scandir("tree")))
try: shutil.copytree("to", "tree2")
except shutil.Error as e: print(len(e.args[0]))
print(sorted(os.listdir("tree2")), shutil.copy("ls2" if 0 else j("sub", "a"), "c", follow_symlinks=False))
p = "prog.exe" if os.name == "nt" else "prog"; open(p, "w").close(); os.chmod(p, 0o755)
old = os.environ["PATH"]
for x in (".", "", os.curdir + os.pathsep + "zz", d): os.environ["PATH"] = x; print(repr(x)[:4], (shutil.which("prog") or "None").replace(d, "D"), (shutil.which(p) or "None").replace(d, "D"))
os.environ["PATH"] = old
if os.name == "nt":
    import _winapi; _winapi.CreateJunction(j(d, "sub"), j(d, "junction")); print(os.path.isjunction("junction"), os.path.islink("junction"), os.listdir("junction"), os.path.realpath("junction") == j(d, "sub"), os.readlink("junction")[-4:])
    try: shutil.rmtree("junction")
    except OSError as e: print(e)
    os.rmdir("junction"); print(os.path.exists(j("sub", "a")))
    for a in ((1,), ("a", "b")):
        try: _winapi.CreateJunction(*a)
        except Exception as e: print(type(e).__name__, e)
os.chdir(os.path.dirname(d)); shutil.rmtree(d); print(os.path.exists(d))
import os, shutil, tempfile
d = os.path.realpath(tempfile.mkdtemp()); j = os.path.join; os.chdir(d)
os.mkdir("sub"); open(j("sub", "a"), "w").close(); os.mkdir("to")
os.symlink(j(d, "sub"), "l"); print(os.readlink("l").replace(d, "D"), os.listdir("l"))
os.symlink(os.readlink("l"), "l2"); print(os.path.islink("l2"), os.path.isdir("l2"), os.path.exists("l2"), os.listdir("l2"))
real = os.rename
def rename(*a, **k): raise OSError(18, "no")
os.rename = rename
try: shutil.move("l", j("to", "m"))
finally: os.rename = real
print(os.path.islink(j("to", "m")), os.path.isdir(j("to", "m")), os.path.lexists("l"), sorted(os.listdir("to")))
os.symlink(j(d, "sub", "a"), "f"); os.symlink(os.readlink("f"), "f2"); print(os.path.isfile("f2"), open("f2").read() == "")
os.symlink("sub", j(d, "r")); print(os.listdir("r")); os.symlink("a", j("sub", "b")); print(os.path.isfile(j("sub", "b")))
os.chdir(os.path.dirname(d)); shutil.rmtree(d); print(os.path.exists(d))
j = os.path.join; d = tempfile.mkdtemp(); d2 = tempfile.mkdtemp()
os.mkdir(j(d, "real_dir")); open(j(d, "real_dir", "test.txt"), "w").close()
os.symlink(j(d, "real_dir"), j(d, "link"), target_is_directory=True)
t = j(d2, "dest"); shutil.copytree(d, t, symlinks=True)
print(os.path.islink(j(t, "link")), os.path.isdir(j(t, "link")), os.path.exists(j(t, "link")), os.readlink(j(t, "link")).replace(d, "D"))
print(os.listdir(j(t, "link")))
shutil.rmtree(d); shutil.rmtree(d2)

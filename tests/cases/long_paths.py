import os, tempfile, shutil, pathlib
d = tempfile.mkdtemp(); b = os.path.join(d, *[".."] * 90)
print(len(b) > 260, os.path.exists(b), os.path.isdir(b), len(os.listdir(b)) > 0, os.stat(b).st_mode)
for s in ("/", "\\"):
    b = s.join([d.replace("\\", s), *[".."] * 90]); print(os.path.isdir(b), os.path.lexists(b))
q = os.path.join(d, *["long" * 20] * 6); os.makedirs(q); f = os.path.join(q, "..", "x.txt"); open(f, "w").write("hi"); print(open(f).read(), os.path.getsize(f), os.listdir(os.path.join(q, "..")) and len(os.listdir(os.path.join(q, ".."))))
f = q.replace("\\", "/") + "/y.txt"; open(f, "w").write("y"); print(open(f).read()); os.rename(f, q + "/./z.txt"); print(os.listdir(q)); os.chdir(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(q))))); print(os.path.exists("nope"))
os.chdir(d); r = os.path.join(*["long" * 20] * 6); print(os.path.isdir(r), os.listdir(r), os.path.isdir(r + "/../" + "long" * 20)); os.chdir(os.path.dirname(d)); shutil.rmtree(d); print(os.path.exists(d))

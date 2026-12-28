import gettext
import io
import os
import shutil
import struct
import tempfile

d = tempfile.mkdtemp(prefix="vip")
j = lambda *a: os.path.join(d, *a)
os.makedirs(j("src", "sub"))
for name, text in (("a.txt", "one"), ("b.log", "two"), (os.path.join("sub", "c.txt"), "three")):
    with open(j("src", name), "w") as f: f.write(text)
shutil.copytree(j("src"), j("dst"), ignore=shutil.ignore_patterns("*.log"))
print(sorted(os.listdir(j("dst"))), os.listdir(j("dst", "sub")))
try:
    shutil.copytree(j("src"), j("dst"))
except FileExistsError as e:
    print("exists")
shutil.copytree(j("src"), j("dst"), dirs_exist_ok=True)
print(sorted(os.listdir(j("dst"))))
try:
    shutil.copyfile(j("src", "a.txt"), j("src", "a.txt"))
except shutil.SameFileError:
    print("same file")
for fmt in ("zip", "tar", "gztar"):
    made = shutil.make_archive(j("arc"), fmt, j("src"))
    out = j("out_" + fmt)
    shutil.unpack_archive(made, out)
    print(os.path.basename(made), sorted(os.listdir(out)), open(os.path.join(out, "sub", "c.txt")).read())
print([n for n, _ in shutil.get_archive_formats() if n not in ("bztar", "xztar")], shutil.disk_usage(d).total > 0, shutil.disk_usage(d)._fields)
print(os.path.basename(shutil.move(j("src", "a.txt"), j("dst", "sub"))), sorted(os.listdir(j("dst", "sub"))))
try:
    shutil.rmtree(j("nothing"))
except FileNotFoundError:
    print("no such tree")
shutil.rmtree(j("nothing"), ignore_errors=True)
fd, name = tempfile.mkstemp(".x", "pre", d)
os.write(fd, b"zz")
os.close(fd)
print(os.path.basename(name)[:3], name.endswith(".x"), open(name).read())
with tempfile.TemporaryFile("w+") as f:
    f.write("tmp")
    f.seek(0)
    print(f.read())
with tempfile.SpooledTemporaryFile(max_size=5) as f:
    f.write(b"abc")
    print(f._rolled)
    f.write(b"defg")
    print(f._rolled, f.seek(0), f.read())
with tempfile.NamedTemporaryFile(dir=d, suffix=".n", delete=False) as f: f.write(b"1")
print(os.path.exists(f.name), f.name.endswith(".n"))
with tempfile.NamedTemporaryFile(dir=d) as f: pass
print(os.path.exists(f.name))
with tempfile.TemporaryDirectory() as t: open(os.path.join(t, "q"), "w").close()
print(os.path.exists(t), type(tempfile.gettempdirb()))


def catalog(items):
    ids, strs, table = b"", b"", []
    for k, v in sorted(items.items()):
        table.append((len(k), len(ids), len(v), len(strs)))
        ids += k + b"\0"
        strs += v + b"\0"
    n, start = len(table), 28 + 16 * len(table)
    out = struct.pack("<7I", 0x950412DE, 0, n, 28, 28 + 8 * n, 0, 0)
    out += b"".join(struct.pack("<2I", a, b + start) for a, b, _, _ in table)
    out += b"".join(struct.pack("<2I", c, e + start + len(ids)) for _, _, c, e in table)
    return out + ids + strs


mo = catalog({b"": b"Content-Type: text/plain; charset=UTF-8\nPlural-Forms: nplurals=3; plural=(n==1 ? 0 : n%10>=2 && n%10<=4 && (n%100<10 || n%100>=20) ? 1 : 2);\n",
              b"hello": "ciào".encode(), b"file\0files": b"plik\0pliki\0plikow", b"menu\x04open": b"apri"})
t = gettext.GNUTranslations(io.BytesIO(mo))
print(t.gettext("hello"), t.gettext("none"), [t.ngettext("file", "files", n) for n in (0, 1, 2, 5, 12, 22, 112, 1002)], t.pgettext("menu", "open"), t.charset())
os.makedirs(j("loc", "xx", "LC_MESSAGES"))
with open(j("loc", "xx", "LC_MESSAGES", "app.mo"), "wb") as f: f.write(mo)
print(gettext.translation("app", j("loc"), ["xx"]).gettext("hello"), gettext.translation("app", j("loc"), ["yy"], fallback=True).gettext("hello"))
for rule in ("n != 1", "n>1", "0", "(n%10==1 && n%100!=11)", "n==0 ? 0 : n==1 ? 1 : 2", "!(n<3) || n*2-1==1", "n/2"):
    fn = gettext.c2py(rule)
    print(rule, [fn(i) for i in range(6)])
for rule in ("x", "n+", "(n", "n ** 2"):
    try:
        gettext.c2py(rule)
    except ValueError as e:
        print(e)
shutil.rmtree(d)
print(os.path.exists(d))
import os.path, tempfile
d = os.path.realpath(tempfile.mkdtemp())
os.makedirs(os.path.join(d, "Sub"))
print(os.path.realpath(os.path.join(d, "sUB", "..", "SUB")) == os.path.join(d, "Sub"), os.path.realpath(os.path.join(d, "no", "file"), strict=False) == os.path.join(d, "no", "file"))
try:
    os.path.realpath(os.path.join(d, "no", "file"), strict=True)
except OSError as e:
    print(type(e).__name__, e.errno)
os.rmdir(os.path.join(d, "Sub")); os.rmdir(d)

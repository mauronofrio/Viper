# files take attributes, also in place of their methods
import io, os, tempfile
d = tempfile.mkdtemp(); p = os.path.join(d, "a")
with open(p, "w") as f:
    f.tag = 5; f.write("abc"); print(f.tag, "tag" in f.__dict__)
f = open(p, "rb"); old = f.close; calls = []
def close(): calls.append(1); old()
f.close = close; print(f.read()); f.close(); print(calls, f.closed)
del f.close; f.close(); print(calls)
try: f.nothing
except AttributeError as e: print(e)
r = open(p, "rb", buffering=0); r.x = 1; print(r.x, r.read(1)); r.close()
for q in (io.BytesIO(b"ab"), io.StringIO("ab")):
    q.close = lambda: calls.append(2); q.name = "n"; q.close(); print(q.read(), q.name)
os.remove(p); os.rmdir(d); print(calls)

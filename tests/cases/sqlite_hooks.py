# sqlite3: blobs, authorizer, trace, progress, window functions, serialize, configuration
import sqlite3


def tell(f, *a, **k):
    try:
        r = f(*a, **k)
        print("ok", r if not isinstance(r, (sqlite3.Cursor, sqlite3.Connection)) else type(r).__name__)
    except Exception as e:
        print(type(e).__name__, str(e).replace("'sqlite3.", "'"))


con = sqlite3.connect(":memory:")
con.execute("create table t(id integer primary key, b blob)")
con.execute("insert into t values (1, zeroblob(10))")
b = con.blobopen("t", "b", 1)
print(type(b), len(b), b.tell())
b.write(b"hello")
print(b.tell(), b.read(), b.tell())
b.seek(0)
print(b.read(3), b.read(-1), b.read(5))
b.seek(-4, 2)
b.write(bytearray(b"tail"))
b.seek(2)
b.seek(1, 1)
print(b.tell(), b[0], b[-1], b[2:5], b[::2], b[8:2], b[1:9:3])
b[0] = ord("H")
b[1:3] = b"EL"
b[3:9:2] = memoryview(b"123")
print(b[:], con.execute("select b from t").fetchone())
for f in (lambda: b[10], lambda: b["a"], lambda: b.write(b"x" * 20), lambda: b.seek(11), lambda: b.seek(-1), lambda: b.seek(0, 5), lambda: b.seek(2**31 - 1, 1),
          lambda: b.__setitem__(0, 256), lambda: b.__setitem__(0, b"a"), lambda: b.__setitem__(slice(0, 2), b"abc"), lambda: b.__setitem__(slice(0, 2), 3), lambda: b.__setitem__("a", 3),
          lambda: b.__delitem__(0), lambda: b.__delitem__(slice(0, 1)), lambda: b.__setitem__(20, 1), lambda: b.write("s"), lambda: iter(b).__next__()):
    tell(f)
with con.blobopen("t", "b", 1, readonly=True) as r:
    print(r.read(2))
    tell(r.write, b"a")
tell(r.read)
tell(len, r)
tell(r.__enter__)
b.close()
b.close()
tell(lambda: b[0])
tell(con.blobopen, "t", "b", 5)
tell(con.blobopen, "t", "none", 1)
tell(con.blobopen, "t", "b", 1, name="other")
tell(sqlite3.Blob)
b = con.blobopen("t", "b", 1)
con.execute("update t set b = zeroblob(3)")
tell(b.read)
tell(b.write, b"a")

seen = []


def allow(action, a, b, c, d):
    seen.append((action, a, b, c, d))
    return sqlite3.SQLITE_DENY if a == "secret" else sqlite3.SQLITE_IGNORE if b == "hidden" else sqlite3.SQLITE_OK


con.execute("create table secret(x)")
con.execute("create table p(shown, hidden)")
con.execute("insert into p values (1, 2)")
con.set_authorizer(allow)
print(con.execute("select shown, hidden from p").fetchall())
print(seen)
tell(con.execute, "select x from secret")
con.set_authorizer(lambda *a: 1 / 0)
tell(con.execute, "select shown from p")
con.set_authorizer(lambda *a: 0.0)
tell(con.execute, "select shown, 1 from p")
con.set_authorizer(lambda *a: 2**32)
tell(con.execute, "select shown, 2 from p")
con.set_authorizer(None)
tell(lambda: con.execute("select shown, hidden from p").fetchall())

lines = []
con.set_trace_callback(lines.append)
con.execute("insert into p values (?, ?)", (5, "é'"))
con.commit()
con.set_trace_callback(None)
con.execute("select 1")
print(lines)
con.set_trace_callback(lambda s: 1 / 0)
print(con.execute("select 7").fetchall())
con.set_trace_callback(None)

count = [0]


def tick():
    count[0] += 1
    return 0


LONG = "with recursive c(x) as (select 1 union all select x + 1 from c where x < 5000) select sum(x) from c"
con.set_progress_handler(tick, 100)
print(con.execute(LONG).fetchone(), count[0] > 10)
con.set_progress_handler(lambda: 1, 100)
tell(lambda: con.execute(LONG).fetchone())
con.set_progress_handler(lambda: 1 / 0, 100)
tell(lambda: con.execute(LONG).fetchone())
con.set_progress_handler(None, 100)
tell(lambda: con.execute(LONG).fetchone())


class Window:
    def __init__(self): self.n = 0
    def step(self, x): self.n += x
    def inverse(self, x): self.n -= x
    def value(self): return self.n
    def finalize(self): return self.n


con.executescript("create table w(x, y); insert into w values ('a', 4), ('b', 5), ('c', 3), ('d', 8), ('e', 1);")
OVER = "select x, total(y) over (order by x rows between 1 preceding and 1 following) from w order by x".replace("total", "sumint")
con.create_window_function("sumint", 1, Window)
print(con.execute(OVER).fetchall(), con.execute("select sumint(y) from w").fetchall())
for name in ("step", "inverse", "value"):
    class Bad(Window): pass
    setattr(Bad, name, lambda self, *a: 1 / 0)
    con.create_window_function("sumint", 1, Bad)
    tell(lambda: con.execute(OVER).fetchall())


class Missing:
    def step(self, x): pass
    def finalize(self): return 1


con.create_window_function("sumint", 1, Missing)
tell(lambda: con.execute(OVER).fetchall())
con.create_window_function("sumint", 1, None)
tell(lambda: con.execute(OVER).fetchall())
tell(con.create_window_function, "shouldfail", -100, Window)


class NoStep:
    def finalize(self): return 1


class NoEnd:
    def step(self, x): pass


con.create_aggregate("nostep", 1, NoStep)
tell(lambda: con.execute("select nostep(y) from w").fetchall())
con.create_aggregate("noend", 1, NoEnd)
tell(lambda: con.execute("select noend(y) from w").fetchall())

data = con.serialize()
print(type(data), data[:15], len(data) % 512)
new = sqlite3.connect(":memory:")
new.deserialize(data)
print(new.execute("select * from w").fetchall())
new.execute("insert into w values ('z', 0)")
print(new.execute("select count(*) from w").fetchall())
tell(new.serialize, name="none")
new.close()
new = sqlite3.connect(":memory:")
new.deserialize(b"\0\1\2")
tell(new.execute, "create table a(x)")
tell(new.deserialize, b"", name="none")
new.close()

D = sqlite3.SQLITE_DBCONFIG_ENABLE_FKEY
print(con.getconfig(D))
con.setconfig(D)
print(con.getconfig(D), con.execute("pragma foreign_keys").fetchone())
con.setconfig(D, False)
print(con.getconfig(D))
tell(con.getconfig, -1)
tell(con.setconfig, 3)

s = con("select 1")
print(type(s).__name__)
tell(con, 1)
tell(con, "select")
tell(con, "select 1; select 2")
sqlite3.enable_callback_tracebacks(False)
left = con.blobopen("p", "hidden", 2)
con.close()
tell(left.read)
tell(left.close)
for f in (con.serialize, lambda: con.deserialize(b"a"), lambda: con.blobopen("t", "b", 1), lambda: con.set_authorizer(None), lambda: con.set_trace_callback(None), lambda: con.set_progress_handler(None, 1),
          lambda: con.create_window_function("a", 1, None), lambda: con.getconfig(D), lambda: con("select 1")):
    tell(f)

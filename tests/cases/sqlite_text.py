import sqlite3
def show(f, *a):
    try: r = f(*a)
    except Exception as e: print(type(e).__name__, e); return
    print(repr(r))
c = sqlite3.connect(":memory:")
bad = "select cast(x'61ff62' as text) as t"
show(lambda: c.execute(bad).fetchall()); show(lambda: c.execute("select 1 as a union all select cast(x'ff' as text)").fetchone())
def rows(q):
    k = c.execute(q); out = []
    for _ in range(4):                             # the error comes back at every call
        try: r = k.fetchone()
        except sqlite3.OperationalError as e: out.append(str(e)); continue
        if r is None: return out
        out.append(r)
    return out
show(rows, "select 1 as a union all select cast(x'ff' as text) union all select 3")
for f in (bytes, bytearray, lambda b: b.decode("latin-1"), lambda b: b[5], str): c.text_factory = f; show(lambda: c.execute(bad).fetchall()); show(lambda: c.execute("select 'è', 1, null, x'00'").fetchall())
c.text_factory = str
for v in ("\ud800", "a\0b", "è\U0001f600", b"\0\xff", bytearray(b"x"), memoryview(b"yz"), 2**63 - 1, -2**63, 2**63, 1.5, float("nan"), float("inf"), True, object(), [1]): show(lambda: c.execute("select ?, typeof(?1), length(?1)", (v,)).fetchone())
show(lambda: c.execute("select 1; select 2")); show(lambda: c.execute("select '\0'")); show(lambda: type(c.execute(""))); show(lambda: c.execute("sel")); show(lambda: c.execute("select ?", ())); show(lambda: c.execute("select \ud800")); show(lambda: c.execute(b"select 1")); show(lambda: c.execute("select 1", 5))
c.create_function("back", 1, lambda x: x); show(lambda: c.execute("select back(cast(x'ff' as text))").fetchall()); c.create_function("sur", 0, lambda: "\ud800"); show(lambda: c.execute("select sur()").fetchall()); c.create_function("big", 0, lambda: 2**70); show(lambda: c.execute("select big()").fetchall())

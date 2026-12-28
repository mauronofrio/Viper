import sqlite3
c = sqlite3.connect(":memory:"); c.execute("create table t(id integer primary key, name text, v real, b blob)")
c.executemany("insert into t(name, v, b) values (?, ?, ?)", [("Ada", 1.5, b"\x00\xff"), ("Bè", None, None)]); c.commit()
for r in c.execute("select * from t order by id"): print(r, type(r).__name__)
print(c.execute("select count(*), max(v) from t where name like ?", ("A%",)).fetchone(), c.total_changes)
c.row_factory = sqlite3.Row
r = c.execute("select * from t").fetchone(); print(r["name"], r.keys(), len(r), tuple(r))
c.create_function("twice", 1, lambda x: x * 2); print(c.execute("select twice(21)").fetchone()[0])
try: c.execute("selec")
except sqlite3.OperationalError as e: print(type(e).__name__, e)
try:
    with c:
        c.execute("insert into t(name) values ('x')"); raise KeyError("stop")
except KeyError as e: print("rolled back", e, c.execute("select count(*) from t").fetchone()[0])
def bad(x): raise RuntimeError("inside")
c.create_function("bad", 1, bad)
try: c.execute("select bad(1)").fetchone()
except sqlite3.OperationalError as e: print(e)
cur = c.cursor(); cur.execute("select 1 as a, 2 as b"); print([d[0] for d in cur.description], cur.fetchall()[0]["b"]); c.close()

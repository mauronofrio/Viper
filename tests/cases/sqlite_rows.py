# fetchall, fetchmany and iteration, together and one after the other.
import sqlite3
def show(f, *a):
    try: r = f(*a)
    except Exception as e: print(type(e).__name__, e); return
    print(repr(r)[:300])
c = sqlite3.connect(":memory:", detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES); c.execute("create table t(id integer primary key, a text, b real, c blob, d yes, e)")
sqlite3.register_converter("yes", lambda b: b == b"1"); c.executemany("insert into t(a, b, c, d, e) values (?, ?, ?, ?, ?)", [(f"n{i}é" if i % 3 else None, i / 4, bytes([i]), i % 2, [i, str(i), None, 1.5][i % 4]) for i in range(12)])
Q = "select id, a, b, c, e from t"; k = c.execute(Q); print(k.fetchone()); print(k.fetchmany(2), k.fetchmany()); print(next(k)); print(len(k.fetchall()), k.fetchall(), k.fetchone(), k.fetchmany(5), k.rowcount, k.description[0][0])
print(c.execute("select id, d from t limit 3").fetchall()); k = c.execute(Q + " where id > 100"); print(k.fetchall(), k.fetchmany(3)); k = c.execute(Q); k.arraysize = 5; print(len(k.fetchmany()), len(k.fetchmany(size=6)), len(k.fetchmany(6))); show(k.fetchmany, -1); show(c.execute(Q).fetchmany, -1); show(k.fetchmany, "x")
print(len(c.execute(Q).fetchmany(0))); c.row_factory = sqlite3.Row; r = c.execute(Q).fetchall(); print(type(r[0]).__name__, r[1]["a"], tuple(r[2])); c.row_factory = lambda cur, row: (cur.description[0][0], row[0]); print(c.execute(Q).fetchmany(2), c.execute("select 5 as five").fetchall()); c.row_factory = None
c.text_factory = bytes; print(c.execute("select a, e from t limit 3").fetchall()); c.text_factory = str
c.create_function("boom", 1, lambda x: 1 // (x - 5)); k = c.execute("select boom(id), id from t"); show(k.fetchmany, 3); show(k.fetchall); show(k.fetchall); show(k.fetchone)
k = c.execute("select 1 as a union all select 2 union all select cast(x'ff' as text)"); show(k.fetchmany, 2); show(k.fetchall); show(c.execute("select 1 as a union all select cast(x'ff' as text)").fetchall)
show(lambda: c.execute("insert into t(a) values ('q'), ('r') returning id, a").fetchall()); k = c.execute("insert into t(a) values ('q'), ('r') returning id"); print(k.fetchone(), k.rowcount, k.fetchall(), k.rowcount)
k = c.execute(Q); k.fetchone(); k.close(); show(k.fetchall); show(k.fetchmany, 2); k = c.execute(Q); k2 = c.execute(Q); print(k.fetchone()[0], k2.fetchmany(3)[-1][0], k.fetchmany(2)[-1][0], sum(x[0] for x in k2)); c.close(); show(k.fetchall); show(k.fetchmany, 1)

# One connection for several threads at once, each with its own statement: every row comes whole.
import sqlite3, threading
c = sqlite3.connect(":memory:", check_same_thread=False); c.execute("create table many(a integer, b text, c blob, d real, e)")
c.executemany("insert into many values (?, ?, ?, ?, ?)", [(i, "tèxt %d" % i, b"\0b%d" % i, i / 4, None) for i in range(400)])
wrong, done = [], []


def read(part):
    for _ in range(15):
        rows = c.execute("select a, b, c, d, e, b || a, a * 2 from many where a %% 4 = %d order by a" % part).fetchall()
        if rows != [(i, "tèxt %d" % i, b"\0b%d" % i, i / 4, None, "tèxt %d%d" % (i, i), i * 2) for i in range(part, 400, 4)]: wrong.append(part)
    done.append(part)


ts = [threading.Thread(target=read, args=(k,)) for k in range(4)]
for t in ts: t.start()
for t in ts: t.join()
print(wrong, sorted(done)); c.execute("insert into many(a, b) values (-1, cast(x'ff' as text))")
try: print(c.execute("select b from many where a = -1").fetchall())
except sqlite3.OperationalError as e: print(e)
print(c.execute("select a from many where a = 3").fetchall())

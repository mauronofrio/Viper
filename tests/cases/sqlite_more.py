import datetime, os, sqlite3, warnings
warnings.simplefilter("ignore")
def err(f):
    try: print("no error", f())
    except Exception as e: print(type(e).__name__, "|", e, "|", getattr(e, "sqlite_errorname", None))
con = sqlite3.connect("t.db"); cur = con.cursor()
print(cur.description, cur.rowcount, cur.lastrowid, con.in_transaction, repr(con.isolation_level))
cur.execute("create table p(id integer primary key, name text unique not null, n int)"); print(cur.rowcount, cur.lastrowid, con.in_transaction)
cur.execute("insert into p(name, n) values (?, ?)", ("a", 1)); print(cur.rowcount, cur.lastrowid, con.in_transaction)
cur.executemany("insert into p(name, n) values (:name, :n)", [{"name": "b", "n": 2}, {"name": "c", "n": 2**62}]); print(cur.rowcount, cur.lastrowid)
con.commit(); print(con.in_transaction, os.path.exists("t.db"))
cur.execute("update p set n = n + 1 where id < 3"); print(cur.rowcount); con.rollback(); print(con.execute("select n from p").fetchall())
err(lambda: con.execute("insert into p(name) values ('a')")); err(lambda: con.execute("insert into p(n) values (1)")); err(lambda: con.execute("select * from nope")); err(lambda: con.execute("select ?", (1, 2))); err(lambda: con.execute("select :x", {})); err(lambda: con.execute("select ?", (object,))); err(lambda: con.execute("select ?", (2**70,))); err(lambda: con.execute("select 1; select 2")); err(lambda: con.executemany("select ?", [(1,)])); err(lambda: con.execute("select ?", 5)); err(lambda: con.execute(5)); err(lambda: sqlite3.connect("/no/such/dir/x.db")); err(lambda: con.execute("select 'a\0b'"))
c = con.execute("select id, name from p order by id"); print(c.fetchmany(2), c.fetchone(), c.fetchone(), c.fetchall(), next(iter(c), "end"), [d[0] for d in c.description])
con.executescript("create table q(x); insert into q values (1); insert into q values ('two'), (3.5), (null), (x'0102');"); print(con.execute("select x, typeof(x) from q").fetchall())
con.text_factory = bytes; print(con.execute("select 'è'").fetchone()); con.text_factory = lambda b: b.decode() + "!"; print(con.execute("select 'è'").fetchone()); con.text_factory = str
con.row_factory = lambda cu, r: {d[0]: v for d, v in zip(cu.description, r)}; print(con.execute("select 1 as a, 'z' as b").fetchone()); con.row_factory = sqlite3.Row
r, r2 = con.execute("select id, name from p limit 2").fetchall(); print(r[0], r["NAME"], r[-1], r[0:1], list(r), dict(r), r == r2, r == r, hash(r) == hash(r), "a" in r); err(lambda: r["zz"]); err(lambda: r[9]); con.row_factory = None
class Agg:
    def __init__(self): self.v = []
    def step(self, x): self.v.append(x)
    def finalize(self): return "-".join(map(str, self.v))
con.create_aggregate("joined", 1, Agg); print(con.execute("select joined(id), n > 2 from p group by n > 2").fetchall(), con.execute("select joined(id) from p where 0").fetchall())
con.create_collation("rev", lambda a, b: (a < b) - (a > b)); print(con.execute("select name from p order by name collate rev").fetchall())
con.create_function("cat", -1, lambda *a: "".join(map(str, a)), deterministic=True); print(con.execute("select cat(1, 'x', null, 2.5, x'41')").fetchone())
class P:
    def __init__(self, x, y): self.x, self.y = x, y
    def __conform__(self, proto): return f"{self.x};{self.y}" if proto is sqlite3.PrepareProtocol else None
print(con.execute("select ?", (P(1, 2),)).fetchone()); sqlite3.register_adapter(set, lambda s: ",".join(sorted(s))); print(con.execute("select ?", ({"b", "a"},)).fetchone())
sqlite3.register_converter("pt", lambda b: tuple(map(int, b.split(b";")))); d = sqlite3.connect(":memory:", detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES)
d.execute("create table z(p pt, d date, t timestamp)"); d.execute("insert into z values (?, ?, ?)", (P(4, 5), datetime.date(2020, 1, 2), datetime.datetime(2021, 3, 4, 5, 6, 7))); print(d.execute("select * from z").fetchone(), d.execute("select p as 'k [pt]' from z").fetchone())
print(list(con.iterdump())); bk = sqlite3.connect(":memory:"); con.backup(bk); print(bk.execute("select count(*) from p").fetchone())
a = sqlite3.connect(":memory:", isolation_level=None); a.execute("create table w(x)"); a.execute("insert into w values (1)"); print(a.in_transaction); a.execute("begin"); a.execute("insert into w values (2)"); a.rollback(); print(a.execute("select * from w").fetchall())
print(a.execute("insert into w values (5) returning x, x * 2").fetchall(), a.execute("with t(n) as (select 1 union all select n + 1 from t where n < 5) select sum(n) from t").fetchone(), a.execute("select json_extract('{\"a\": [1, 2]}', '$.a[1]')").fetchone())
n = sqlite3.connect(":memory:", autocommit=False); print(n.in_transaction, n.autocommit); n.execute("create table w(x)"); n.rollback(); err(lambda: n.execute("select * from w")); n.close(); err(lambda: n.execute("select 1")); err(lambda: n.cursor())
with con: con.execute("delete from p where id = 1")
print(con.execute("select count(*) from p").fetchone(), con.total_changes); cur.close(); err(lambda: cur.execute("select 1")); con.close()
big = sqlite3.connect(":memory:"); big.execute("create table b(i int, s text)"); big.executemany("insert into b values (?, ?)", ((i, str(i)) for i in range(20000))); print(big.execute("select sum(i), max(length(s)) from b").fetchone(), sum(i for i, s in big.execute("select * from b")), sqlite3.apilevel, sqlite3.paramstyle, issubclass(sqlite3.IntegrityError, sqlite3.DatabaseError), sqlite3.complete_statement("select 1;"))

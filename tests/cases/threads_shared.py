# Objects used by several threads at once: nothing crashes, nothing is lost.
import bz2, hashlib, lzma, os, sqlite3, tempfile, threading, time, zlib


def together(f, n=8):
    errors, start = [], threading.Barrier(n)
    def run(i):
        start.wait()
        try: f(i)
        except Exception as e: errors.append(f"{type(e).__name__}: {e}")
    ts = [threading.Thread(target=run, args=(i,)) for i in range(n)]
    for t in ts: t.start()
    for t in ts: t.join()
    return errors


made = []
def classes(i):
    for k in range(300):
        class Base:
            def f(self): return i
        class C(Base):
            x = k
            def f(self): return super().f() + self.x
        made.append(C().f() == i + k)
print("classes", together(classes), len(made), all(made))

h, block = hashlib.sha256(), b"x" * 65536
def feed(i):
    for _ in range(40): h.update(block)
print("sha256", together(feed), h.hexdigest() == hashlib.sha256(block * 320).hexdigest())
small = hashlib.md5()
def mixed(i):
    for _ in range(200): small.update(b"y" * (6400 if i % 2 else 64)); small.copy().hexdigest()
print("md5", together(mixed), small.hexdigest() == hashlib.md5(b"y" * (200 * 4 * 6464)).hexdigest())
data = os.urandom(1000) * 200
for name, make, back in (("bz2", bz2.BZ2Compressor, bz2.decompress), ("lzma", lzma.LZMACompressor, lzma.decompress)):
    c, out, lock = make(), [], threading.Lock()
    def squeeze(i):
        for _ in range(3):
            r = c.compress(b"z" * 100000)
            if r: out.append(r)
    print(name, together(squeeze), len(back(b"".join(out) + c.flush())))

with tempfile.TemporaryDirectory() as d:
    f = open(os.path.join(d, "out.txt"), "w")
    def write(i):
        for k in range(2000): f.write(f"{i}:{k}\n")
    print("write", together(write, 4)); f.close(); got = open(f.name).read().split(); print(len(got), len(set(got)))

    db = os.path.join(d, "t.db"); con = sqlite3.connect(db); con.execute("create table t(x)"); con.commit()
    begun = threading.Event()
    def writer():
        c = sqlite3.connect(db, isolation_level=None); c.execute("begin immediate"); c.execute("insert into t values(1)"); begun.set(); time.sleep(.3); c.execute("commit"); c.close()
    t = threading.Thread(target=writer); t.start(); begun.wait(); t0 = time.time()
    con.execute("insert into t values(2)"); con.commit(); t.join(); print("busy", time.time() - t0 < 30, con.execute("select count(*) from t").fetchone())
    ticks = []
    con.create_function("slow", 1, lambda v: (time.sleep(.01), v * 2)[1]); con.create_collation("back", lambda a, b: (a < b) - (a > b))
    class Total:
        def __init__(self): self.s = 0
        def step(self, v): self.s += v
        def finalize(self): return self.s
    con.create_aggregate("total2", 1, Total)
    def ticker():
        while not done: ticks.append(1); time.sleep(.002)
    done = False; t = threading.Thread(target=ticker); t.start()
    print(con.execute("select total2(slow(x)) from t, (values (1),(2),(3),(4),(5))").fetchall(), [r[0] for r in con.execute("select y from (select 'a' y union select 'c' union select 'b') order by y collate back")]); done = True; t.join(); print("others ran", len(ticks) > 1)
    con.create_function("bad", 0, lambda: 1 / 0)
    try: con.execute("select bad()").fetchall()
    except sqlite3.OperationalError as e: print(e)
    result = []
    def other():
        for f in (lambda: con.execute("select 1"), con.cursor, con.commit, con.close):
            try: f(); result.append("allowed")
            except sqlite3.ProgrammingError as e: result.append(str(e).split(" and ")[0].split("id")[0])
    t = threading.Thread(target=other); t.start(); t.join(); print(*result, sep="\n")
    free = sqlite3.connect(":memory:", check_same_thread=False); print("free", together(lambda i: free.execute("select 1"), 1)); free.close(); con.close()

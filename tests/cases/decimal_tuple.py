"""Decimal.as_tuple(), and what belongs to one thread only: contexts and the objects being shown."""
import contextvars
import threading
import time
from decimal import Decimal, DecimalTuple

for t in ("0", "-0", "1.50", "-123.456e10", "7e-30", "NaN", "-sNaN123", "Infinity", "-Infinity", "1" * 60 + ".5"):
    p = Decimal(t).as_tuple()
    print(p, type(p) is DecimalTuple, p.sign, p[1:], [type(x).__name__ for x in p], str(Decimal(p)) == str(Decimal(t)))
class D(Decimal):
    pass
print(D("4.2").as_tuple(), Decimal.as_tuple(D("1")), Decimal(5).as_tuple()._replace(exponent=2), D("1") == Decimal((0, (1,), 0)))
for f in (lambda: Decimal("1").as_tuple(1), lambda: Decimal.as_tuple()):
    try:
        f()
    except TypeError:
        print("TypeError")

var, gate, out = contextvars.ContextVar("v", default="none"), threading.Barrier(3), []
class Slow:
    def __init__(self, name): self.name = name
    def __repr__(self):
        time.sleep(0.01)
        return self.name
def work(name):
    var.set(name)
    gate.wait()
    seen = set()
    for _ in range(5):
        time.sleep(0.001)
        seen.add(var.get())
        seen.add(repr(shared))
        seen.add(repr([shared, Slow(name)]))
        seen.add(contextvars.copy_context().run(lambda: (var.set(name * 2), time.sleep(0.001), var.get())[2]))
    out.append((name, sorted(seen)))
shared = [Slow("s")]
threads = [threading.Thread(target=work, args=(n,)) for n in "ab"]
for t in threads: t.start()
gate.wait()
var.set("main")
for _ in range(10):
    assert repr(shared) == "[s]" and var.get() == "main"
for t in threads: t.join()
print(sorted(out), var.get())
class Deep:
    def __getattribute__(self, name):
        time.sleep(0.001)
        return object.__getattribute__(self, name)
    def __getattr__(self, name): return "asked " + name
d, got = Deep(), []
threads = [threading.Thread(target=lambda n=n: got.append([getattr(d, n + str(i)) for i in range(10)])) for n in "xy"]
for t in threads: t.start()
for t in threads: t.join()
print(sorted(got))

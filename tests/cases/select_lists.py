"""select.select(): what comes back, in which order, and what it refuses."""
import select, socket, threading, time

a, b = socket.socketpair()
c, d = socket.socketpair()


class Has:
    def __init__(self, s): self.s, self.asked = s, 0
    def fileno(self): self.asked += 1; return self.s.fileno()


def names(lists): return tuple([known.get(id(x), x if isinstance(x, str) else "number") for x in l] for l in lists)


h = Has(a)
known = {id(a): "a", id(b): "b", id(c): "c", id(d): "d", id(h): "h"}
print(names(select.select([a, c], [], [], 0)), names(select.select([a, c], [b, d], [a, b], 0)))
b.send(b"x")
print(names(select.select([c, a], [d, b, a], [], 0)), names(select.select([a, a], [], [], None)), names(select.select((a,), {b}, iter([]), 5)))
print(names(select.select([h], [h], [h], 1)), h.asked)
print(names(select.select([a.fileno()], [], [], 1.5)), names(select.select([], [a.fileno(), b], [])))
t = time.perf_counter(); print(names(select.select([c], [], [], 0.05)), time.perf_counter() - t > 0.03)
threading.Timer(0.05, lambda: d.send(b"later")).start()
print(names(select.select([c], [], [c], 10)), c.recv(10))


class Bad:
    def fileno(self): return "x"


class Negative:
    def fileno(self): return -1


for args in ([["x"], [], []], [[None], [], []], [[Bad()], [], []], [[-1], [], []], [[Negative()], [], []], [1, [], []], [[], None, []], [[], [], [], "x"], [[a], [], [], -1], [[a], [], []] * 2, [], [[a]], [[1.5], [], []], [[], [], ["y"], 0], [[a], [], [], float("nan")]):
    try: print(names(select.select(*args)))
    except Exception as e: print(type(e).__name__, e)
try: select.select(rlist=[], wlist=[], xlist=[], timeout=0)
except TypeError as e: print("no names")
s = socket.socket()
closed = socket.socket(); closed.bind(("127.0.0.1", 0)); port = closed.getsockname()[1]; closed.close()
s.setblocking(False)
try: s.connect(("127.0.0.1", port))
except OSError as e: print("connecting")
r, w, x = select.select([s], [s], [s], 10)
print("failed", bool(r or w or x), s.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR) != 0)
one = socket.create_server(("127.0.0.1", 0)); s2 = socket.socket(); s2.setblocking(False)
try: s2.connect(one.getsockname())
except OSError: pass
r, w, x = select.select([], [s2], [s2], 10); print("connected", len(w), len(x)); k = select.select([one], [], [], 10)[0][0].accept()[0]
s2.send(b"!", socket.MSG_OOB); r, w, x = select.select([], [], [k], 10); print("urgent", len(x))
k.close(); print("ended", names(select.select([s2], [], [], 10)) != ([], [], []))
for q in a, b, c, d, s, s2, one: q.close()
try: select.select([a], [], [], 0)
except ValueError as e: print(e)

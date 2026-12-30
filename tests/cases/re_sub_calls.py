# re.sub with a function, and what selectors say
import re
import selectors
import socket

log = []
def f(m): log.append((m.span(), m.group(), m.lastindex, m.pos, m.endpos)); return "<" + m.group().upper() + ">"
for p, s in ((r"\d+", "a1b22c333"), (r"x*", "axbxxc"), (r"(a)|(é)", "caé èaé"), (r"^", "l1\nl2"), (r"(?m)^", "l1\nl2"), (r"\b", "ab cd"), (r"zz", "none"), (r"", ""), (r"a|", "baac")):
    for count in (0, 1, 2): print(re.sub(p, f, s, count=count), re.subn(p, f, s, count=count)[1], end=" | ")
    print(log); log.clear()
print(re.sub(rb"\d", lambda m: b"[" + m[0] + b"]", b"a1b2"), re.sub(rb"\d", lambda m: bytearray(b"#"), bytearray(b"a1b2")), re.sub(rb"b", lambda m: b"-", memoryview(b"abc")))
print(re.sub("a", lambda m: None, "banana"), re.sub("a", lambda m: "", "banana"), re.sub("(a)(n)?", lambda m: str(m.groups()), "banana"), re.sub("q", 5 .__class__, "banana"))
class S(str): pass
r = re.sub("a", lambda m: S("x"), S("banana")); print(r, type(r)); r = re.sub("q", f, S("banana")); print(r, type(r))
nested = lambda m: re.sub("n", lambda k: k.group() + m.group(), "nn"); print(re.sub("a", nested, "banana"))
for g, s in ((lambda m: 5, "banana"), (lambda m: b"x", "banana"), (lambda m: 1 / 0, "banana"), (lambda m: "x", b"banana"), (lambda m: "x", 5), (lambda: "x", "banana")):
    try: print(re.sub("a", g, s))
    except Exception as e: print(type(e).__name__, e)
a = bytearray(b"a1b2")
def grow(m): a.extend(b"zz"); return b"-"
try: print(re.sub(rb"\d", grow, a))
except BufferError as e: print("BufferError", e)
try: re.sub("a", f, "aaa", count=-1); print(log)
except Exception as e: print(e)

sel = selectors.SelectSelector(); x, y = socket.socketpair(); u, v = socket.socketpair()
sel.register(x, selectors.EVENT_READ, "x"); sel.register(u, selectors.EVENT_READ | selectors.EVENT_WRITE, "u"); show = lambda t=0: print(sorted((k.data, e) for k, e in sel.select(t)))
show(); y.send(b"1"); show(1); v.send(b"2"); show(None); x.recv(1); show(-5); sel.modify(u, selectors.EVENT_READ, "u2"); show(); u.recv(1); show(0.01)
sel.unregister(x); y.close(); show(); sel.register(x, selectors.EVENT_READ, "closed"); show(1); sel.unregister(u); sel.unregister(x); sel.close()
for s in (x, u, v): s.close()

import hashlib, io, json, pickle, sys, traceback
def show(f, *a, **k):
    try: print(repr(f(*a, **k))[:160])
    except BaseException as e: print(type(e).__name__, str(e)[:160], repr(e.__context__)[:80], repr(e.__cause__)[:60])
def err(f):
    try: print(repr(f())[:160])
    except Exception as e: print(type(e).__name__, str(e)[:30])
# exceptions thrown into generators
def g():
    try: yield 1
    except ValueError: yield "caught"; raise KeyError("k")
    yield 2
def h():
    try: raise OSError("first")
    except OSError: yield 1
x = g(); next(x); print(x.throw(ValueError("v"))); show(next, x)
x = h(); next(x); show(x.throw, ValueError("v")); x = g(); show(x.throw, ValueError("early")); show(x.throw, TypeError); show(next, x)
def outer():
    try: 1 / 0
    except ZeroDivisionError:
        y = g(); next(y); y.throw(TypeError("in handler"))
show(outer)
def deleg(): yield from g()
x = deleg(); next(x); print(x.throw(ValueError)); show(x.throw, RuntimeError("r"))
# a list changed while it is sorted
l = [3, 1, 2]
def key(v): l.append(v); return v
show(l.sort, key=key); print(sorted(l)); l = [3, 1, 2]
def clear(v): l.clear(); return v
show(l.sort, key=clear); print(l); l = [3, 1, 2]
def boom(v):
    if v == 2: raise ValueError(v)
    return v
show(l.sort, key=boom); print(l); l = [3, 1, 2]; seen = []; l.sort(key=lambda v: (seen.append(len(l)), v)[1]); print(seen, l)
class T:
    def __init__(s, v): s.v = v
    def __lt__(s, o): m.append(1); return s.v < o.v
m = [T(2), T(1), T(3)]; show(m.sort); print(len(m))
# numbers with too many digits
big = "1" * 5000
show(int, big); show(json.loads, big); show(json.loads, "[" + big + "]"); show(lambda: len(str(10**5000))); show(lambda: json.dumps(10**5000)); show(lambda: len(f"{10**5000}")); show(lambda: "%d" % 10**5000); show(lambda: len(hex(10**5000))); sys.set_int_max_str_digits(6000); show(lambda: len(str(int(big)))); show(lambda: json.loads(big) % 7); sys.set_int_max_str_digits(4300); show(sys.set_int_max_str_digits, 5); print(sys.get_int_max_str_digits())
# hashlib
for a in (("md5", b"x"), ("nope",), ("sha256", "text"), ("sha3_256", b""), ("SHA1", b"a"), ("blake2b", b"x"), ("shake_128", b"y"), (5,)): err(lambda: hashlib.new(*a).name)
err(lambda: hashlib.new("sha256", b"x", usedforsecurity=False).hexdigest()); err(lambda: hashlib.new("sha256", b"x", wrong=1)); err(lambda: hashlib.md5(b"a", usedforsecurity=False).digest_size); err(lambda: hashlib.blake2b(b"a", digest_size=65)); err(lambda: hashlib.blake2b(b"a", digest_size=5, key=b"k", salt=b"s", person=b"p").hexdigest()); err(lambda: hashlib.shake_128(b"a").hexdigest(4)); err(lambda: hashlib.shake_128(b"a").digest(-1)); err(lambda: hashlib.sha256(None))
# damaged pickles
p = pickle.dumps({"a": [1, 2.5, "text", (None, True)], "b": {1, 2}, "c": 2**70})
def kind(b):
    try: pickle.loads(b); return "ok"
    except Exception as e: return type(e).__name__ + (": " + str(e) if type(e) in (pickle.UnpicklingError, EOFError) else "")
for i in range(0, len(p), 1): print(i, kind(p[:i]), end="; ")
print()
for b in (b"", b".", b"N", b"N.", b"(.", b"\x80\x09N.", b"\x80\x04K", b"\xff.", b"c\n\n.", b"I5x\n.", b"h\x05.", b"cos\nnope\n.", b"cnope\nx\n.", b"]K\x01.", b"e.", b"\x8c\x05ab.", b"S'a\n.", b"X\xff\xff\xff\xff.", b"R."): print(b, kind(b))

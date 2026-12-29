# What pickle refuses, functions of _pickle as attributes of a class, protocol 0.
import io, pickle, collections
def show(label, f, *a, **k):
    try: r = f(*a, **k)
    except Exception as e: print(label, type(e).__name__, e)
    else: print(label, r)
class REX:
    def __init__(self, r): self.r = r
    def __reduce_ex__(self, p): return self.r
class T:
    dumps, loads, dump, load = pickle.dumps, pickle.loads, pickle.dump, pickle.load
    def go(self): f = io.BytesIO(); self.dump([1], f); f.seek(0); return self.load(f), self.loads(self.dumps({1: 2}))
print(T().go())
for p in range(6):
    for r in ((list, (), None, []), (dict, (), None, None, []), (print, (), "state", None, None, 42), (list, 5), (5, ()), *(((list,), 5, (list, (), None, None, None, None, None)) if p > 3 else ())): show(p, pickle.dumps, REX(r), p)
class S0: __setstate__ = None
class R0: __reduce_ex__ = None
class M(type):
    def __eq__(self, o): return type(self) == type(o)
    __hash__ = None
class MC(metaclass=M): pass
for p in range(6):
    o = S0(); o.a = 1; d = pickle.dumps(o, p); show("setstate", pickle.loads, d); show("reduce", pickle.dumps, R0(), p); show("meta", lambda: pickle.loads(pickle.dumps(MC, p)) is MC)
for table in ({object: None}, collections.ChainMap({object: None})):
    k = pickle.Pickler(io.BytesIO()); k.dispatch_table = table; show("table", k.dump, object())
class PP(pickle.Pickler): reducer_override = None
show("override", PP(io.BytesIO()).dump, object())
class PI(pickle.Pickler):
    def persistent_id(self, o): return "" if o == "zero" else None
class PL(pickle.Unpickler):
    def persistent_load(self, pid): return ["loaded", pid]
for p in range(6): f = io.BytesIO(); PI(f, p).dump(["zero", "one"]); f.seek(0); show("persistent", PL(f).load)
class C:
    def __eq__(self, o): return self.__dict__ == o.__dict__
o = pickle.loads(b"(i__main__\nC\np0\n(dp1\nS'foo'\np2\nI1\nsS'bar'\np3\nI2\nsb."); print(o.__dict__, type(o) is C)
f = io.BytesIO(); f.close(); show("closed", pickle.dump, 1, f); show("closed", pickle.load, f); show("file", pickle.dump, 1, 5); show("file", pickle.load, 5); show("proto", pickle.dumps, 1, 9); show("str", pickle.loads, "a"); show("end", pickle.loads, b""); show("cut", pickle.loads, b"\x80\x04]")

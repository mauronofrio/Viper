"""Objects with many attributes: all found, in order, after deletions, with __dict__ taken and with __slots__."""
class C: kind = "class"; a3 = "hidden"
for n in (0, 1, 7, 8, 9, 10, 11, 12, 13, 16, 17, 40, 130):
    o = C(); names = [f"a{i}" for i in range(n)]
    for i, k in enumerate(names): setattr(o, k, i)
    assert [getattr(o, k) for k in names] == list(range(n)); missing = [k for k in (f"b{i}" for i in range(200)) if hasattr(o, k)]; print(n, missing, o.kind, getattr(o, "a3"), list(o.__dict__) == names)
    for k in names[::3]: delattr(o, k)
    print([getattr(o, k, None) for k in names][:14], [hasattr(o, k) for k in names].count(True)); o.late = 1; o.a0 = "again"; d = o.__dict__; d["by dict"] = 5; d["zz"] = 6; print(o.late, o.a0, o.zz, getattr(o, "by dict"), list(d)[-4:], len(vars(o))); del d["late"]; print(hasattr(o, "late"), o.a3)
class S:
    __slots__ = [f"s{i}" for i in range(20)] + ["__dict__"]
s = S(); s.s19 = 1; s.x = 2; s.s0 = 3; print(s.s19, s.x, s.s0, hasattr(s, "s5"), s.__dict__); del s.s19; print(hasattr(s, "s19"), s.x)
def f(): pass
for i in range(30): setattr(f, f"k{i}", i)
print(f.k29, f.k0, f.k8, hasattr(f, "k30"), f.__name__, sum(vars(f).values()))

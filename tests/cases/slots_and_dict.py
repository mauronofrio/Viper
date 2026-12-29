# Instances with both __slots__ and a __dict__: the values of the slots are not in __dict__.
import copy, pickle
class A: __slots__ = ("x", "y", "__dict__")
class B: __slots__ = ("x",)
class C(B): pass
class D(C): __slots__ = ("z",)
for k, names in ((A, "xyq"), (C, "xq"), (D, "xzq")):
    o = k()
    for i, n in enumerate(names): setattr(o, n, i)
    print(k.__name__, o.__dict__, vars(o), [getattr(o, n) for n in names]); d = o.__dict__
    d["w"] = 9; o.x = "new"; o.q = "own"; print(o.w, d, o.x, o.__dict__ is d); o.__dict__ = {"r": 1}; print(o.x, o.r, hasattr(o, "q"), o.__dict__)
    del o.x; print(hasattr(o, "x"), o.__dict__); o.x = 5; print(o.x, o.__dict__)
    try: del o.q
    except AttributeError as e: print(e)
    del o.__dict__; print(o.__dict__, o.x); o.r = 7
    for p in range(2, 6): c = pickle.loads(pickle.dumps(o, p)); print(p, c.x, c.r, c.__dict__, end="; ")
    c = copy.copy(o); c.r = 8; c.x = 6; print(c.x, c.__dict__, o.x, o.r, copy.deepcopy(o).__dict__, o.__reduce_ex__(2)[2], o.__getstate__(), sorted(n for n in dir(o) if n[:2] != "__"))
o = A(); d = o.__dict__; o.x = 1; o.y = 2; print(d, o.x, o.y); del o.y; print(d, hasattr(o, "y"), o.x); A.x.__set__(o, 3); A.y.__set__(o, 4); print(o.x, o.y, d); A.y.__delete__(o); print(hasattr(o, "y"))
for i in range(300): p = A(); p.__dict__["n"] = i; p.x = [p]; p.y = str(i)
print(p.n, p.y, p.x[0] is p, p.__dict__)

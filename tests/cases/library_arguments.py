# The arguments of deque, defaultdict, OrderedDict, array, the views of dicts and mappingproxy.
from collections import deque, defaultdict, OrderedDict
from array import array
from types import MappingProxyType as Proxy


def show(label, f):
    try: r = f()
    except Exception as e: print(label, type(e).__name__, e)
    else: print(label, type(r).__name__, r)


big = 10**30
for obj, name, args in [(deque([1]), "append", ()), (deque([1]), "rotate", (1, 2)), (deque([1]), "index", ()), (deque([1]), "insert", (1,)), (deque([1]), "__getitem__", ("a",)), (deque([1]), "__getitem__", (5,)),
                        (deque([1]), "__mul__", ("a",)), (deque([1]), "__add__", ([1],)), (deque([1]), "extend", (5,)), (deque(), "pop", ()), (deque([1]), "remove", (5,)), (deque([1]), "popleft", (1,)),
                        (array("b", [1]), "append", ()), (array("b", [1]), "append", ("a",)), (array("b", [1]), "append", (300,)), (array("b", [1]), "pop", (big,)), (array("b", [1]), "pop", (9,)), (array("b", [1]), "index", (1, "a")),
                        (array("b", [1]), "index", (1, -big, big)), (array("b", [1]), "index", (7,)), (array("b", [1]), "__len__", (1,)), (array("b", [1]), "__contains__", ()), (array("b", [1]), "__getitem__", ("a",)),
                        (array("b", [1]), "__getitem__", (big,)), (array("b", [1]), "tolist", (1,)), (array("b", [1]), "extend", (5,)), (array("b", [1]), "insert", (0,)), (array("b", [1]), "fromlist", (5,)),
                        (OrderedDict(), "popitem", ()), (OrderedDict(), "move_to_end", (1,)), (OrderedDict(a=1), "pop", ("b",)), (OrderedDict(a=1), "pop", ("b", 2)), (OrderedDict(a=1), "__ior__", ([("b", 2)],)),
                        (defaultdict(list), "__missing__", (1,)), (defaultdict(), "__missing__", (1,)), (defaultdict(list), "__or__", (5,)), (defaultdict(list), "__ior__", ([(1, 2)],))]:
    show(f"{type(obj).__name__}.{name}{args}:", lambda: getattr(obj, name)(*args))

show("factory", lambda: defaultdict(5))
o = OrderedDict([(1, 2), (3, 4)])
print(o.keys(), o.values(), o.items(), type(o.keys()).__name__, list(reversed(o.items())))
d = {1: 2, 3: 4}
print(d.keys() & [1, 9], d.keys() | (7,), d.keys() - iter([1]), d.keys() ^ {3, 5}, d.values().__eq__(d.values()), d.items() & [(1, 2)])
show("view & 5", lambda: d.keys() & 5)

p = Proxy(d)
print(p, repr(p), p | {5: 6}, {5: 6} | p, list(reversed(p)), len(p), 1 in p, p == d, p.get(9, "none"), p.copy())
show("Proxy()", lambda: Proxy(5)); show("Proxy item", lambda: p.__setitem__); show("|=", lambda: p.__ior__({1: 1}))
try: p[1] = 2
except TypeError as e: print(e)

for v in (object(), [1], {}, None, deque(), p):
    show("format", lambda: format(v, "x") if not isinstance(v, object().__class__) or type(v) is not object else "object")
a = array("i", range(6)); a[1:3] = array("i", [9]); print(a)
def zero(): a[::0] = array("i")
show("zero step", zero)

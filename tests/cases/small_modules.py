import copyreg
import io
import linecache
import operator
import os
import pickle
import tempfile
import weakref
import array


def show(f, *a, **k):
    try: print(repr(f(*a, **k)))
    except BaseException as e: print(type(e).__name__, e)


def fails(f, *a, **k):      # the words are those of C functions
    try: print(repr(f(*a, **k)))
    except (TypeError, ValueError) as e: print(type(e).__name__)


# operator
print(sorted(operator.__all__) == operator.__all__, len(operator.__all__), [n for n in operator.__all__ if not hasattr(operator, n)])
class A: pass
a = A(); a.name = "arthur"; a.child = A(); a.child.name = "t"; a.child.child = A(); a.child.child.name = "j"
print(operator.attrgetter("name")(a), operator.attrgetter("child.name", "child.child.name")(a))
fails(operator.attrgetter)
show(operator.attrgetter, 2)
fails(operator.attrgetter("name"))
fails(operator.attrgetter("name"), a, "x")
fails(operator.attrgetter("name"), a, surname="x")
show(operator.attrgetter("child."), a)
show(operator.attrgetter(".child"), a)
fails(operator.itemgetter)
fails(operator.itemgetter(2))
fails(operator.itemgetter(2), "abc", 3)
show(operator.itemgetter("n"), "abc")
show(operator.itemgetter(10), "abc")
fails(operator.methodcaller)
show(operator.methodcaller, 12)
fails(operator.methodcaller("upper"))
fails(operator.methodcaller("upper"), "a", 3)
fails(operator.methodcaller("upper"), "a", spam=3)
class B:
    def bar(self, f=42): return f
    def baz(*args, **kwargs): return kwargs["name"], kwargs["self"]
print(operator.methodcaller("bar", f=5)(B()), operator.methodcaller("baz", name="spam", self="eggs")(B()))
print(operator.methodcaller("a", 1, k=2), operator.attrgetter("a", "b.c"), operator.itemgetter(1, slice(2)))
for g in operator.methodcaller("bar", f=5), operator.itemgetter(1, 2), operator.attrgetter("a", "b"):
    for p in range(6): print(repr(pickle.loads(pickle.dumps(g, p))) == repr(g), end=" ")
print()
for f in "is_", "countOf", "indexOf", "concat", "length_hint", "setitem", "iadd", "index", "truth":
    show(getattr(operator, f))
    show(getattr(operator, f), 1, 2, 3, 4, 5)
show(operator.length_hint, [], "abc")
show(operator.length_hint, 5)
show(operator.concat, 13, 29)
show(operator.iconcat, 1, 0.5)
show(operator.indexOf, [1], 5)
fails(operator.countOf, None, 5)
show(operator.is_not, None)
show(operator.call, dict, a=1)

# linecache
d = tempfile.mkdtemp()
p = os.path.join(d, "t.py")
with open(p, "w") as f: f.write("a = 1\nb = 2\n\nc")
print([linecache.getline(p, i) for i in (-1, 0, 1, 2, 4, 5)], linecache.getlines(p), p in linecache.cache)
show(linecache.getline, p, 1.1)
linecache.clearcache()
print(linecache.cache, linecache.getline("no/file", 1), linecache.lazycache(p, None), linecache.lazycache("", {}))
with open(p, "w") as f: f.write("changed = 1\n")
linecache.checkcache(p)
print(linecache.getline(p, 1), linecache.updatecache(p))
class Loader:
    def get_source(self, name): return "l1\nl2 " + name
g = {"__name__": "mod", "__loader__": Loader()}
print(linecache.lazycache("x.py", g), linecache.getline("x.py", 2, g))
os.remove(p); os.rmdir(d)

# paths that cannot exist
for f in os.path.exists, os.path.isfile, os.path.isdir, os.path.lexists, os.path.islink, os.path.isjunction:
    for x in "\udfff", "\x00", b"\x00", b"\xff": show(f, x)
for f in os.path.getsize, os.path.getmtime, os.stat, os.listdir, os.remove, os.mkdir: fails(f, "a\0b")
print([repr(f("a\0b")).endswith("a\\x00b'") for f in (os.path.realpath, os.path.abspath)])
for f in os.path.commonprefix, os.path.commonpath: show(f, []); show(f, None); show(f, ["a", b"b"]); show(f, ["a", 5])
for f in os.path.join, os.path.split, os.path.basename, os.path.isabs, os.path.expanduser, os.path.expandvars: show(f, 5); show(f, None)
show(os.path.join, "a", b"b"); show(os.path.join, b"a", "b"); show(os.path.join, "a", 5)

# weak references to buffers
x = array.array("i", [1, 2])
r = weakref.ref(x)
print(r() is x)
b = pickle.PickleBuffer(b"foo")
r = weakref.ref(b)
print(r() is b)

# views of a dict
k = {1: 2, 3: 4}.keys()
print(type(k & {1}), type(k | {5}), type(k - {1}), type(k ^ {1}), type({1} & k), type(frozenset([1]) | k), k & [1], k | (9,))
show(type(k)); show(type({}.values())); show(type({}.items()), {})
show(hash, k); show(lambda: k - 5); show(lambda: k < 5)
print(hash(slice(1, 2)), hash(slice(None)), {slice(1, 2): 3}[slice(1, 2)])
show(hash, slice([], 2))

"""__getitem__ and __getattribute__ that raise, asked where a handler is near: same values, contexts and tracebacks."""
import functools
import threading
import traceback
from collections import OrderedDict, defaultdict
from collections.abc import Mapping


def trail(e):
    return type(e).__name__, str(e), [(f.name, f.lineno) for f in traceback.extract_tb(e.__traceback__)], e.__cause__, e.__suppress_context__


def tell(e):
    while e is not None:
        print("  ", trail(e))
        e = e.__context__


class KeyMissing(KeyError):
    pass


class Multi(dict):
    def __getitem__(self, key):
        try:
            values = super().__getitem__(key)
        except KeyError:
            raise KeyMissing(key)
        try:
            return values[-1]
        except IndexError:
            return []

    def get(self, key, default=None):
        try:
            val = self[key]
        except KeyError:
            return default
        return default if val == [] else val


class Folded(Mapping):
    def __init__(self, d): self.d = {k.lower(): (k, v) for k, v in d.items()}
    def __getitem__(self, key): return self.d[key.lower()][1]
    def __iter__(self): return iter(self.d)
    def __len__(self): return len(self.d)


class Odd:
    def __init__(self, how): self.how = how
    def __del__(self):
        try:
            Folded({})["gone"]
        except KeyError:
            pass
    def __getitem__(self, key):
        other = Odd2()
        if self.how == "stop": raise StopIteration(key)
        if self.how == "index": raise IndexError
        if self.how == "none": return None
        if self.how == "cause": raise KeyError(key) from ValueError("why")
        if self.how == "finally":
            try:
                raise KeyError(key)
            finally:
                self.how = "index"
        if self.how == "with":
            with threading.Lock():
                raise KeyError(key)
        if self.how == "deep": return self[key + "!"] if len(key) < 4 else {}[key]
        if self.how == "nested": return {"a": {}}["a"][key]
        if self.how == "text": return "abc"[key]
        raise ValueError(key)


class Odd2:
    def __del__(self):
        getattr(Asked(), "nothing", None)


class Asked:
    def __getattr__(self, name):
        raise AttributeError(name)


for key in "a", "b", "c":
    m = Multi(a=[1, 2], b=[])
    print(m.get(key, "default"), key in m)
    try:
        print(m[key])
    except KeyError as e:
        tell(e)

f = Folded({"A": 1})
print("a" in f, "x" in f, f.get("A"), f.get("x", 5), f.get("x"))
try:
    f["Zed"]
except KeyError as e:
    tell(e)
try:
    f[3]
except AttributeError as e:
    tell(e)

for how in "stop", "index", "none", "cause", "finally", "with", "deep", "nested", "text", "value":
    try:
        print(how, Odd(how)["k"])
    except (LookupError, StopIteration) as e:
        print(how)
        tell(e)
    except Exception as e:
        print(how, "other")
        tell(e)


def not_near(o, k):
    return o[k]

try:
    not_near(Multi(), "far")
except KeyError as e:
    tell(e)


class Missing(dict):
    def __missing__(self, key):
        if key == "no": raise KeyError("missing " + key)
        return "made " + key
    def __getitem__(self, key):
        try:
            return super().__getitem__(key)
        except KeyError as e:
            return "caught", str(e)


class Under(Missing):
    def __getitem__(self, key):
        try:
            return "under", super().__getitem__(key)
        except KeyError:
            return "never"


print(Missing()["x"], Missing()["no"], Under()["no"], Missing(x=1)["x"])


class Ordered(OrderedDict):
    def __getitem__(self, key):
        try:
            return super().__getitem__(key)
        except (KeyError, TypeError) as e:
            return type(e).__name__, str(e)


class Lists(defaultdict):
    def __getitem__(self, key):
        try:
            return super().__getitem__(key)
        except KeyError as e:
            return "none", str(e)


class Row(list):
    def __getitem__(self, key):
        try:
            return super().__getitem__(key)
        except (IndexError, TypeError) as e:
            return type(e).__name__, str(e)


print(Ordered(a=1)["a"], Ordered()["b"], Ordered()[[]], Lists(list)["q"], Lists(None)["q"], Row([1])[0], Row()[4], Row()["a"])


class Cached:
    @functools.lru_cache
    def __getitem__(self, key): raise KeyError(key)


class Wrapped:
    def __getitem__(self, key): raise KeyError(key)
    __getitem__ = functools.wraps(__getitem__)(lambda self, key, f=__getitem__: f(self, key))


class Static:
    __getitem__ = staticmethod(lambda key: {}[key])


class Given:
    def __getitem__(self, key): yield {}[key]


for o in Cached(), Wrapped(), Static():
    for _ in range(2):
        try:
            o["k"]
        except KeyError as e:
            print(type(o).__name__, repr(e), e.__context__)
try:
    list(Given()["k"])
except KeyError as e:
    print("generator", repr(e))


# --- __getattribute__
class Lazy:
    wrapped = None
    def __init__(self, x): self.__dict__["wrapped"] = x
    def __getattribute__(self, name):
        if name == "wrapped":
            return super().__getattribute__(name)
        value = super().__getattribute__(name)
        if not getattr(value, "_mask", True):
            raise AttributeError
        return value
    def __getattr__(self, name): return getattr(self.wrapped, name)
    def hidden(self): return "never"
    hidden._mask = False
    @property
    def broken(self): raise AttributeError("in the property")
    @property
    def wrong(self): raise ValueError("in the property")


class Behind:
    here = "here"
    def hidden(self): return "behind"
    broken = "from behind"


z = Lazy(Behind())
print(z.here, z.hidden(), z.broken, z.wrapped.here, hasattr(z, "no"), getattr(z, "no", 1))
for name in "no", "wrong":
    try:
        getattr(z, name)
    except (AttributeError, ValueError) as e:
        tell(e)


class Strict:
    def __getattribute__(self, name):
        value = super().__getattribute__(name)
        return value


class Guarded:
    x = 1
    def __getattribute__(self, name):
        if name == "secret":
            raise AttributeError("secret!")
        return super().__getattribute__(name)


for o, name in (Strict(), "no"), (Guarded(), "secret"), (Guarded(), "no"), (Guarded(), "x"):
    print(hasattr(o, name), getattr(o, name, "default"))
    try:
        getattr(o, name)
    except AttributeError as e:
        tell(e)
        print("  ", e.name, type(e.obj).__name__)

try:
    raise ValueError("before")
except ValueError:
    try:
        Multi()["q"]
    except KeyError as e:
        tell(e)
    print(z.here, z.hidden())


def work(n, out):
    m, f, z = Multi(), Folded({}), Lazy(Behind())
    for i in range(3000):
        assert m.get(i) is None and f.get("a", i) == i and z.here == "here" and "x" not in f and not hasattr(z, "no")
    out.append(n)

out = []
threads = [threading.Thread(target=work, args=(i, out)) for i in range(4)]
for t in threads: t.start()
for t in threads: t.join()
print(sorted(out))


# --- an exception that the question does not expect passes through
class Crossed:
    def __init__(self, o): self.o = o
    def __getitem__(self, key): return getattr(self.o, key)
    def __getattr__(self, name): return self.o[name]


class Both(dict):
    def __getitem__(self, key): return getattr(self, "at_" + key)
    def __getattr__(self, name): raise AttributeError(name)


for o in Crossed(Asked()), Crossed({}), Both():
    try:
        print(o["k"])
    except (KeyError, TypeError) as e:
        print("key", type(e).__name__)
    except AttributeError as e:
        tell(e)
        print("  ", e.name, type(e.obj).__name__)
    try:
        print(getattr(o, "zz", "default"))
    except (KeyError, TypeError) as e:
        tell(e)
    try:
        print(o.zz)
    except AttributeError as e:
        tell(e)
    except (KeyError, TypeError) as e:
        print("key", e)


def joined(pairs):
    out = {}
    for k, v in pairs:
        try: out[k] += "," + v
        except KeyError: out[k] = v
    return out


def added(l, i):
    try: l[i] += 1
    except IndexError as e: return str(e), e.__traceback__.tb_lineno > 0
    except TypeError as e: return "type", str(e)
    else: return l


def order(d, k):
    seen = []
    def say(x): seen.append(x); return x
    try: d[say(k)] += say("value")
    except KeyError as e: seen.append(e.args)
    return seen


print(joined([("a", "1"), ("b", "2"), ("a", "3")]), added([1, 2], 1), added([1], 5), added((1,), 0), added([None], 0), added((), 0), order({}, "k"), order({"k": "v"}, "k"))

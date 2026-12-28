# methods of a built-in base satisfy the abstract ones that come later in the MRO
import collections.abc as abc, time, logging, io


class CallbackDict(dict): pass
class Mixin(abc.MutableMapping):
    @property
    def permanent(self): return self.get("_p", False)
    @permanent.setter
    def permanent(self, v): self["_p"] = bool(v)


class S(CallbackDict, Mixin): modified = False


s = S(a=1); s.permanent = True; print(dict(s), s["a"], len(s), list(s), s.permanent, isinstance(s, abc.MutableMapping))
class L(list, abc.Sequence): pass
class T(tuple, abc.Hashable): pass
print(L([1, 2]), T((1,)))
class Bad(Mixin, dict): pass
for c in (Bad, Mixin):
    try:
        c()
    except TypeError as e:
        print(e)


class Up(dict):
    def __setitem__(self, k, v): super().__setitem__(k, v * 2)
    def __contains__(self, k): return super().__contains__(k)
class Both(Up, Mixin): pass
b = Both(); b["x"] = 4; b.update(y=1); print(dict(b), "x" in b, b.pop("x"), len(b))


class M(str):
    def __repr__(self): return f"M({super().__repr__()})"
    def __str__(self): return str.__str__(self)
    def __html__(self): return self
    def join(self, it): return self.__class__(super().join(it))


m = M("<b>"); print(m, repr(m), str(m), f"{m}", "%s" % m, "".join([m, m]), M("").join([m, "x"]), type(str(m)).__name__, m + "z", "{}".format(m), format(m), m.__str__(), str.__str__(m), str.__format__(m, ">5"), object.__str__(m))


class F:
    conv = time.gmtime
    conv2 = staticmethod(time.localtime)
    size = len


print(F().conv(0)[:3], F().size([1, 2]), F().conv2(0)[0] in (1969, 1970))
out = io.StringIO(); h = logging.StreamHandler(out); f = logging.Formatter("%(asctime)s %(levelname)s %(message)s"); f.converter = time.gmtime; h.setFormatter(f)
log = logging.getLogger("t"); log.addHandler(h); log.warning("hi %d", 3)
print(out.getvalue()[24:], len(logging.Formatter("%(asctime)s").format(logging.makeLogRecord({"created": 0.5, "msecs": 500}))))

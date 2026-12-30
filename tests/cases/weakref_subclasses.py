import weakref, dataclasses, zlib, typing, sys, inspect, unicodedata, ast
from unittest import mock
def t(n, f):
    try: print(n, f())
    except BaseException as e: print(n, type(e).__name__, str(e)[:170])
class O: pass
o = O()
class MR(weakref.ref):
    def __init__(self, ob, callback=None, value=42): super().__init__(ob, callback); self.value = value
m = MR(o, value=24); print(m() is o, m.value, isinstance(m, weakref.ref)); r1 = weakref.ref(o); print(r1 is m, weakref.ref(o) is r1, weakref.getweakrefcount(o), weakref.getweakrefs(o)[0] is r1)

class S2(weakref.ref): __slots__ = "a", "b"
s = S2(o); s.a = 1; print(s.a, hasattr(s, "b")); t("nodict", lambda: s.__dict__)
@dataclasses.dataclass(slots=True, weakref_slot=True)
class A: a: int
a = A(1); r = weakref.ref(a); print(a.__weakref__ is r, A.__slots__); print(o.__weakref__ is r1); p = O(); print(p.__weakref__)
t("zd", lambda: zlib._ZlibDecompressor(b"ASDA")); t("zd2", lambda: zlib._ZlibDecompressor(-15, "notbytes"))
# mock
class M:
    def __call__(self): return 1
t("dunder call", lambda: type(mock.MagicMock().__call__(3)).__name__); c = mock.MagicMock(); c.__call__(1, a=2); print(c.mock_calls, mock.call.foo.__call__(1), mock.call.__call__(2))
print(mock.ANY == 5, [mock.ANY, 1] == [2, 1], mock.call(mock.ANY) == mock.call(3), mock.call(3) == mock.call(mock.ANY)); w = mock.Mock(); w(1); w.assert_called_with(mock.ANY); w.method(O()); print(w.mock_calls == [mock.call(mock.ANY), mock.call.method(mock.ANY)])
t("autobuiltin", lambda: type(mock.create_autospec([].append)(1)).__name__); t("autolen", lambda: type(mock.create_autospec(len)(1)).__name__); t("autodict", lambda: sorted(mock.create_autospec(dict)({}).__dict__)[:0])
class Outer:
    class Inner:
        def f(self): "doc"
t("nested", lambda: type(mock.create_autospec(Outer).Inner.f).__name__)
# typing
t("any", lambda: typing.Any()); 
def sub(b):
    class X(b): pass
for b in (typing.Any, typing.ParamSpec, typing.TypeVar, typing.TypeVarTuple, typing.TypeAliasType, typing.NoDefault, typing.Union, typing.Optional[int], typing.ParamSpecArgs, typing.List, typing.TypeVar("T")): t("sub " + str(b)[:20], lambda: sub(b))
t("nda", lambda: setattr(typing.NoDefault, "foo", 1)); print(repr(typing.List[list["C2"]]))
class NN(typing.NamedTuple):
    a: int
print(dataclasses.make_dataclass("C", [])().__doc__)

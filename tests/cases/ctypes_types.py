import sys
if sys.platform != "win32":
    print("only Windows"); raise SystemExit
import ctypes, copy
from ctypes import *
from ctypes import wintypes as w


def attempt(f, *a):
    try:
        return f(*a)
    except Exception as e:
        return type(e).__name__, str(e)


print([(t.__name__, sizeof(t), alignment(t)) for t in (c_byte, c_ubyte, c_short, c_int, c_long, c_longlong, c_size_t, c_float, c_double, c_longdouble, c_bool, c_char, c_wchar, c_char_p, c_void_p, py_object)])
print(c_int(5), c_int(2**33 + 7).value, c_ubyte(-1), c_short(70000).value, c_float(0.1).value, c_double(2), c_bool(3), c_char(b"x"), c_char(65), c_wchar("è"), c_void_p(None).value, c_void_p(0), c_void_p(12).value, c_longlong(-1).value, c_ulonglong(-1).value, bool(c_int(0)), bool(c_int(1)))
for t, v in ((c_int, "a"), (c_int, 1.5), (c_char, b"ab"), (c_char, 300), (c_wchar, "ab"), (c_wchar, b"a"), (c_double, "x"), (c_char_p, 1.5), (c_char_p, "s"), (c_wchar_p, b"s"), (c_void_p, "x")):
    print(t.__name__, repr(v), attempt(t, v))
i = c_int(3); i.value += 4; print(i, i.value)
s = c_char_p(b"hello"); print(s.value, c_wchar_p("wörld").value, c_char_p().value, c_char_p(None).value)


class P(Structure):
    _fields_ = [("x", c_int), ("y", c_double), ("tag", c_char * 5), ("name", c_wchar * 4), ("next", c_void_p)]


p = P(1, 2.5, b"ab", "wx")
print(sizeof(P), P.x, P.y, P.name.offset, P.tag.size, p.x, p.y, p.tag, p.name, p.next, P(y=3).y, P().x)
p.x = -7; p.tag = b"12345"; p.name = "abcd"; print(p.x, p.tag, p.name)
print(attempt(setattr, p, "tag", b"123456"), attempt(setattr, p, "name", "abcde"), attempt(setattr, p, "x", "s"), attempt(P, 1, 2, 3, 4, 5, 6), attempt(lambda: P(1, x=2)), attempt(P, 1, "z"))


class Base(Structure): _fields_ = [("a", c_byte), ("b", c_short)]
class Derived(Base): _fields_ = [("c", c_longlong), ("d", Base), ("arr", c_int * 3)]
class Packed(Structure): _pack_ = 1; _fields_ = [("a", c_byte), ("b", c_int), ("c", c_double)]
class U(Union): _fields_ = [("i", c_uint), ("b", c_ubyte * 4), ("f", c_float)]
class Bits(Structure): _fields_ = [("a", c_uint, 3), ("b", c_uint, 7), ("c", c_uint, 30), ("d", c_ubyte, 4), ("e", c_ubyte, 5), ("s", c_int, 4), ("z", c_ushort)]
class Anon(Structure): _anonymous_ = ["u"]; _fields_ = [("k", c_int), ("u", U)]
class Big(BigEndianStructure): _fields_ = [("h", c_ushort), ("i", c_uint), ("d", c_double)]


d = Derived(1, 2, 3, (4, 5), (7, 8, 9)); print(sizeof(Derived), d.a, d.b, d.c, d.d.a, d.d.b, list(d.arr), Derived.arr.offset)
inner = d.d; inner.b = 77; print(d.d.b, sizeof(Packed), Packed.c.offset, bytes(Packed(1, 2, 0.5)))
u = U(f=1.0); print(hex(u.i), list(u.b), sizeof(U)); u.b[3] = 0; print(u.f != 1.0)
b = Bits(5, 100, 2**30 - 1, 9, 31, -3, 500); print(sizeof(Bits), b.a, b.b, b.c, b.d, b.e, b.s, b.z, Bits.b, Bits.z); b.a = 12; print(b.a, b.b)
a = Anon(1); a.i = 0x3F800000; print(a.f, a.u.f, list(a.b), sizeof(Anon))
g = Big(1, 2, 1.0); print(bytes(g), g.h, g.i, g.d)


class Node(Structure): pass


Node._fields_ = [("v", c_int), ("next", POINTER(Node))]
n2 = Node(2); n1 = Node(1, pointer(n2)); print(n1.next.contents.v, n1.next[0].v, bool(n2.next), attempt(lambda: n2.next.contents))
n1.next.contents.v = 20; print(n2.v)
A = c_int * 5; x = A(1, 2, 3); print(A, list(x), len(x), x[-1], x[1:4], x[::-2], attempt(lambda: x[5]), attempt(lambda: A(*range(6))), sum(x)); x[1:3] = 8, 9; x[4] = -1; print(list(x), attempt(lambda: x.__setitem__(9, 1)))
m = (c_int * 2 * 3)((1, 2), (3, 4), (5, 6)); print([list(r) for r in m], sizeof(m), type(m).__name__); m[1][0] = 30; print(m[1][0])
buf = create_string_buffer(b"hello", 10); print(buf.value, buf.raw, len(buf), buf[1], buf[1:3], sizeof(buf)); buf.value = b"yo"; print(buf.raw, attempt(setattr, buf, "value", b"x" * 11)); buf[0] = b"Y"; buf[1] = 79; print(buf.value)
ub = create_unicode_buffer("ciao", 6); print(ub.value, ub[0], ub[1:3], sizeof(ub)); ub.value = "è!"; print(ub.value)
q = pointer(c_int(5)); print(q.contents, q[0], type(q).__name__, bool(q), bool(POINTER(c_int)())); q[0] = 6; print(q.contents.value, POINTER(c_int) is type(q)); q.contents = c_int(9); print(q[0])
y = (c_short * 3)(1, 2, 3); qs = cast(y, POINTER(c_short)); print(qs[2], qs[:3], cast(y, c_void_p).value == addressof(y)); qs[1] = 50; print(list(y))
print(cast(b"text", c_char_p).value, string_at(buf, 2), wstring_at(ub), string_at(addressof(buf)), attempt(cast, y, c_int))
r = c_int(1); r2 = c_int.from_address(addressof(r)); r2.value = 44; print(r, attempt(pointer, 3), attempt(byref, 3))
ba = bytearray(b"\1\0\0\0\2\0\0\0"); v = (c_int * 2).from_buffer(ba); v[1] = 258; print(ba, list(v), c_int.from_buffer_copy(b"\5\0\0\0rest").value, attempt(c_int.from_buffer_copy, b"ab"), attempt(c_int.from_buffer, b"abcd"), attempt(c_int.from_buffer, bytearray(3)), c_short.from_buffer(ba, 4).value)
memmove(buf, b"MOVED", 5); print(buf.value); memset(buf, ord("z"), 3); print(buf.value, bytes(y), bytearray(p)[:4], memoryview(buf).nbytes)
import io, tempfile
with tempfile.TemporaryFile() as f: f.write(b"0123456789"); f.seek(2); big = create_string_buffer(6); print(f.readinto(big), big.raw, io.BytesIO(b"xyz").readinto(big), big.raw)
print(isinstance(x, Array), issubclass(P, Structure), attempt(lambda: Structure()), attempt(lambda: type("E", (Structure,), {"_fields_": [("a", int)]})), attempt(lambda: type("E", (Structure,), {"_fields_": [("a", c_double, 3)]})), attempt(sizeof, 3), attempt(lambda: c_int * -1))


class MyInt(c_int):
    def double(self): return self.value * 2


class H(Structure): _fields_ = [("m", MyInt)]


print(H(MyInt(4)).m.double(), H(5).m.value, w.DWORD is c_ulong, w.HANDLE, sizeof(w.WIN32_FIND_DATAW), sizeof(w.MSG), w.VARIANT_BOOL(True), sizeof(w.VARIANT_BOOL), copy.copy(c_int(8)).value, py_object([1, 2]).value)

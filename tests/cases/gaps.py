import random, collections, contextlib, io, sys, hashlib, math, functools, string, uuid, hmac, enum, logging, configparser, operator
r = random.Random(7); print(r.random(), r.randint(1, 50), r.choice("abc"), r.gauss(0, 1), r.sample(range(50), 3)); s = r.getstate(); a = r.random(); r.setstate(s); print(a == r.random())
random.seed("ciao"); print(random.random()); random.seed(3); x = random.Random(3); print(random.random() == x.random(), random.gammavariate(2, 1), random.betavariate(1, 2), random.randbytes(3), random.triangular(), random.expovariate(2), random.paretovariate(3), random.lognormvariate(0, 1))
for h in ("md5", "sha1", "sha256", "sha512", "sha224", "sha384"): print(h, hashlib.new(h, b"hello" * 50).hexdigest())
m = hashlib.sha256(); m.update(b"a"); m.update(b"b"); print(m.hexdigest() == hashlib.sha256(b"ab").hexdigest(), m.digest_size, hmac.new(b"k", b"msg", "sha256").hexdigest(), uuid.uuid5(uuid.NAMESPACE_DNS, "x.it"), len(str(uuid.uuid4())))
b = io.StringIO()
with contextlib.redirect_stdout(b): print("hidden"); sys.stdout.write("w")
print(repr(b.getvalue()))
class U(collections.UserDict):
    def __setitem__(s, k, v): super().__setitem__(k.upper(), v)
u = U(a=1); u["b"] = 2; print(u, len(u), "A" in u, dict(u)); l = collections.UserList([3, 1]); l.append(2); l.sort(); print(l, l + [9], collections.UserString("ab").upper())
print(string.Template("$a ${b} $$").substitute(a=1, b=2), string.capwords("ab cd"), int.from_bytes(b"\x01\x02", "big"), int.from_bytes(b"\xff\xfe", "little", signed=True), float.fromhex("0x1.8p1"), (0.1).hex())
print(b"ab cd".title(), b"ab".center(6, b"*"), b"Ab".isalpha(), b"a1".upper(), b"7".zfill(3), slice(1, None, 2).indices(5), math.ulp(1.0), math.nextafter(1.0, 2.0), math.remainder(7, 4), math.sumprod([1, 2], [3, 4]), math.fma(2.0, 3.0, 1.0))
ba = bytearray(b"abc"); ba.reverse(); ba.pop(); ba.insert(0, 65); print(ba, operator.indexOf([1, 2], 2), operator.concat("a", "b"))
@functools.singledispatch
def f(x): return "obj"
@f.register
def _(x: int): return "int"
@f.register(list)
def _(x): return "list"
print(f(1), f([]), f("s"))
class S:
    @functools.singledispatchmethod
    def g(self, x): return "o"
    @g.register(int)
    def _(self, x): return "i"
    p = functools.partialmethod(g, 3)
print(S().g(1), S().g("a"), S().p())
class C(contextlib.ContextDecorator):
    def __enter__(self): print("in")
    def __exit__(self, *a): print("out")
@C()
def deco(): print("body")
deco()
with contextlib.ExitStack() as st: st.callback(print, "cb"); st.push(lambda *a: print("push"))
@enum.unique
class E(enum.Enum): A = 1; B = enum.auto()
print(E.B.value, [e.name for e in E], E.__members__["A"])
try: 
    @enum.unique
    class E2(enum.Enum): A = 1; B = 1
except ValueError as e: print(e)
log = logging.getLogger("app"); hd = logging.StreamHandler(sys.stdout); hd.setFormatter(logging.Formatter("%(levelname)s:%(name)s:%(message)s")); log.addHandler(hd); log.setLevel(logging.INFO); log.info("hi %d", 5); log.debug("no"); log.warning("w")
try: 1 / 0
except ZeroDivisionError: log.error("boom %s", "x")
cp = configparser.ConfigParser(); cp.read_string("[a]\nx = 1\ny: due\n[b]\nz=%(q)s!\nq=5\n"); print(cp.sections(), cp["a"]["x"], cp.getint("a", "x"), cp.get("b", "z"), cp.has_option("a", "k"), dict(cp["a"]))

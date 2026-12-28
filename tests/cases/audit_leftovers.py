import array, codecs, gc, pkgutil, struct, sys, threading, time, weakref, zlib
def show(f, *a, **k):
    try: r = f(*a, **k)
    except Exception as e: print(type(e).__name__, str(e)[:160]); return
    print(repr(r)[:200])
for n in ("os.path:join", "os.path.join", "os", "collections:OrderedDict.fromkeys", "nope_nope", "os.nope", "os:nope", "", "1a", "os:", ":os", "a b"): print(n, end=" "); show(lambda: getattr(pkgutil.resolve_name(n), "__name__", None))
# zlib with a dictionary
d = b"hello world, hello viper"; text = b"hello viper, hello world, hello again" * 3
for w in (15, -15, 9):
    c = zlib.compressobj(9, zlib.DEFLATED, w, zdict=d); z = c.compress(text) + c.flush(); print(w, len(z) < len(zlib.compress(text, 9)) + 6); show(lambda: zlib.decompressobj(w, zdict=d).decompress(z) == text)
c = zlib.compressobj(zdict=d); z = c.compress(text) + c.flush(); show(lambda: zlib.decompressobj().decompress(z)); show(lambda: zlib.decompressobj(zdict=b"other").decompress(z)); show(lambda: zlib.decompress(z)); show(zlib.compressobj, zdict="x"); o = zlib.decompressobj(zdict=bytearray(d)); print(o.decompress(z, 10), len(o.unconsumed_tail) > 0, o.eof)
k = c.copy() if 0 else zlib.compressobj(zdict=d); k.compress(b"abc"); q = k.copy(); print(k.flush() == q.flush())
# Asian codecs and error handlers
codecs.register_error("mark", lambda e: ("<%s>" % (e.object[e.start:e.end].hex() if isinstance(e, UnicodeDecodeError) else ascii(e.object[e.start:e.end])), e.end))
codecs.register_error("bytes", lambda e: (b"\x21", e.end))
for name in ("shift_jis", "euc_jp", "gbk", "gb18030", "big5", "euc_kr", "cp932", "cp949"):
    for s in ("日本語", "aé한\U0001f600z", "中文字\ud800"):
        for e in ("strict", "ignore", "replace", "xmlcharrefreplace", "backslashreplace", "namereplace", "mark", "bytes", "surrogateescape", "nope"): print(name, ascii(s), e, end=" "); show(s.encode, name, e)
    for b in (b"\x93\xfa\x96", b"a\xff\xfeb\x81", b"\xb0\xa1\xc4", b"\x80 \xa0", b"\x1b$B\x46|\x1b(B!", b"~{VPND~}x", b"\x810\x810"):
        for e in ("strict", "ignore", "replace", "backslashreplace", "mark", "surrogateescape"): print(name, b, e, end=" "); show(b.decode, name, e)
    i = codecs.getincrementaldecoder(name)("replace"); print([i.decode(bytes([x])) for x in "日本한中a".encode(name, "ignore")], ascii(i.decode(b"", True)))
# half precision
for v in (0.0, -0.0, 1.0, 65504.0, 65519.99, 6e-8, 2.9e-8, 5.96e-8, float("inf"), float("nan"), 1 / 3, 2049.0, 2051.0, 0.00006103515625, 0.000060975552): print(v, struct.pack("<e", v).hex(), struct.unpack("<e", struct.pack("<e", v)))
for v in (65520.0, 1e300, "x", 10**400): show(struct.pack, "e", v)
for i in range(0, 65536, 97): x = struct.unpack("<e", struct.pack("<H", i))[0]; print(x, end=" ") if i % 11 == 0 else None
print()
for t in "bBhHiIlLqQfd": a = array.array(t, [1, 2, 3]); a.byteswap(); print(t, a.tobytes().hex()); a.byteswap(); print(a.tolist() == [1, 2, 3])
for f in "efd": show(struct.pack, f, 10**400)
# audit hooks
seen = []; on = True
def hook(name, args):
    if on and name.startswith("viper."): seen.append((name, args))
    if on and name == "viper.stop": raise RuntimeError("stopped")
sys.addaudithook(hook); sys.audit("viper.one", 1, "x"); sys.audit("viper.two"); show(sys.audit, "viper.stop", 5); show(sys.audit); show(sys.audit, 5); print(seen)
def again(n, a):
    if on and n == "viper.x": seen.append("again")
sys.addaudithook(again); sys.audit("viper.x"); print(seen[-2:]); on = False
# repr in several threads at once
class Slow:
    def __repr__(self): time.sleep(.02); return "slow"
shared = [Slow(), {"a": Slow()}]; out = []; ts = [threading.Thread(target=lambda: out.append(repr(shared))) for _ in range(6)]
for t in ts: t.start()
for t in ts: t.join()
print(set(out)); shared.append(shared); print(repr(shared))
# cycles through iterators and small objects
class Node: pass
def cycle(make):
    n = Node(); n.x = make(n); r = weakref.ref(n); del n; gc.collect(); return r() is None
for name, f in (("map", lambda n: map(n.__class__, [n])), ("filter", lambda n: filter(None, [n])), ("zip", lambda n: zip([n], [n])), ("enumerate", lambda n: enumerate([n])), ("reversed", lambda n: reversed([n])), ("slice", lambda n: slice(n)), ("iter", lambda n: iter([n])), ("dict values", lambda n: {1: n}.values()), ("dict iter", lambda n: iter({1: n}.items())),
                ("bound", lambda n: [n].append), ("lambda", lambda n: lambda: n), ("callable iter", lambda n: iter(lambda: n, 0)), ("property", lambda n: property(lambda s: n)), ("static", lambda n: staticmethod(lambda: n)), ("exception", lambda n: ValueError(n)), ("set iter", lambda n: iter({n})), ("tuple", lambda n: (n,)), ("super", lambda n: super(Node, n)), ("class", lambda n: type("T", (), {"n": n}))): print(name, cycle(f))
import collections, functools, itertools
for name, f in (("deque", lambda n: collections.deque([n])), ("deque iter", lambda n: iter(collections.deque([n]))), ("partial", lambda n: functools.partial(print, n)), ("defaultdict", lambda n: collections.defaultdict(lambda: n)), ("lru", lambda n: functools.lru_cache(lambda: n)), ("OrderedDict", lambda n: collections.OrderedDict(a=n)), ("Counter", lambda n: collections.Counter({1: n}))): print(name, cycle(f))

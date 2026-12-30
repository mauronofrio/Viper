import weakref, zlib, threading, csv, io, locale, binascii, gc
def t(n, f):
    try: print(n, f())
    except BaseException as e: print(n, type(e).__name__, e)
class C:
    def __truediv__(s, o): return 42
    def __rtruediv__(s, o): return 21
    def __floordiv__(s, o): return 43
    def __rfloordiv__(s, o): return 22
    def __matmul__(s, o): return 1729
    def __rmatmul__(s, o): return -163
    def __imatmul__(s, o): return 561
    def __ifloordiv__(s, o): return 7
c = C(); cb = lambda r: None
t("ref same", lambda: weakref.ref(c) is weakref.ref(c))
r1 = weakref.ref(c); r2 = weakref.ref(c, cb); r3 = weakref.ref(c); print(r1 is r3, r1 is r2, weakref.getweakrefcount(c), len(weakref.getweakrefs(c)))
p1 = weakref.proxy(c); p2 = weakref.proxy(c, cb); p3 = weakref.proxy(c); print(p1 is p3, p1 is p2, weakref.getweakrefcount(c))
class R(weakref.ref): pass
print(R(c) is R(c), R(c) is r1); print(r2.__callback__ is cb, r1.__callback__)
t("setcb", lambda: setattr(r1, "__callback__", None))
p = weakref.proxy(c); t("div", lambda: (p / 5, 5 / p, p // 5, 5 // p, p @ 5, 5 @ p))
def im():
    q = weakref.proxy(c); q @= 5; return q
t("imat", im)
def dead():
    x = C(); r = weakref.ref(x, cb); q = weakref.proxy(x); del x; gc.collect(); return r(), r.__callback__, repr(r)[:12], repr(q)[:12]
t("dead", dead)
class N:
    def __iter__(s): return lambda: 1
class N2:
    def __iter__(s): return weakref.proxy(cb)
n2 = N2(); t("iter", lambda: next(weakref.proxy(cb))); t("iter2", lambda: list(weakref.proxy(n2)))
data = b"some data to compress " * 50
def cc():
    o = zlib.compressobj(); a = o.compress(data[:300]); o2 = o.copy(); x = a + o.compress(data[300:]) + o.flush(); y = a + o2.compress(b"zz") + o2.flush(); return zlib.decompress(x) == data, zlib.decompress(y) == data[:300] + b"zz"
t("ccopy", cc)
def dc():
    z = zlib.compress(data); o = zlib.decompressobj(); a = o.decompress(z[:20]); o2 = o.copy(); return a + o.decompress(z[20:]) + o.flush() == data, a + o2.decompress(z[20:]) + o2.flush() == data
t("dcopy", dc)
def bad(k):
    def f():
        o = zlib.compressobj() if k else zlib.decompressobj()
        if k: o.compress(data); o.flush()
        else: o.decompress(zlib.compress(data)); o.flush()
        o.copy(); return "copied"
    return f
t("badc", bad(1)); t("badd", bad(0))
class I:
    def __index__(s): return 100
t("idx", lambda: len(zlib.decompressobj().decompress(zlib.compress(data), I()))); t("idx2", lambda: len(zlib.decompressobj().flush(I())))
def fl():
    o = zlib.compressobj(); o.flush(); return o.flush()
t("flush2", fl); t("ctor", lambda: type(zlib._ZlibDecompressor(42)).__name__); t("lev", lambda: zlib.compress(b"x", 42)); t("ml", lambda: zlib.decompressobj().decompress(b"", -1)); t("fl0", lambda: zlib.decompressobj().flush(0))
t("rlock", lambda: type(threading.RLock(1)).__name__); t("rlockk", lambda: type(threading.RLock(a=1)).__name__)
r = csv.reader([]); w = csv.writer(io.StringIO())
for o, a in ((r, "dialect"), (r, "line_num"), (w, "dialect"), (r.dialect, "delimiter"), (r.dialect, "quoting")): t("del " + a, lambda: delattr(o, a)); t("set " + a, lambda: setattr(o, a, None))
t("coll", lambda: locale.strcoll("a\0", "a")); t("xfrm", lambda: locale.strxfrm("a\0")); t("uu", lambda: (binascii.b2a_uu(b"hello"), binascii.a2b_uu(b"%:&5L;&\\ \n")))
import urllib.robotparser as rp
q = rp.RobotFileParser(); q.parse("User-agent: *\nDisallow: /private\nCrawl-delay: 3\nSitemap: http://a/s.xml".splitlines()); print(q.can_fetch("x", "/private/a"), q.can_fetch("x", "/ok"), q.crawl_delay("x"), q.site_maps()); print(q)
t("cta", lambda: locale.strcoll(1, "a")); t("ctb", lambda: locale.strcoll("a", None)); t("ctx", lambda: locale.strxfrm(1)); print(locale.strcoll("a", "b") < 0)
def after():
    o = zlib.compressobj(); o.flush(); return o.compress(b"x")
def afterd():
    o = zlib.decompressobj(); o.decompress(zlib.compress(b"ab")); o.flush(); return o.decompress(b"x")
t("after", after); t("afterd", afterd)
import copy
o = zlib.compressobj(); h = o.compress(b"abc"); print(zlib.decompress(h + copy.copy(o).flush()), zlib.decompress(h + copy.deepcopy(o).flush()))
def f0(): pass
t("nf", lambda: next(f0)); t("nf2", lambda: next(5, 0))

// _membuf: the methods of io.BytesIO and io.StringIO. pylib/io.py makes the classes.
#include "viper_ext.hpp"
#include <algorithm>
namespace vp {
using namespace ext;
#define FN [](const Args& a) -> V
namespace {
struct Buf : Obj {                                 // what was given stays as it is until the first change: then `store`, a bytearray, has the contents
    V whole, store; std::vector<V> views; int64_t pos = 0; bool closed = false; Buf() : Obj(K_ELLIPSIS) {}
    const std::string& s() const { return (store.set() ? store : whole).as<BytesObj>()->s; }
    std::string& own() { if (!store.set()) store = V(new BytesObj(whole.as<BytesObj>()->s, true)); whole = V(); return store.as<BytesObj>()->s; }
    bool exported() { std::erase_if(views, [](const V& v) { return !v.as<MemObj>()->open || v.o->rc == 1; }); return !views.empty(); }
    void fixed() { if (exported()) raise(E_BufferError, "Existing exports of data: object cannot be re-sized"); }
};
[[noreturn]] void shut() { raise(E_ValueError, "I/O operation on closed file."); }
Buf& raw(const Args& a) { static int id = intern("_buf"); V* p = a.n && a[0].is(K_INST) ? a[0].as<InstObj>()->attrs.get(id) : nullptr; if (!p) raise(E_ValueError, "I/O operation on uninitialized object"); return *static_cast<Buf*>(p->o); }
Buf& buf(const Args& a) { Buf& b = raw(a); if (b.closed) shut(); return b; }
int64_t size_arg(const Args& a) {                  // -1: no limit
    if (a.n < 2 || a[1].none()) return -1; const V& v = unwrapped(a[1]); if (v.t == INT) return v.i < 0 ? -1 : v.i; static int ix = intern("__index__"); V o; if (v.t != BOOL && !v.is(K_BIG) && !(a[1].is(K_INST) && try_getattr(a[1], ix, o))) raise(E_TypeError, "argument should be integer or None, not '" + type_name(a[1]) + "'"); int64_t n = integer(a[1]); return n < 0 ? -1 : n;
}
V piece(Buf& b, int64_t n) {
    auto& s = b.s(); int64_t have = std::max<int64_t>(0, (int64_t)s.size() - b.pos); if (n < 0 || n > have) n = have; if (!n) return bytes(""); if (!b.pos && n == (int64_t)s.size() && b.whole.set()) { b.pos = n; return b.whole; }
    V r = bytes(s.substr((size_t)b.pos, (size_t)n)); b.pos += n; return r;
}
int64_t line_size(const Buf& b, int64_t most) { auto& s = b.s(); if (b.pos >= (int64_t)s.size()) return 0; size_t e = s.find('\n', (size_t)b.pos); int64_t n = (e == std::string::npos ? (int64_t)s.size() : (int64_t)e + 1) - b.pos; return most >= 0 && n > most ? most : n; }
V read(const Args& a) { a.need(1, 2, "read"); a.nokw("read"); Buf& b = buf(a); int64_t n = size_arg(a); return piece(b, n); }
V contents(const V& v) { V m; try { m = callv(bi("memoryview"), v); } catch (PyExc& e) { if (!exc_match(e.v, E_TypeError)) throw; } if (!m.set()) raise(E_TypeError, "a bytes-like object is required, not '" + type_name(v) + "'"); return callv(bi("bytes"), m); }
V value(Buf& b) { if (b.whole.set()) return b.whole; V r = bytes(b.s()); if (!b.exported()) b.whole = r; return r; }
// ---------- StringIO ----------
// UTF-8 while writing at the end or while everything is ASCII; once a place inside other text matters, one number per character.
struct Text : Obj {
    std::string a; std::u32string w; bool wide = false, closed = false; int64_t len = 0, pos = 0; V whole; int nl = 0, seen = 0;       // nl: 0 "\n", 1 None, 2 "", 3 "\r", 4 "\r\n"; seen: 1 \r, 2 \n, 4 \r\n
    Text() : Obj(K_ELLIPSIS) {}
    static std::u32string points(const std::string& s) {
        std::u32string r; r.reserve(s.size()); for (size_t i = 0; i < s.size();) { unsigned char c = (unsigned char)s[i]; int n = c < 0x80 ? 1 : c < 0xE0 ? 2 : c < 0xF0 ? 3 : 4; char32_t x = n == 1 ? c : c & (0xFF >> (n + 1)); for (int k = 1; k < n; ++k) x = x << 6 | ((unsigned char)s[i + (size_t)k] & 63); r += x; i += (size_t)n; } return r;
    }
    static std::string utf8(const char32_t* p, size_t n) {
        std::string r; r.reserve(n); for (size_t i = 0; i < n; ++i) { char32_t c = p[i]; if (c < 0x80) r += (char)c; else if (c < 0x800) { r += (char)(0xC0 | c >> 6); r += (char)(0x80 | (c & 63)); } else if (c < 0x10000) { r += (char)(0xE0 | c >> 12); r += (char)(0x80 | (c >> 6 & 63)); r += (char)(0x80 | (c & 63)); } else { r += (char)(0xF0 | c >> 18); r += (char)(0x80 | (c >> 12 & 63)); r += (char)(0x80 | (c >> 6 & 63)); r += (char)(0x80 | (c & 63)); } } return r;
    }
    void places() { if (!wide && (int64_t)a.size() != len) { w = points(a); a = std::string(); wide = true; } }
    char32_t at(int64_t i) const { return wide ? w[(size_t)i] : (unsigned char)a[(size_t)i]; }
    std::string translate(const std::string& s) {
        if (!nl) return s; std::string r; r.reserve(s.size()); if (nl > 2) { for (char c : s) { if (c == '\n') r += nl == 3 ? "\r" : "\r\n"; else r += c; } return r; }
        for (size_t i = 0; i < s.size(); ++i) { char c = s[i]; if (c == '\r') { bool two = i + 1 < s.size() && s[i + 1] == '\n'; seen |= two ? 4 : 1; i += two; if (nl == 1) r += '\n'; else r += two ? "\r\n" : "\r"; } else { if (c == '\n') seen |= 2; r += c; } } return r;
    }
    void put(const V& v) {
        const std::string *s = &v.as<StrObj>()->s, *t = s; std::string held; if (nl) { held = translate(*s); t = &held; } if (t->empty()) return; int64_t n = nl ? (int64_t)std::count_if(t->begin(), t->end(), [](char c) { return ((unsigned char)c & 0xC0) != 0x80; }) : v.as<StrObj>()->len; whole = V();
        if (!wide && pos == len) { a += *t; pos = len += n; return; } places(); if (!wide && n != (int64_t)t->size()) { w.assign(a.begin(), a.end()); a = std::string(); wide = true; }
        size_t p = (size_t)pos, k = (size_t)n; if (!wide) { if (p > a.size()) a.resize(p, '\0'); a.replace(p, std::min(k, a.size() - p), *t); len = (int64_t)a.size(); } else { if (p > w.size()) w.resize(p, U'\0'); w.replace(p, std::min(k, w.size() - p), points(*t)); len = (int64_t)w.size(); } pos += n;
    }
    V piece(int64_t n) { int64_t have = std::max<int64_t>(0, len - pos); if (n < 0 || n > have) n = have; if (!n) return str(""); if (!pos && n == len) { pos = n; return value(); } places(); V r = str(wide ? utf8(w.data() + pos, (size_t)n) : a.substr((size_t)pos, (size_t)n)); pos += n; return r; }
    V value() { if (!whole.set()) whole = str(wide ? utf8(w.data(), w.size()) : a); return whole; }
    int64_t line(int64_t most) {
        if (pos >= len) return 0; places(); int64_t e = len; if (nl <= 1 && !wide) { size_t f = a.find('\n', (size_t)pos); if (f != std::string::npos) e = (int64_t)f + 1; }
        else for (int64_t i = pos; i < len; ++i) { char32_t c = at(i); if (nl <= 1 ? c == '\n' : nl == 3 ? c == '\r' : nl == 4 ? c == '\r' && i + 1 < len && at(i + 1) == '\n' : c == '\n' || c == '\r') { e = i + 1 + (nl == 4 || (nl == 2 && c == '\r' && i + 1 < len && at(i + 1) == '\n')); break; } }
        int64_t n = e - pos; return most >= 0 && n > most ? most : n;
    }
};
Text& text_of(const Args& a) { static int id = intern("_buf"); V* p = a.n && a[0].is(K_INST) ? a[0].as<InstObj>()->attrs.get(id) : nullptr; if (!p) raise(E_ValueError, "I/O operation on uninitialized object"); auto& t = *static_cast<Text*>(p->o); if (t.closed) raise(E_ValueError, "I/O operation on closed file"); return t; }
void method(const V& m, const char* name, NF f) { auto n = new NativeObj(name, f); n->meth = true; def(m, name, V(n)); }
}
V mod_membuf() {
    V m = new_module("_membuf", {});
    def(m, "make", FN { auto b = new Buf; V r(b); b->whole = a[0].is(K_BYTES) && !a[0].as<BytesObj>()->mut ? a[0] : contents(a[0]); return r; });
    def(m, "check", FN { static_cast<Buf*>(a[0].o)->fixed(); return V::Nil(); });
    def(m, "close", FN { auto& b = *static_cast<Buf*>(a[0].o); b.fixed(); b.closed = true; b.whole = bytes(""); b.store = V(); return V::Nil(); });
    method(m, "read", read); method(m, "read1", read);
    method(m, "readline", FN { a.need(1, 2, "readline"); a.nokw("readline"); Buf& b = buf(a); int64_t n = line_size(b, size_arg(a)); return piece(b, n); });
    method(m, "__next__", FN { Buf& b = buf(a); int64_t n = line_size(b, -1); if (!n) raise(E_StopIteration); return piece(b, n); });
    method(m, "getvalue", FN { a.need(1, 1, "getvalue"); return value(buf(a)); });
    method(m, "tell", FN { a.need(1, 1, "tell"); return V::Int(buf(a).pos); });
    method(m, "write", FN {
        a.need(2, 2, "write"); a.nokw("write"); Buf& b = buf(a); b.fixed(); const V& v = unwrapped(a[1]); std::string held; const std::string* d = &held; if (v.is(K_BYTES)) { if (v.o == b.store.o && b.store.set()) held = v.as<BytesObj>()->s; else d = &v.as<BytesObj>()->s; } else if (v.is(K_STR)) raise(E_TypeError, "a bytes-like object is required, not 'str'"); else held = data(contents(a[1]));
        size_t n = d->size(), p = (size_t)b.pos; if (!n) return V::Int(0); auto& s = b.own(); if (p > s.size()) s.resize(p, '\0'); if (p == s.size()) s.append(*d); else if (p + n <= s.size()) std::memcpy(&s[p], d->data(), n); else s.replace(p, std::string::npos, *d); b.pos += (int64_t)n; return V::Int((int64_t)n); });
    method(m, "seek", FN {
        a.need(2, 3, "seek"); a.nokw("seek"); Buf& b = buf(a); int64_t n = integer(a[1]), w = a.n > 2 ? integer(a[2]) : 0; if (w == 0 && n < 0) raise(E_ValueError, "negative seek value " + std::to_string(n)); if (w < 0 || w > 2) raise(E_ValueError, "invalid whence (" + std::to_string(w) + ", should be 0, 1 or 2)");
        int64_t base = w == 0 ? 0 : w == 1 ? b.pos : (int64_t)b.s().size(); if (n > INT64_MAX - base) raise(E_OverflowError, "new position too large"); b.pos = std::max<int64_t>(0, base + n); return V::Int(b.pos); });
    method(m, "truncate", FN { a.need(1, 2, "truncate"); a.nokw("truncate"); Buf& b = buf(a); b.fixed(); int64_t n = a.n > 1 && !a[1].none() ? integer(a[1]) : b.pos; if (n < 0) raise(E_ValueError, "negative size value " + std::to_string(n)); if (n < (int64_t)b.s().size()) b.own().resize((size_t)n); return V::Int(n); });
    method(m, "getbuffer", FN { a.need(1, 1, "getbuffer"); Buf& b = buf(a); b.exported(); b.own(); b.views.push_back(callv(bi("memoryview"), b.store)); return b.views.back(); });
    def(m, "text", FN {                            // (initial text, newline mode)
        auto t = new Text; V r(t); t->nl = (int)integer(a[1]); t->put(a[0]); t->pos = 0; return r; });
    def(m, "text_close", FN { auto& t = *static_cast<Text*>(a[0].o); t.closed = true; t.whole = V(); std::string().swap(t.a); std::u32string().swap(t.w); return V::Nil(); });
    def(m, "text_mode", FN { static_cast<Text*>(a[0].o)->nl = (int)integer(a[1]); return V::Nil(); });
    method(m, "text_check", FN { text_of(a); return V::Nil(); });
    method(m, "text_seen", FN { return V::Int(text_of(a).seen); });
    method(m, "text_read", FN { a.need(1, 2, "read"); a.nokw("read"); Text& t = text_of(a); return t.piece(size_arg(a)); });
    method(m, "text_readline", FN { a.need(1, 2, "readline"); a.nokw("readline"); Text& t = text_of(a); return t.piece(t.line(size_arg(a))); });
    method(m, "text_next", FN { static int rl = intern("readline"); static V* own = nullptr; Text& t = text_of(a); const V* f = a[0].as<InstObj>()->cls.as<ClassObj>()->lookup(rl); if (!own && f->is(K_NATIVE)) own = new V(*f);       // a subclass may read lines in its own way
        if (f->is(K_NATIVE)) { int64_t n = t.line(-1); if (!n) raise(E_StopIteration); return t.piece(n); } V l = callm(a[0], rl); if (!l.is(K_STR)) raise(E_OSError, "readline() should have returned a str object, not '" + type_name(l) + "'"); if (!len(l)) raise(E_StopIteration); return l; });
    method(m, "text_value", FN { a.need(1, 1, "getvalue"); return text_of(a).value(); });
    method(m, "text_tell", FN { a.need(1, 1, "tell"); return V::Int(text_of(a).pos); });
    method(m, "text_write", FN { a.need(2, 2, "write"); a.nokw("write"); const V& v = unwrapped(a[1]); if (!v.is(K_STR)) raise(E_TypeError, "string argument expected, got '" + type_name(a[1]) + "'"); text_of(a).put(v); return V::Int(v.as<StrObj>()->len); });
    method(m, "text_seek", FN {
        a.need(2, 3, "seek"); a.nokw("seek"); Text& t = text_of(a); int64_t n = integer(a[1]), w = a.n > 2 ? integer(a[2]) : 0; if (w < 0 || w > 2) raise(E_ValueError, "Invalid whence (" + std::to_string(w) + ", should be 0, 1 or 2)"); if (!w && n < 0) raise(E_ValueError, "Negative seek position " + std::to_string(n));
        if (w && n) raise(E_OSError, "Can't do nonzero cur-relative seeks"); t.pos = w == 0 ? n : w == 1 ? t.pos : t.len; return V::Int(t.pos); });
    method(m, "text_truncate", FN { a.need(1, 2, "truncate"); a.nokw("truncate"); Text& t = text_of(a); int64_t n = a.n > 1 && !a[1].none() ? integer(a[1]) : t.pos; if (n < 0) raise(E_ValueError, "Negative size value " + std::to_string(n)); if (n < t.len) { t.places(); if (t.wide) t.w.resize((size_t)n); else t.a.resize((size_t)n); t.len = n; t.whole = V(); } return V::Int(n); });
    return m;
}
}

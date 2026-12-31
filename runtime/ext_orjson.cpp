// _orj: the compiled half of orjson (Copyright (c) ijl and contributors, MPL-2.0 or Apache-2.0 or MIT), written anew for Viper.
// The errors of the reader are, in words and place, those of yyjson (Copyright (c) 2020 YaoYuan, MIT license).
#include "viper_ext.hpp"
#include <charconv>
#include <cmath>
namespace vp {
using namespace ext;
#define FN [](const Args& a) -> V
namespace {
enum : int64_t { INDENT = 1, NAIVE_UTC = 2, NON_STR = 4, NO_MICRO = 8, NUMPY = 16, SORT = 32, STRICT = 64, UTC_Z = 128, PASS_SUB = 256, PASS_DT = 512, NEWLINE = 1024, PASS_DC = 2048, ALL = 4095 };
V *cls_dt, *cls_d, *cls_t, *cls_uuid, *cls_enum, *cls_fragment, *cls_error, *utc, *numpy_, *read_error;      // never freed: other objects may outlive them at exit
struct Names {
    int part[7] = {intern("_year"), intern("_month"), intern("_day"), intern("_hour"), intern("_minute"), intern("_second"), intern("_microsecond")}, tz = intern("_tzinfo"),
        offset = intern("utcoffset"), convert = intern("convert"), normalize = intern("normalize"), dst = intern("dst"), days = intern("days"), seconds = intern("seconds"), num = intern("int"), value = intern("value"),
        fields = intern("__dataclass_fields__"), slots = intern("__slots__"), dict = intern("__dict__"), kind = intern("_field_type"), contents = intern("_contents");
};
const Names& N() { static Names n; return n; }
bool exact(const V& v, V* cls) { return v.is(K_INST) && v.as<InstObj>()->c() == cls->as<ClassObj>(); }
[[noreturn]] void bad(const char* msg) { raise(*cls_error, msg); }
const char* const SURROGATES = "str is not valid UTF-8: surrogates not allowed";
const std::string& text_of(const V& v) {           // of a str; half a surrogate pair is no UTF-8
    auto t = v.as<StrObj>(); auto& s = t->s; if (!t->ascii()) for (size_t i = 0; (i = s.find('\xED', i)) != std::string::npos; ++i) if (i + 1 < s.size() && (unsigned char)s[i + 1] > 0x9F) bad(SURROGATES); return s;
}
struct Buf {                                       // the text being written
    char *b, *p, *z; Buf() : b((char*)std::malloc(1024)), p(b), z(b + 1024) { if (!b) throw std::bad_alloc(); } Buf(const Buf&) = delete; ~Buf() { std::free(b); }
    void room(size_t n) { if (__builtin_expect((size_t)(z - p) < n, 0)) grow(n); }
    void grow(size_t n) { size_t used = (size_t)(p - b), all = std::max(used + n, (size_t)(z - b) * 2); char* q = (char*)std::realloc(b, all); if (!q) throw std::bad_alloc(); b = q; p = q + used; z = q + all; }
    void operator+=(char c) { room(1); *p++ = c; } void append(const char* s, size_t n) { room(n); std::memcpy(p, s, n); p += n; } void append(size_t n, char c) { room(n); std::memset(p, c, n); p += n; }
    void operator+=(const char* s) { append(s, std::strlen(s)); } void operator+=(const std::string& s) { append(s.data(), s.size()); } std::string text() const { return std::string(b, p); }
};
void put_int(Buf& o, int64_t n) { o.room(24); o.p = std::to_chars(o.p, o.p + 24, n).ptr; }
void put_uint(Buf& o, uint64_t n) { o.room(24); o.p = std::to_chars(o.p, o.p + 24, n).ptr; }
template <class T> void put_float(Buf& o, T d) {      // the shortest digits; an exponent below 0.00001 and from 1e16 on
    if (!std::isfinite(d)) { o += "null"; return; } if (d == 0) { o += std::signbit(d) ? "-0.0" : "0.0"; return; }
    char b[48]; char* e = std::to_chars(b, b + 48, d, std::chars_format::scientific).ptr; char* p = b; if (*p == '-') { o += '-'; ++p; }
    char* x = e - 1; while (*x != 'e') --x; int ten = 0; bool minus = x[1] == '-'; for (char* q = x + 2; q < e; ++q) ten = ten * 10 + (*q - '0'); if (minus) ten = -ten;
    char digits[24]; int n = 0; for (char* q = p; q < x; ++q) if (*q != '.') digits[n++] = *q;
    if (ten < -5 || ten > 15) { o += digits[0]; if (n > 1) { o += '.'; o.append(digits + 1, (size_t)n - 1); } o += 'e'; if (ten > 0) o += '+'; put_int(o, ten); return; }
    if (ten < 0) { o += "0."; o.append((size_t)(-ten - 1), '0'); o.append(digits, (size_t)n); return; }
    if (n <= ten + 1) { o.append(digits, (size_t)n); o.append((size_t)(ten + 1 - n), '0'); o += ".0"; return; }
    o.append(digits, (size_t)ten + 1); o += '.'; o.append(digits + ten + 1, (size_t)(n - ten - 1));
}
struct Escapes { bool on[256] = {}; Escapes() { for (int i = 0; i < 32; ++i) on[i] = true; on['"'] = on['\\'] = true; } }; const Escapes escapes;
void put_text(Buf& o, const std::string& s) {
    static const char* H = "0123456789abcdef"; const char *q = s.data(), *e = q + s.size(); o.room(s.size() * 6 + 16); char* p = o.p; *p++ = '"';
    for (;;) {
        while (e - q >= 8) {
            uint64_t w; std::memcpy(&w, q, 8); std::memcpy(p, &w, 8); const uint64_t one = 0x0101010101010101ull; uint64_t a = w ^ one * '"', b = w ^ one * '\\', hit = ((w - one * 32) | (a - one) | (b - one)) & ~w & one << 7;
            if (hit) { int k = __builtin_ctzll(hit) / 8; p += k; q += k; break; } p += 8; q += 8;      // the lowest one is certain
        }
        while (q < e && !escapes.on[(unsigned char)*q]) *p++ = *q++; if (q == e) break; unsigned char c = (unsigned char)*q++; *p++ = '\\';
        switch (c) {
            case '"': case '\\': *p++ = (char)c; break; case '\n': *p++ = 'n'; break; case '\r': *p++ = 'r'; break; case '\t': *p++ = 't'; break; case '\f': *p++ = 'f'; break; case '\b': *p++ = 'b'; break;
            default: *p++ = 'u'; *p++ = '0'; *p++ = '0'; *p++ = H[c >> 4]; *p++ = H[c & 15]; }
    }
    *p++ = '"'; o.p = p;
}
void two(Buf& o, int64_t n) { o += (char)('0' + n / 10); o += (char)('0' + n % 10); }
void year(Buf& o, int64_t n) { two(o, n / 100); two(o, n % 100); }
void micro(Buf& o, int64_t us) { if (us) { char b[8] = {'.'}; for (int i = 6; i; --i) { b[i] = (char)('0' + us % 10); us /= 10; } o.append(b, 7); } }
int64_t part(const V& o, int i) { V* p = o.as<InstObj>()->attrs.get(N().part[i], (size_t)i); return p && p->t == INT ? p->i : 0; }
void put_date(Buf& o, const V& v) { year(o, part(v, 0)); o += '-'; two(o, part(v, 1)); o += '-'; two(o, part(v, 2)); }
void put_clock(Buf& o, int64_t h, int64_t m, int64_t s, int64_t us, int64_t opts) { two(o, h); o += ':'; two(o, m); o += ':'; two(o, s); if (!(opts & NO_MICRO)) micro(o, us); }
V tz_of(const V& v) { V* p = v.as<InstObj>()->attrs.get(N().tz); return p ? *p : V::Nil(); }
void put_time(Buf& o, const V& v, int64_t opts) {
    if (!tz_of(v).none()) bad("datetime.time must not have tzinfo set"); int64_t p[4]; for (int i = 0; i < 4; ++i) { V* q = v.as<InstObj>()->attrs.get(N().part[3 + i]); p[i] = q && q->t == INT ? q->i : 0; }
    put_clock(o, p[0], p[1], p[2], p[3], opts);
}
void put_datetime(Buf& o, const V& v, int64_t opts) {
    put_date(o, v); o += 'T'; put_clock(o, part(v, 3), part(v, 4), part(v, 5), part(v, 6), opts); V tz = tz_of(v), d, m; if (tz.none() && !(opts & NAIVE_UTC)) return;
    int64_t sec = 0; bool minus = false;
    if (!tz.none() && !is_(tz, *utc)) {
        if (find_attr(tz, N().convert, m)) d = callm(v, N().offset);                                                          // pendulum
        else if (find_attr(tz, N().normalize, m)) d = callm(callm(tz, N().normalize, v), N().offset);                         // pytz
        else if (find_attr(tz, N().dst, m)) d = callm(tz, N().offset, v);
        if (!d.is(K_INST)) bad("datetime's timezone library is not supported: use datetime.timezone.utc, pendulum, pytz, or dateutil");
        sec = integer(getattr(d, N().seconds)); minus = integer(getattr(d, N().days)) == -1;
    }
    if (!sec) { o += opts & UTC_Z ? "Z" : "+00:00"; return; }
    if (minus) sec = 86400 - sec; o += minus ? '-' : '+'; int64_t min = sec / 60, h = min / 60; min %= 60; if (sec % 60 >= 30) ++min; two(o, h); o += ':'; two(o, min);
}
void put_uuid(Buf& o, const V& v) {
    static const char* H = "0123456789abcdef"; V n = getattr(v, N().num); uint32_t w[4] = {};      // from the lowest
    if (n.t == INT) { w[0] = (uint32_t)n.i; w[1] = (uint32_t)((uint64_t)n.i >> 32); } else if (n.is(K_BIG)) { auto& d = n.as<BigObj>()->d; for (size_t i = 0; i < d.size() && i < 4; ++i) w[i] = d[i]; }
    for (int i = 0; i < 32; ++i) { if (i == 8 || i == 12 || i == 16 || i == 20) o += '-'; o += H[w[3 - i / 8] >> (28 - i % 8 * 4) & 15]; }
}
bool whole64(const V& v, int64_t& i, uint64_t& u) {      // 1: fits in i; u: only when it is beyond
    if (v.t == INT) { i = v.i; return true; } auto b = v.as<BigObj>(); if (b->neg || b->d.size() > 2) return false; u = 0; for (size_t k = b->d.size(); k--;) u = u << 32 | b->d[k]; i = -1; return u >> 63;
}
enum Type { T_STR, T_INT, T_BOOL, T_NONE, T_FLOAT, T_LIST, T_DICT, T_DATETIME, T_UUID, T_TUPLE, T_DATE, T_TIME, T_FRAGMENT, T_ENUM, T_DATACLASS, T_NUMPY, T_UNKNOWN };
Type type(const V& v, int64_t opts) {
    switch (v.t) { case NONE: return T_NONE; case BOOL: return T_BOOL; case INT: return T_INT; case FLOAT: return T_FLOAT; default: break; }
    switch (v.kind()) { case K_STR: return T_STR; case K_BIG: return T_INT; case K_LIST: return T_LIST; case K_DICT: return T_DICT; case K_TUPLE: return T_TUPLE; case K_INST: break; default: return T_UNKNOWN; }
    auto i = v.as<InstObj>(); auto c = i->c();
    if (c == cls_dt->as<ClassObj>()) return T_DATETIME; if (c == cls_uuid->as<ClassObj>()) return T_UUID; if (c == cls_d->as<ClassObj>()) return T_DATE; if (c == cls_t->as<ClassObj>()) return T_TIME; if (c == cls_fragment->as<ClassObj>()) return T_FRAGMENT;
    if (!(opts & PASS_SUB)) { const V& p = i->payload; if (p.t == INT || p.is(K_BIG)) return T_INT; if (p.is(K_STR)) return T_STR; if (p.is(K_LIST)) return T_LIST; if (p.is(K_DICT)) return T_DICT; }
    if (c->meta.set() && is_(c->meta, *cls_enum)) return T_ENUM;
    if (!(opts & PASS_DC) && c->attrs.get(N().fields)) return T_DATACLASS;
    return opts & NUMPY ? T_NUMPY : T_UNKNOWN;     // T_NUMPY: perhaps
}
struct Writer {
    Buf o; int64_t opts; V def; int level = 0, depth = 0, calls = 0; bool pretty;
    Writer(int64_t opts, const V& d) : opts(opts), def(d), pretty(opts & INDENT) {}
    void line() { o += '\n'; o.append((size_t)level * 2, ' '); }
    void open(char c) { o += c; if (pretty) { ++level; line(); } }
    void close(char c) { if (pretty) { --level; line(); } o += c; }
    void comma() { o += ','; if (pretty) line(); }
    void colon() { o += ':'; if (pretty) o += ' '; }
    void whole(const V& v) {
        int64_t i; uint64_t u = 0; if (!whole64(v, i, u)) bad("Integer exceeds 64-bit range"); if (opts & STRICT && (u || i > 9007199254740991 || i < -9007199254740991)) bad("Integer exceeds 53-bit range"); if (u) put_uint(o, u); else put_int(o, i);
    }
    std::string key(const V& k) {
        Buf s; int64_t only = opts & ~(PASS_SUB | PASS_DT | PASS_DC);
        switch (type(k, only)) {
            case T_STR: return text_of(unwrapped(k)); case T_NONE: return "null"; case T_BOOL: return k.b ? "true" : "false"; case T_FLOAT: put_float(s, k.f); return s.text();
            case T_INT: { int64_t i; uint64_t u = 0; if (!whole64(unwrapped(k), i, u)) bad("Dict integer key must be within 64-bit range"); if (u) put_uint(s, u); else put_int(s, i); return s.text(); }
            case T_DATETIME: put_datetime(s, k, only); return s.text(); case T_DATE: put_date(s, k); return s.text(); case T_TIME: put_time(s, k, only); return s.text(); case T_UUID: put_uuid(s, k); return s.text();
            case T_ENUM: return key(getattr(k, N().value)); default: bad("Dict key must a type serializable with OPT_NON_STR_KEYS"); }
    }
    void pair(bool& first, const std::string& k, const V& v) { if (!first) comma(); first = false; put_text(o, k); colon(); value(v); }
    void pairs(std::vector<std::pair<std::string, V>>& all) {
        if (opts & SORT) std::stable_sort(all.begin(), all.end(), [](auto& x, auto& y) { return x.first < y.first; }); open('{'); bool first = true; for (auto& x : all) pair(first, x.first, x.second); close('}');
    }
    void dict(const V& v) {
        if (depth == 254) bad("Recursion limit reached"); auto d = v.as<DictObj>(); if (!d->live) { o += "{}"; return; } ++depth;
        if (opts & (SORT | NON_STR)) {
            std::vector<std::pair<std::string, V>> all; all.reserve((size_t)d->live);
            for (size_t i = 0; i < d->es.size(); ++i) if (d->es[i].k.set()) { V k = d->es[i].k, x = d->es[i].v; if (k.is(K_STR)) all.emplace_back(text_of(k), x); else if (opts & NON_STR) all.emplace_back(key(k), x); else bad("Dict key must be str"); }
            pairs(all);
        } else {
            open('{'); bool first = true;
            for (size_t i = 0; i < d->es.size(); ++i) if (d->es[i].k.set()) {      // `default` may change the dict
                V k = d->es[i].k, x = d->es[i].v; if (!first) comma(); first = false; if (!k.is(K_STR)) bad("Dict key must be str"); put_text(o, text_of(k)); colon(); value(x); }
            close('}');
        }
        --depth;
    }
    template <class T> void array(T& v) { if (v.empty()) { o += "[]"; return; } if (++depth > 20000) bad("Recursion limit reached"); open('['); for (size_t i = 0; i < v.size(); ++i) { V x = v[i]; if (i) comma(); value(x); } close(']'); --depth; }
    void dataclass(const V& v) {
        if (++depth == 255) bad("Recursion limit reached"); auto i = v.as<InstObj>(); auto c = i->c(); V d; bool first = true;
        if (!c->attrs.get(N().slots) && find_attr(v, N().dict, d) && d.is(K_DICT)) {
            auto m = d.as<DictObj>(); if (!m->live) o += "{}";
            else { open('{'); for (size_t k = 0; k < m->es.size(); ++k) if (m->es[k].k.set()) { V n = m->es[k].k, x = m->es[k].v; if (!n.is(K_STR)) bad("Dict key must be str"); auto& s = text_of(n); if (s[0] != '_') pair(first, s, x); } close('}'); }
        } else {
            V f = getattr(v, N().fields); auto m = f.as<DictObj>(); if (!m->live) o += "{}";
            else { open('{'); for (size_t k = 0; k < m->es.size(); ++k) if (m->es[k].k.set()) { V n = m->es[k].k, x = m->es[k].v; auto& s = text_of(n); if (s[0] == '_' || to_str(getattr(x, N().kind)) != "_FIELD") continue; pair(first, s, getattr(v, n.as<StrObj>()->id())); } close('}'); }
        }
        --depth;
    }
    void unknown(const V& v) {
        std::string msg = "Type is not JSON serializable: " + type_name(v); if (def.none()) bad(msg.c_str()); if (calls == 255) bad("default serializer exceeds recursion limit"); ++calls; V r, cause;
        try { r = callv(def, v); } catch (PyExc& e) { cause = e.v; }
        if (cause.set()) raise_from(callv(*cls_error, str(msg)), cause); value(r); --calls;
    }
    // Arrays and numbers of numpy: _numpy() says None (something else), a message, or (kind, size, shape or None, bytes).
    template <class T> void item(const char* p) { T x; std::memcpy(&x, p, sizeof x); if constexpr (std::is_floating_point_v<T>) put_float(o, x); else if constexpr (std::is_signed_v<T>) put_int(o, x); else put_uint(o, x); }
    void number(char kind, int64_t size, const char* p) {
        switch (kind) {
            case 'b': o += *p ? "true" : "false"; return;
            case 'f': if (size == 8) item<double>(p); else if (size == 4) item<float>(p); else { uint16_t h; std::memcpy(&h, p, 2); int e = h >> 10 & 31, m = h & 1023; float x = e == 31 ? NAN : e ? std::ldexp(1024.f + (float)m, e - 25) : std::ldexp((float)m, -24); put_float(o, h >> 15 ? -x : x); } return;
            case 'i': if (size == 8) item<int64_t>(p); else if (size == 4) item<int32_t>(p); else if (size == 2) item<int16_t>(p); else item<int8_t>(p); return;
            default: if (size == 8) item<uint64_t>(p); else if (size == 4) item<uint32_t>(p); else if (size == 2) item<uint16_t>(p); else item<uint8_t>(p); }
    }
    void numbers(const Items& shape, size_t at, char kind, int64_t size, const char*& p) {
        int64_t n = shape[at].i; if (!n) { o += "[]"; return; } open('['); for (int64_t i = 0; i < n; ++i) { if (i) comma(); if (at + 1 < shape.size()) numbers(shape, at + 1, kind, size, p); else { number(kind, size, p); p += size; } } close(']');
    }
    void numpy(const V& v) {
        V r = callv(*numpy_, v); if (r.none()) return unknown(v); if (r.is(K_STR)) { auto& s = r.as<StrObj>()->s; if (!def.none() && s != "numpy array is not native-endianness") return unknown(v); bad(s.c_str()); }
        auto& t = r.as<TupleObj>()->v; char kind = data(t[0])[0]; std::string all = data(t[3]); const char* p = all.data(); if (t[2].none()) number(kind, t[1].i, p); else numbers(t[2].as<TupleObj>()->v, 0, kind, t[1].i, p);
    }
    void quoted(void (*put)(Buf&, const V&, int64_t), const V& v) { if (opts & PASS_DT) return unknown(v); o += '"'; put(o, v, opts); o += '"'; }
    void value(const V& v) {
        switch (type(v, opts)) {
            case T_STR: put_text(o, text_of(unwrapped(v))); return; case T_INT: whole(unwrapped(v)); return; case T_BOOL: o += v.b ? "true" : "false"; return; case T_NONE: o += "null"; return; case T_FLOAT: put_float(o, v.f); return;
            case T_LIST: if (depth >= 254) bad("Recursion limit reached"); array(unwrapped(v).as<ListObj>()->v); return; case T_TUPLE: array(v.as<TupleObj>()->v); return; case T_DICT: dict(unwrapped(v)); return;
            case T_DATETIME: quoted(put_datetime, v); return; case T_DATE: quoted([](Buf& o, const V& v, int64_t) { put_date(o, v); }, v); return; case T_TIME: quoted(put_time, v); return;
            case T_UUID: o += '"'; put_uuid(o, v); o += '"'; return; case T_ENUM: value(getattr(v, N().value)); return; case T_DATACLASS: dataclass(v); return; case T_NUMPY: numpy(v); return; case T_UNKNOWN: unknown(v); return;
            case T_FRAGMENT: { V c = getattr(v, N().contents); if (c.is(K_STR)) o += text_of(c); else if (c.is(K_BYTES) && !c.as<BytesObj>()->mut) o += c.as<BytesObj>()->s; else bad("orjson.Fragment's content is not of type bytes or str"); return; } }
    }
    static constexpr int64_t DAY = 86400;
};
V dumps(const Args& a) {                           // dumps(obj, /, default=None, option=None), with the arguments counted as orjson does
    if (!a.n) bad("dumps() missing 1 required positional argument: 'obj'"); bool two = a.n & 2, three = (a.n & 3) == 3; V def = two ? a[1] : V::Nil(), opt = three ? a[2] : V::Nil();
    if (a.named()) {
        static const int d = intern("default"), o = intern("option");
        for (auto& k : a.kw->v) { if (k.first == o) { if (three) bad("dumps() got multiple values for argument: 'option'"); opt = k.second; } else if (k.first == d) { if (two) bad("dumps() got multiple values for argument: 'default'"); def = k.second; } else bad("dumps() got an unexpected keyword argument"); }
    }
    int64_t opts = 0; if (!opt.none()) { if (opt.t != INT || opt.i < 0 || opt.i > ALL) bad("Invalid opts"); opts = opt.i; } V v = a[0]; Writer w(opts, def); w.value(v); if (opts & NEWLINE) w.o += '\n'; return bytes(w.o.text());
}
// ---------- reading ----------
struct Reader {
    const char *b, *e, *p; int depth = 0; enum Code { OTHER, LITERAL, STRING };
    static constexpr size_t KEYS = 1024; static V* keys() { static V* k = new V[KEYS]; return k; }
    [[noreturn]] void fail(const char* msg, const char* at, Code code = OTHER) {
        if (cut(at, code)) { at = e; msg = "unexpected end of data"; } if (at == b && e - b >= 3 && !std::memcmp(b, "\xEF\xBB\xBF", 3)) msg = "UTF-8 byte order mark (BOM) is not supported";
        int64_t n = 0; for (const char* q = b; q < at; ++q) n += (*q & 0xC0) != 0x80; callv(*read_error, str(msg), str(std::string(b, e)), V::Int(n)); raise(E_ValueError, msg);
    }
    static bool hex(char c) { return (c >= '0' && c <= '9') || ((c | 32) >= 'a' && (c | 32) <= 'f'); }
    static bool hex4(const char* q, uint32_t& n) { n = 0; for (int i = 0; i < 4; ++i) { char c = q[i]; if (!hex(c)) return false; n = n << 4 | (uint32_t)(c <= '9' ? c - '0' : (c | 32) - 'a' + 10); } return true; }
    bool cut(const char* q, Code code) const {     // does the text end in the middle of this?
        if (q >= e) return true; size_t n = (size_t)(e - q);
        if (code == LITERAL) for (const char* w : {"true", "false", "null"}) if (n < std::strlen(w) && !std::memcmp(q, w, n)) return true;
        if (code != STRING || *q != '\\') return false; if (n == 1) return true;
        if (n <= 5) { if (*++q != 'u') return false; while (++q < e) if (!hex(*q)) return false; return true; }
        if (n > 11) return false; uint32_t hi; if (*++q != 'u' || !hex4(++q, hi) || (hi & 0xF800) != 0xD800) return false; q += 4; if (q >= e) return true; if (*q != '\\') return false; if (++q >= e) return true; if (*q != 'u') return false; if (++q >= e) return true;
        if ((*q | 32) != 'd') return false; if (++q >= e) return true; if ((*q | 32) < 'c' || (*q | 32) > 'f') return false; return ++q >= e || hex(*q);
    }
    char ws() { while (*p == ' ' || *p == '\n' || *p == '\t' || *p == '\r') ++p; return *p; }      // a NUL ends the text
    std::string escaped(const char* from) {        // p: at the first backslash
        std::string o(from, p);
        for (;;) {
            if (*p == '"') { ++p; return o; } if (*p != '\\') { if ((unsigned char)*p < 32) fail("unexpected control character in string", p, STRING); const char* q = p; p = b + plain_run(b, (size_t)(p - b), (size_t)(e - b)); o.append(q, p); continue; }
            switch (p[1]) {
                case '"': o += '"'; break; case '\\': o += '\\'; break; case '/': o += '/'; break; case 'b': o += '\b'; break; case 'f': o += '\f'; break; case 'n': o += '\n'; break; case 'r': o += '\r'; break; case 't': o += '\t'; break;
                case 'u': {
                    uint32_t c, lo; if (!hex4(p + 2, c)) fail("invalid escaped sequence in string", p, STRING);
                    if ((c & 0xF800) == 0xD800) {
                        if ((c & 0xFC00) != 0xD800) fail("invalid high surrogate in string", p, STRING); if (p[6] != '\\' || p[7] != 'u') fail("no low surrogate in string", p, STRING);
                        if (!hex4(p + 8, lo)) fail("invalid escape in string", p, STRING); if ((lo & 0xFC00) != 0xDC00) fail("invalid low surrogate in string", p, STRING); c = ((c - 0xD800) << 10 | (lo - 0xDC00)) + 0x10000; p += 6;
                    }
                    if (c < 0x80) o += (char)c; else if (c < 0x800) { o += (char)(0xC0 | c >> 6); o += (char)(0x80 | (c & 63)); } else if (c < 0x10000) { o += (char)(0xE0 | c >> 12); o += (char)(0x80 | (c >> 6 & 63)); o += (char)(0x80 | (c & 63)); }
                    else { o += (char)(0xF0 | c >> 18); o += (char)(0x80 | (c >> 12 & 63)); o += (char)(0x80 | (c >> 6 & 63)); o += (char)(0x80 | (c & 63)); }
                    p += 4; break;
                }
                default: fail("invalid escaped sequence in string", p, STRING);
            }
            p += 2;
        }
    }
    const char* simple(size_t& n) {                // the text after the quote, if it has no escapes
        const char* q = p; const char* z = b + plain_run(b, (size_t)(p - b), (size_t)(e - b)); if (*z == '"') { n = (size_t)(z - q); p = z + 1; return q; } p = z; if (*z != '\\') fail("unexpected control character in string", z, STRING); return nullptr;
    }
    V text() { size_t n; const char* from = ++p; const char* q = simple(n); return q ? str(std::string(q, n)) : str(escaped(from)); }
    V key() {                                      // the same few keys come again and again: they are kept
        size_t n; const char* from = ++p; const char* q = simple(n); if (!q) return str(escaped(from)); if (n > 64) return str(std::string(q, n));
        uint64_t h = n * 0x9E3779B97F4A7C15ull; size_t i = 0; for (uint64_t w; i + 8 <= n; i += 8) { std::memcpy(&w, q + i, 8); h = (h ^ w) * 0x9FB21C651E98DF25ull; h ^= h >> 32; } uint64_t w = 0; std::memcpy(&w, q + i, n - i); h = (h ^ w) * 0x9FB21C651E98DF25ull; h ^= h >> 29;
        V& k = keys()[h >> 13 & (KEYS - 1)]; if (k.set()) { auto& s = k.as<StrObj>()->s; if (s.size() == n && !std::memcmp(s.data(), q, n)) return k; } k = str(std::string(q, n)); return k;
    }
    V number() {
        const char* from = p; bool neg = *p == '-', whole = true; auto digit = [&] { return *p >= '0' && *p <= '9'; }; if (neg) { ++p; if (!digit()) fail("no digit after sign", p); }
        if (*p == '0') { ++p; if (digit()) fail("number with leading zero is not allowed", p - 1); } else while (digit()) ++p; const char* z = p;
        if (*p == '.') { whole = false; ++p; if (!digit()) fail("no digit after decimal point", p); while (digit()) ++p; }
        if ((*p | 32) == 'e') { whole = false; ++p; if (*p == '+' || *p == '-') ++p; if (!digit()) fail("no digit after exponent sign", p); while (digit()) ++p; }
        if (whole) {
            const char* q = from + neg; if (z - q <= 18) { int64_t x = 0; for (; q < z; ++q) x = x * 10 + (*q - '0'); return V::Int(neg ? -x : x); }
            if (neg) { int64_t x; if (std::from_chars(from, z, x).ec == std::errc()) return V::Int(x); } else { uint64_t x; if (std::from_chars(q, z, x).ec == std::errc()) return x >> 63 ? bigint(std::string(q, z).c_str()) : V::Int((int64_t)x); }
        }
        double d = read_double(from, p); if (std::isinf(d)) fail("number is infinity when parsed as double", from); return V::Flt(d);
    }
    void enter() { ++p; if (++depth > 1024) fail("depth limit exceeded", p); }
    [[noreturn]] void trailing() { while (*--p != ',') {} fail("trailing comma is not allowed", p); }
    V value(char c) {
        switch (c) {
            case '"': return text();
            case '{': {
                enter(); V d = dict(); auto o = d.as<DictObj>(); c = ws(); if (c == '}') { ++p; --depth; return d; }
                for (;;) {
                    if (c != '"') { if (c == '}') trailing(); fail("unexpected character, expected a string key", p); } V k = key(); if (ws() != ':') fail("unexpected character, expected ':' after key", p); ++p;
                    V v = value(ws()); o->put(k, v, hash(k)); c = ws(); if (c == ',') { ++p; c = ws(); } else if (c == '}') { ++p; --depth; return d; } else fail("unexpected character, expected ',' or '}'", p);
                }
            }
            case '[': {
                enter(); auto l = new ListObj; V r(l); c = ws(); if (c == ']') { ++p; --depth; return r; }
                for (;;) { l->v.push_back(value(c)); c = ws(); if (c == ',') { ++p; c = ws(); if (c == ']') trailing(); } else if (c == ']') { ++p; --depth; return r; } else fail("unexpected character, expected ',' or ']'", p); }
            }
            case 't': if (std::strncmp(p, "true", 4)) fail("invalid literal, expected 'true'", p, LITERAL); p += 4; return V::Bool(true);
            case 'f': if (std::strncmp(p, "false", 5)) fail("invalid literal, expected 'false'", p, LITERAL); p += 5; return V::Bool(false);
            case 'n': if (std::strncmp(p, "null", 4)) fail("invalid literal, expected 'null'", p, LITERAL); p += 4; return V::Nil();
            case '-': case '0': case '1': case '2': case '3': case '4': case '5': case '6': case '7': case '8': case '9': return number();
            case '+': case '.': fail("no digit after sign", p);
        }
        fail("unexpected character, expected a JSON value", p);
    }
    V whole() { char c = ws(); if (p >= e) { p = b; callv(*read_error, str("input data is empty"), str(std::string(b, e)), V::Int(0)); } V v = value(c); ws(); if (p < e) fail("unexpected content after document", p); return v; }
};
bool utf8(const std::string& s) {
    for (auto q = (const unsigned char*)s.data(), z = q + s.size(); q < z;) {
        uint64_t w; if (z - q >= 8 && (std::memcpy(&w, q, 8), !(w & 0x8080808080808080ull))) { q += 8; continue; }
        unsigned c = *q++; if (c < 0x80) continue; int n = c >= 0xC2 && c < 0xE0 ? 1 : (c & 0xF0) == 0xE0 ? 2 : c >= 0xF0 && c < 0xF5 ? 3 : 0; if (!n || z - q < n) return false;
        if ((c == 0xE0 && *q < 0xA0) || (c == 0xED && *q > 0x9F) || (c == 0xF0 && *q < 0x90) || (c == 0xF4 && *q > 0x8F)) return false; while (n--) if ((*q++ & 0xC0) != 0x80) return false;
    }
    return true;
}
V loads(const Args& a) {
    if (a.n != 1 || a.named()) raise(E_TypeError, "orjson.loads() takes exactly one argument (" + std::to_string(a.n + (a.kw ? (int)a.kw->v.size() : 0)) + " given)"); V v = a[0]; std::string copy; const std::string* s = &copy; auto no = [](const char* m) { callv(*read_error, str(m), str(""), V::Int(0)); };
    if (v.is(K_STR)) s = &v.as<StrObj>()->s; else if (v.is(K_BYTES)) s = &v.as<BytesObj>()->s; else if (v.is(K_MEM)) copy = data(v); else no("Input must be bytes, bytearray, memoryview, or str");
    if (!(v.is(K_STR) && v.as<StrObj>()->ascii()) && !utf8(*s)) no(SURROGATES); if (s->empty()) no("Input is a zero-length, empty document"); Reader r{s->c_str(), s->c_str() + s->size(), s->c_str()}; return r.whole();
}
}
V mod_orj() {
    V m = new_module("_orj", {});
    for (auto f : {new NativeObj("dumps", dumps), new NativeObj("loads", loads)}) { f->mod = "orjson"; def(m, f->name, V(f)); }
    def(m, "float_text", FN { Buf o; put_float(o, number(a[0])); return str(o.text()); });      // for jiter
    def(m, "setup", FN { V** to[] = {&cls_dt, &cls_d, &cls_t, &cls_uuid, &cls_enum, &cls_fragment, &cls_error, &utc, &numpy_, &read_error}; int i = 0; for (auto t : to) *t = new V(a[i++]); cls_fragment->as<ClassObj>()->tp_name = "orjson.Fragment"; return V::Nil(); });
    return m;
}
}

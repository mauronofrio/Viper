// _accel: the native half of pylib/_json.py and pylib/_struct.py.
#include "viper_ext.hpp"
#include <cmath>
#include <cstdlib>
namespace vp {
using namespace ext;
#define FN [](const Args& a) -> V
namespace {
// ---------- json: reading ----------
void put_utf8(std::string& o, uint32_t c) {
    if (c < 0x80) o += (char)c; else if (c < 0x800) { o += (char)(0xC0 | c >> 6); o += (char)(0x80 | (c & 63)); }
    else if (c < 0x10000) { o += (char)(0xE0 | c >> 12); o += (char)(0x80 | (c >> 6 & 63)); o += (char)(0x80 | (c & 63)); }
    else { o += (char)(0xF0 | c >> 18); o += (char)(0x80 | (c >> 12 & 63)); o += (char)(0x80 | (c >> 6 & 63)); o += (char)(0x80 | (c & 63)); }
}
struct Stop { size_t at; };                        // "Expecting value": becomes StopIteration(index)
struct Reader {
    const std::string& s; bool strict; V obj_hook, pairs_hook, pfloat, pint, pconst, fail; std::vector<V> keys; int depth = 0;
    int64_t index(size_t b) const { int64_t n = 0; for (size_t i = 0; i < b && i < s.size(); ++i) n += (s[i] & 0xC0) != 0x80; return n; }
    [[noreturn]] void error(const char* msg, size_t at) { callv(fail, str(msg), str(s), V::Int(index(at))); raise(E_ValueError, msg); }
    void ws(size_t& i) const { while (i < s.size() && (s[i] == ' ' || s[i] == '\t' || s[i] == '\n' || s[i] == '\r')) ++i; }
    char at(size_t i) const { return i < s.size() ? s[i] : 0; }
    bool hex4(size_t i, uint32_t& n) { n = 0; for (int k = 0; k < 4; ++k) { char c = at(i + k); int d = c >= '0' && c <= '9' ? c - '0' : (c | 32) >= 'a' && (c | 32) <= 'f' ? (c | 32) - 'a' + 10 : -1; if (d < 0) return false; n = n << 4 | d; } return true; }
    std::string text(size_t& i) {                  // i: after the opening quote
        size_t begin = i - 1, b = i; std::string o; bool plain = true;
        for (;;) {
            i = plain_run(s.data(), i, s.size());
            if (i >= s.size()) error("Unterminated string starting at", begin);
            if (s[i] == '"') { if (plain) o = s.substr(b, i - b); else o.append(s, b, i - b); ++i; return o; }
            if (s[i] != '\\') { if (strict) error("Invalid control character at", i); ++i; continue; }
            plain = false; o.append(s, b, i - b); size_t esc = i++; if (i >= s.size()) error("Unterminated string starting at", begin);
            char c = s[i++];
            switch (c) {
                case '"': case '\\': case '/': o += c; break; case 'b': o += '\b'; break; case 'f': o += '\f'; break; case 'n': o += '\n'; break; case 'r': o += '\r'; break; case 't': o += '\t'; break;
                case 'u': {
                    uint32_t n, lo; if (!hex4(i, n)) error("Invalid \\uXXXX escape", i - 1); i += 4;
                    if (n >= 0xD800 && n < 0xDC00 && at(i) == '\\' && at(i + 1) == 'u' && hex4(i + 2, lo) && lo >= 0xDC00 && lo < 0xE000) { n = 0x10000 + ((n - 0xD800) << 10 | (lo - 0xDC00)); i += 6; }
                    put_utf8(o, n); break;
                }
                default: error("Invalid \\escape", esc);
            }
            b = i;
        }
    }
    V constant(const char* n, double v) { return pconst.none() ? V::Flt(v) : callv(pconst, str(n)); }
    V number(size_t& i) {
        size_t b = i, n = s.size(); bool neg = s[i] == '-', fl = false; if (neg) ++i; if (i >= n || s[i] < '0' || s[i] > '9') { if (neg && s.compare(i, 8, "Infinity") == 0) { i += 8; return constant("-Infinity", -INFINITY); } throw Stop{b}; }
        if (s[i] == '0') ++i; else while (i < n && s[i] >= '0' && s[i] <= '9') ++i; size_t digits = i - b - neg;
        auto digit = [&](size_t k) { return k < n && s[k] >= '0' && s[k] <= '9'; };
        if (i < n && s[i] == '.' && digit(i + 1)) { fl = true; ++i; while (digit(i)) ++i; }
        if (i < n && (s[i] | 32) == 'e') { size_t j = i + 1; if (j < n && (s[j] == '+' || s[j] == '-')) ++j; if (digit(j)) { fl = true; while (digit(j)) ++j; i = j; } }
        if (!fl && pint.none() && digits < 19) { int64_t x = 0; for (size_t k = b + neg; k < i; ++k) x = x * 10 + (s[k] - '0'); return V::Int(neg ? -x : x); }
        if (fl && pfloat.none()) return V::Flt(read_double(s.data() + b, s.data() + i)); std::string t = s.substr(b, i - b); if (fl) return pfloat.none() ? V::Flt(read_double(t.data(), t.data() + t.size())) : callv(pfloat, str(t)); if (pint.none() && digits > 4300) return callv(bi("int"), str(t)); return pint.none() ? bigint(t.c_str()) : callv(pint, str(t));
    }
    V key(size_t& i) {                              // the same few keys come again and again: they are kept
        size_t z = plain_run(s.data(), i, s.size()), n = z - i; if (z >= s.size() || s[z] != '"' || n > 64) return str(text(i)); const char* q = s.data() + i; i = z + 1; if (keys.empty()) keys.resize(256);
        uint64_t h = n; for (size_t k = 0; k < n; k += 8) { uint64_t w = 0; std::memcpy(&w, q + k, std::min<size_t>(8, n - k)); h = (h ^ w) * 0x9FB21C651E98DF25ull; h ^= h >> 32; }
        V& k = keys[h & 255]; if (k.set()) { auto& t = k.as<StrObj>()->s; if (t.size() == n && !std::memcmp(t.data(), q, n)) return k; } k = str(std::string(q, n)); return k;
    }
    V value(size_t& i) {
        if (i >= s.size()) throw Stop{i};
        switch (s[i]) {
            case '"': ++i; return str(text(i));
            case '{': { Deep d(*this); return object(i); }
            case '[': { Deep d(*this); return array(i); }
            case 'n': if (s.compare(i, 4, "null") == 0) { i += 4; return V::Nil(); } break;
            case 't': if (s.compare(i, 4, "true") == 0) { i += 4; return V::Bool(true); } break;
            case 'f': if (s.compare(i, 5, "false") == 0) { i += 5; return V::Bool(false); } break;
            case 'N': if (s.compare(i, 3, "NaN") == 0) { i += 3; return constant("NaN", NAN); } break;
            case 'I': if (s.compare(i, 8, "Infinity") == 0) { i += 8; return constant("Infinity", INFINITY); } break;
            case '-': case '0': case '1': case '2': case '3': case '4': case '5': case '6': case '7': case '8': case '9': return number(i);
        }
        throw Stop{i};
    }
    struct Deep { Reader& r; explicit Deep(Reader& x) : r(x) { if (++r.depth > 20000) raise(E_RecursionError, "maximum recursion depth exceeded while decoding a JSON object from a unicode string"); } ~Deep() { --r.depth; } };
    V inner(size_t& i) { try { return value(i); } catch (Stop& e) { error("Expecting value", e.at); } }
    V object(size_t& i) {
        V d = pairs_hook.none() ? dict() : V(); std::vector<V> pairs; ++i; ws(i);
        if (at(i) == '}') ++i;
        else for (;;) {
            if (at(i) != '"') error("Expecting property name enclosed in double quotes", i);
            V k = key(++i); ws(i); if (at(i) != ':') error("Expecting ':' delimiter", i); ++i; ws(i); V v = inner(i);
            if (d.set()) d.as<DictObj>()->put(k, v, hash(k)); else pairs.push_back(tuple({k, v}));
            ws(i); if (at(i) == '}') { ++i; break; } if (at(i) != ',') error("Expecting ',' delimiter", i); size_t comma = i++; ws(i); if (at(i) == '}') error("Illegal trailing comma before end of object", comma);
        }
        if (!d.set()) return callv(pairs_hook, list(std::move(pairs))); return obj_hook.none() ? d : callv(obj_hook, d);
    }
    V array(size_t& i) {
        std::vector<V> o; ++i; ws(i); if (at(i) == ']') { ++i; return list(std::move(o)); }
        for (;;) { o.push_back(inner(i)); ws(i); if (at(i) == ']') { ++i; return list(std::move(o)); } if (at(i) != ',') error("Expecting ',' delimiter", i); size_t comma = i++; ws(i); if (at(i) == ']') error("Illegal trailing comma before end of array", comma); }
    }
};
// ---------- json as pydantic reads it, from bytes ----------
// Only texts with nothing to say about: for any other the parser in pylib/pydantic_core/_pydantic_core/_json.py starts again, with its messages.
struct Quick {
    struct GiveUp {}; const char *p, *end; bool keep; std::unordered_map<std::string_view, V> keys; int depth = 0;
    [[noreturn]] static void no() { throw GiveUp(); }
    char ws() { while (p < end && (*p == ' ' || *p == '\n' || *p == '\t' || *p == '\r')) ++p; if (p == end) no(); return *p; }
    static void check(const char* b, const char* e) {      // is it UTF-8, without surrogates?
        for (auto q = (const unsigned char*)b, z = (const unsigned char*)e; q < z;) {
            uint64_t w; if (z - q >= 8 && (std::memcpy(&w, q, 8), !(w & 0x8080808080808080ull))) { q += 8; continue; }
            unsigned c = *q++; if (c < 0x80) continue; int n = c >= 0xC2 && c < 0xE0 ? 1 : (c & 0xF0) == 0xE0 ? 2 : c >= 0xF0 && c < 0xF5 ? 3 : 0; if (!n || z - q < n) no();
            if ((c == 0xE0 && *q < 0xA0) || (c == 0xED && *q > 0x9F) || (c == 0xF0 && *q < 0x90) || (c == 0xF4 && *q > 0x8F)) no(); while (n--) if ((*q++ & 0xC0) != 0x80) no();
        }
    }
    std::string_view plain() {                     // the text up to the closing quote; empty data(): there are escapes
        const char* b = p; p += plain_run(p, 0, (size_t)(end - p)); if (p == end || (unsigned char)*p < 32) no(); if (*p == '\\') { p = b; return {}; } check(b, p); return {b, (size_t)(p++ - b)};
    }
    uint32_t hex4() { if (end - p < 4) no(); uint32_t n = 0; for (int k = 0; k < 4; ++k) { char c = *p++; int d = c >= '0' && c <= '9' ? c - '0' : (c | 32) >= 'a' && (c | 32) <= 'f' ? (c | 32) - 'a' + 10 : -1; if (d < 0) no(); n = n << 4 | d; } return n; }
    std::string escaped() {
        std::string o; for (;;) {
            const char* b = p; p += plain_run(p, 0, (size_t)(end - p)); if (p == end || (unsigned char)*p < 32) no(); check(b, p); o.append(b, p); if (*p++ == '"') return o; if (p == end) no();
            switch (char c = *p++) {
                case '"': case '\\': case '/': o += c; break; case 'b': o += '\b'; break; case 'f': o += '\f'; break; case 'n': o += '\n'; break; case 'r': o += '\r'; break; case 't': o += '\t'; break;
                case 'u': { uint32_t n = hex4(); if (n >= 0xD800 && n < 0xE000) { if (n >= 0xDC00 || end - p < 6 || p[0] != '\\' || p[1] != 'u') no(); p += 2; uint32_t lo = hex4(); if (lo < 0xDC00 || lo > 0xDFFF) no(); n = 0x10000 + ((n - 0xD800) << 10 | (lo - 0xDC00)); } put_utf8(o, n); break; }
                default: no();
            }
        }
    }
    V text() { auto t = plain(); return t.data() ? str(std::string(t)) : str(escaped()); }
    V key() { auto t = plain(); if (!t.data()) return str(escaped()); auto f = keys.find(t); if (f != keys.end()) return f->second; V v = str(std::string(t)); keys.emplace(t, v); return v; }
    V number() {
        const char* b = p; bool neg = *p == '-', fl = false; if (neg) ++p; auto digit = [&] { return p < end && *p >= '0' && *p <= '9'; }; if (!digit()) no();
        if (*p == '0') { ++p; if (digit()) no(); } else while (digit()) ++p; size_t digits = p - b - neg;
        if (p < end && *p == '.') { fl = true; ++p; if (!digit()) no(); while (digit()) ++p; }
        if (p < end && (*p | 32) == 'e') { fl = true; ++p; if (p < end && (*p == '+' || *p == '-')) ++p; if (!digit()) no(); while (digit()) ++p; }
        if (!fl) { if (digits > 18) { if (digits > 4000) no(); return bigint(std::string(b, p).c_str()); } int64_t x = 0; for (const char* k = b + neg; k < p; ++k) x = x * 10 + (*k - '0'); return V::Int(neg ? -x : x); }
        if (digits > 4000) no(); return V::Flt(read_double(b, p));
    }
    bool word(const char* w, size_t n) { if ((size_t)(end - p) < n || std::memcmp(p, w, n)) no(); p += n; return true; }
    V value(char c) {
        switch (c) {
            case '"': ++p; return text();
            case '{': {
                if (++depth > 190) no(); V d = dict(); auto o = d.as<DictObj>(); ++p; c = ws(); if (c == '}') { ++p; --depth; return d; }
                for (int64_t n = 1;; ++n) {
                    if (c != '"') no(); ++p; V k = key(); if (ws() != ':') no(); ++p; { V v = value(ws()); o->put(k, v, hash(k)); } if (o->live < n) { if (keep) no(); --n; }
                    c = ws(); ++p; if (c == '}') break; if (c != ',') no(); c = ws();
                }
                --depth; return d;
            }
            case '[': {
                if (++depth > 190) no(); std::vector<V> o; ++p; c = ws(); if (c == ']') { ++p; --depth; return list(std::move(o)); }
                for (;;) { o.push_back(value(c)); c = ws(); ++p; if (c == ']') break; if (c != ',') no(); c = ws(); }
                --depth; return list(std::move(o));
            }
            case 'n': word("null", 4); return V::Nil(); case 't': word("true", 4); return V::Bool(true); case 'f': word("false", 5); return V::Bool(false);
            case '-': case '0': case '1': case '2': case '3': case '4': case '5': case '6': case '7': case '8': case '9': return number();
        }
        no();
    }
    V whole() { V v = value(ws()); while (p < end && (*p == ' ' || *p == '\n' || *p == '\t' || *p == '\r')) ++p; if (p != end) no(); return v; }
};
size_t offset(const std::string& s, int64_t idx) { size_t i = 0; while (i < s.size() && idx > 0) { ++i; while (i < s.size() && (s[i] & 0xC0) == 0x80) ++i; --idx; } return idx > 0 ? s.size() + 1 : i; }
// ---------- json: writing ----------
struct Out {                                       // a string that grows, written through a pointer
    std::string s; char *p, *e; Out() : s(480, 0), p(s.data()), e(p + s.size()) {}
    __attribute__((noinline)) void grow(size_t n) { size_t at = p - s.data(); s.resize(std::max(2 * s.size(), at + n + 64)); p = s.data() + at; e = s.data() + s.size(); }
    void need(size_t n) { if ((size_t)(e - p) < n) grow(n); }
    void append(const char* x, size_t n) {
        need(n); if (n > 16) std::memcpy(p, x, n); else if (n >= 8) { std::memcpy(p, x, 8); std::memcpy(p + n - 8, x + n - 8, 8); } else if (n >= 4) { std::memcpy(p, x, 4); std::memcpy(p + n - 4, x + n - 4, 4); } else for (size_t i = 0; i < n; ++i) p[i] = x[i];
        p += n; }
    void append(const std::string& x, size_t b, size_t n) { append(x.data() + b, n); }
    void operator+=(char c) { need(1); *p++ = c; } void operator+=(const char* x) { append(x, std::strlen(x)); } void operator+=(const std::string& x) { append(x.data(), x.size()); }
    std::string take() { s.resize(p - s.data()); return std::move(s); }
};
template <class O> void quote(O& o, const std::string& s, bool ascii) {
    static const char* H = "0123456789abcdef"; auto u = [&](uint32_t c) { o += "\\u"; for (int k = 12; k >= 0; k -= 4) o += H[c >> k & 15]; };
    size_t b = 0, n = s.size(), i = 0;
    const uint64_t one = 0x0101010101010101ull; uint64_t w; auto has = [&](uint64_t x) { return (x - one) & ~x; };      // a byte that is zero has its highest bit in it
    while (i + 8 <= n) { std::memcpy(&w, s.data() + i, 8); if ((((w - one * 32) | has(w ^ one * '"') | has(w ^ one * '\\') | (w + one)) | w) & one * 128) break; i += 8; }
    if (i + 8 > n) while (i < n && (unsigned char)s[i] >= 32 && s[i] != '"' && s[i] != '\\' && (unsigned char)s[i] < 0x7F) ++i;
    if (i == n) { o += '"'; o += s; o += '"'; return; }
    o += '"';
    while (i < n) {
        unsigned char c = s[i]; if (c >= 32 && c != '"' && c != '\\' && (c < 0x7F || !ascii)) { ++i; continue; }
        o.append(s, b, i - b);
        if (c < 0x80) { ++i; switch (c) { case '"': o += "\\\""; break; case '\\': o += "\\\\"; break; case '\n': o += "\\n"; break; case '\r': o += "\\r"; break; case '\t': o += "\\t"; break; case '\f': o += "\\f"; break; case '\b': o += "\\b"; break; default: u(c); } }
        else { int k = c >= 0xF0 ? 3 : c >= 0xE0 ? 2 : 1; uint32_t p = c & (0x3F >> k); for (++i; k-- && i < n; ++i) p = p << 6 | (s[i] & 63); if (p > 0xFFFF) { p -= 0x10000; u(0xD800 | p >> 10); u(0xDC00 | (p & 0x3FF)); } else u(p); }
        b = i;
    }
    o.append(s, b, n - b); o += '"';
}
// The plain values, for pydantic: a mask has 1 None, 2 bool, 4 int, 8 float, 16 str, of exactly those types. In JSON those with one obvious text.
int plain_bit(const V& v) { switch (v.t) { case NONE: return 1; case BOOL: return 2; case INT: return 4; case FLOAT: return 8; default: return v.is(K_STR) ? 16 : v.is(K_BIG) ? 4 : 0; } }
bool put_plain(std::string& o, const V& v, int64_t mask) {
    if (!(plain_bit(v) & mask)) return false;
    switch (v.t) {
        case NONE: o += "null"; return true; case BOOL: o += v.b ? "true" : "false"; return true; case INT: o += std::to_string(v.i); return true;
        case FLOAT: { if (!std::isfinite(v.f)) return false; std::string s = repr(v); if (s.find('e') != std::string::npos) return false; o += s; return true; }
        default: break;
    }
    if (!v.is(K_STR)) return false; auto& s = v.as<StrObj>()->s; for (size_t i = 0; (i = s.find('\xED', i)) != std::string::npos; ++i) if (i + 1 < s.size() && (unsigned char)s[i + 1] > 0x9F) return false;      // half a surrogate pair
    quote(o, s, false); return true;
}
// The run of plain fields from the i-th place of `flat` (key, value, key, value...); table: key -> (mask, or -1 for a field left out, text before it in JSON, name). It ends at the first field that isn't one.
template <class F> V fields_run(const V& flat, size_t i, const V& table, bool skip_none, F put) {
    auto& v = flat.as<ListObj>()->v; auto t = table.as<DictObj>();
    for (; i + 1 < v.size(); i += 2) {
        if (!v[i].is(K_STR)) break; V* e = t->get(v[i]); if (!e) break; auto& row = e->as<TupleObj>()->v; if (row[0].i < 0 || (skip_none && v[i + 1].none() && row[0].i)) continue; if (!put(row, v[i + 1])) break;
    }
    return V::Int((int64_t)i);
}
bool json_object(std::string& o, const V& dict, const V& table, bool skip_none) {
    o += '{'; auto t = table.as<DictObj>(); bool first = true;
    for (auto& e : dict.as<DictObj>()->es) if (e.k.set()) {
        V* r = e.k.is(K_STR) ? t->get(e.k) : nullptr; if (!r) return false; auto& row = r->as<TupleObj>()->v; if (row[0].i < 0 || (skip_none && e.v.none())) continue;
        if (!first) o += ','; first = false; o += data(row[1]); if (!put_plain(o, e.v, row[0].i)) return false;
    }
    o += '}'; return true;
}
V plain_object(const V& from, const V& table, bool skip_none) {
    V d = dict(); auto o = d.as<DictObj>(), t = table.as<DictObj>();
    for (auto& e : from.as<DictObj>()->es) if (e.k.set()) {
        V* r = e.k.is(K_STR) ? t->get(e.k) : nullptr; if (!r) return V::Nil(); auto& row = r->as<TupleObj>()->v; if (row[0].i < 0 || (skip_none && e.v.none())) continue;
        if (!(plain_bit(e.v) & row[0].i)) return V::Nil(); o->put(row[2], e.v);
    }
    return d;
}
const V* model_dict(const V& v, const V& cls) { if (!v.is(K_INST) || !is_(v.as<InstObj>()->cls, cls) || !v.as<InstObj>()->attrs.has_dict()) return nullptr; const V& d = v.as<InstObj>()->attrs.d(); return d.is(K_DICT) ? &d : nullptr; }
struct Writer {
    V markers, def, enc; std::string ksep, isep; bool sort, skip, nan; int mode; V indent; Out o; std::vector<Obj*> open;      // mode: 1 ascii, 2 utf-8, 0 call enc
    void line(int n) { if (indent.none()) return; o += '\n'; for (std::string i = data(indent); n-- > 0;) o += i; }
    void text(const V& s) { if (mode) quote(o, s.as<StrObj>()->s, mode == 1); else o += data(callv(enc, s)); }
    static bool names(const V& d, std::vector<std::pair<V, V>>& all) { auto& es = d.as<DictObj>()->es; all.reserve(es.size()); for (auto& x : es) if (x.k.set()) { if (!x.k.is(K_STR)) return false; all.emplace_back(x.k, x.v); } return true; }      // the entries, when all keys are strings
    std::string flt(const V& x) { double d = x.f; if (std::isfinite(d)) return repr(x); if (!nan) raise(E_ValueError, "Out of range float values are not JSON compliant: " + repr(x)); return std::isnan(d) ? "NaN" : d > 0 ? "Infinity" : "-Infinity"; }
    struct Enter { Writer& w; bool on; Enter(Writer& x, const V& v) : w(x), on(!x.markers.none()) { if (on) { for (Obj* p : w.open) if (p == v.o) raise(E_ValueError, "Circular reference detected"); w.open.push_back(v.o); } if (w.open.size() > 5000 || ++w.deep > 5000) raise(E_RecursionError, "maximum recursion depth exceeded while encoding a JSON object"); } ~Enter() { if (on) w.open.pop_back(); --w.deep; } }; int deep = 0, level = 0;
    void value(const V& v0) {
        if (mode && v0.is(K_STR)) { quote(o, v0.as<StrObj>()->s, mode == 1); return; }
        const V& v = v0.t == OBJ ? unwrapped(v0) : v0;
        switch (v.t) { case NONE: o += "null"; return; case BOOL: o += v.b ? "true" : "false"; return; case INT: o.need(24); o.p = std::to_chars(o.p, o.p + 24, v.i).ptr; return; case FLOAT: o.need(32); if (char* q = few_decimals(o.p, v.f)) o.p = q; else o += flt(v); return; default: break; }
        switch (v.kind()) {
            case K_STR: text(v); return; case K_BIG: o += repr(v); return;
            case K_LIST: case K_TUPLE: { Enter e(*this, v0); auto each = [&](auto& items) { if (items.empty()) { o += "[]"; return false; } o += '['; ++level; for (size_t i = 0; i < items.size(); ++i) { if (i) o += isep; line(level); V x = items[i]; value(x); } return true; }; if (!(v.is(K_LIST) ? each(v.as<ListObj>()->v) : each(v.as<TupleObj>()->v))) return; line(--level); o += ']'; return; }
            case K_DICT: {
                Enter e(*this, v0); if (!len(v0)) { o += "{}"; return; } o += '{'; ++level; bool first = true;
                auto item = [&](const V& k0, const V& x) {
                    if (mode && k0.is(K_STR)) { if (!first) o += isep; first = false; line(level); quote(o, k0.as<StrObj>()->s, mode == 1); o += ksep; value(x); return; }
                    const V& k = unwrapped(k0); std::string t; bool isstr = false;
                    if (k.is(K_STR)) isstr = true; else if (k.t == FLOAT) t = flt(k); else if (k.t == BOOL) t = k.b ? "true" : "false"; else if (k.none()) t = "null"; else if (k.t == INT || k.is(K_BIG)) t = repr(k);
                    else if (skip) return; else raise(E_TypeError, "keys must be str, int, float, bool or None, not " + to_str(getattr(type_of(k0), intern("__name__"))));
                    if (!first) o += isep; first = false; line(level); if (isstr) text(k); else text(str(t)); o += ksep; value(x);
                };
                if (v0.is(K_DICT) && !sort) { std::vector<V> all; all.reserve(2 * v.as<DictObj>()->es.size()); for (auto& x : v.as<DictObj>()->es) if (x.k.set()) { all.push_back(x.k); all.push_back(x.v); } for (size_t i = 0; i < all.size(); i += 2) item(all[i], all[i + 1]); }
                else if (std::vector<std::pair<V, V>> all; v0.is(K_DICT) && names(v, all)) { auto before = [](auto& a, auto& b) { return a.first.template as<StrObj>()->s < b.first.template as<StrObj>()->s; }; if (!std::is_sorted(all.begin(), all.end(), before)) std::sort(all.begin(), all.end(), before); for (auto& x : all) item(x.first, x.second); }
                else { static int it = intern("items"), st = intern("sort"); V l = list(to_vec(callm(v0, it))); if (sort) callm(l, st); for (auto& p : to_vec(l)) { auto kv = to_vec(p); item(kv[0], kv[1]); } }
                --level; if (!first) line(level); o += '}'; return;
            }
            default: { Enter e(*this, v0); value(callv(def, v0)); }
        }
    }
};
// ---------- struct ----------
struct Field { char c; int64_t off, size; };
struct Format : Obj { bool big = false; std::vector<Field> f; int64_t total = 0; Format() : Obj(K_ELLIPSIS) {} };
double half(uint16_t h) { int e = h >> 10 & 31, m = h & 1023; double v = e == 31 ? (m ? NAN : INFINITY) : e ? std::ldexp(1024 + m, e - 25) : std::ldexp(m, -24); return h >> 15 ? -v : v; }
Format& fmt_of(const V& v) { return *static_cast<Format*>(v.o); }
V read_values(const Format& f, const unsigned char* p) {
        auto o = TupleObj::make(f.f.size()); V r(o); size_t at = 0; auto put = [&](V x) { o->v[at++] = std::move(x); };
        for (auto& x : f.f) {
            auto q = p + x.off; if (x.c == 's' || x.c == 'c') { put(bytes(std::string((const char*)q, x.size))); continue; }
            if (x.c == 'p') { put(bytes(x.size ? std::string((const char*)q + 1, std::min<int64_t>(q[0], x.size - 1)) : std::string())); continue; }
            uint64_t u = 0; for (int k = 0; k < x.size; ++k) u |= (uint64_t)q[f.big ? x.size - 1 - k : k] << 8 * k;
            switch (x.c) {
                case 'd': { double d; std::memcpy(&d, &u, 8); put(V::Flt(d)); break; } case 'f': { float d; uint32_t w = (uint32_t)u; std::memcpy(&d, &w, 4); put(V::Flt(d)); break; } case 'e': put(V::Flt(half((uint16_t)u))); break;
                case '?': put(V::Bool(u)); break;
                case 'b': case 'h': case 'i': case 'l': case 'q': case 'n': { int sh = 64 - 8 * (int)x.size; put(V::Int((int64_t)(u << sh) >> sh)); break; }
                default: put(u >> 63 ? bigint(std::to_string(u).c_str()) : V::Int((int64_t)u));
            }
        }
        return r;
}
struct UnpackIter : IterObj {
    V fmt, b; size_t at = 0; UnpackIter(const V& f, const V& x) : fmt(f), b(x) { tname = "_struct.unpack_iterator"; }
    size_t left() const { return b.set() ? b.as<BytesObj>()->s.size() - at : 0; }
    bool next(V& o) override { if (!left()) { b = V(); return false; } auto& f = fmt_of(fmt); o = read_values(f, (const unsigned char*)b.as<BytesObj>()->s.data() + at); at += (size_t)f.total; return true; }
    V hint() override { return V::Int((int64_t)left() / fmt_of(fmt).total); }
};
V write_values(const Format& f, const V* v, size_t n) {      // None: the Python version decides
        if (n != f.f.size()) return V::Nil(); std::string o((size_t)f.total, '\0');
        for (size_t i = 0; i < n; ++i) {
            auto& x = f.f[i]; const V& w = v[i]; uint64_t u; if (x.size > 8 || x.c == 's' || x.c == 'p' || x.c == 'e' || x.c == 'c') { if (x.c == 's' && w.is(K_BYTES)) { auto& b = w.as<BytesObj>()->s; std::memcpy(&o[x.off], b.data(), std::min<size_t>(b.size(), x.size)); continue; } if (x.c == 'c' && w.is(K_BYTES) && w.as<BytesObj>()->s.size() == 1) { o[x.off] = w.as<BytesObj>()->s[0]; continue; } return V::Nil(); }
            if (x.c == 'd' || x.c == 'f') { if (w.t != FLOAT && w.t != INT) return V::Nil(); double d = w.t == FLOAT ? w.f : (double)w.i; if (x.c == 'd') std::memcpy(&u, &d, 8); else { float g = (float)d; if (std::isinf(g) && !std::isinf(d)) return V::Nil(); uint32_t k; std::memcpy(&k, &g, 4); u = k; } }
            else if (x.c == '?') { if (w.t != BOOL) return V::Nil(); u = w.b; }
            else { int64_t n; if (w.t == INT) n = w.i; else if (w.t == BOOL) n = w.b; else return V::Nil(); int bits = 8 * (int)x.size; bool sg = std::strchr("bhilqn", x.c); if (sg ? bits < 64 && (n < -(1LL << (bits - 1)) || n >= 1LL << (bits - 1)) : n < 0 || (bits < 64 && n >= 1LL << bits)) return V::Nil(); u = (uint64_t)n; }
            for (int k = 0; k < x.size; ++k) o[x.off + (f.big ? x.size - 1 - k : k)] = (char)(u >> 8 * k);
        }
        return bytes(std::move(o));
}
// The functions of the module and the methods of Struct. slow: the Python versions, for errors and unusual arguments.
enum { PACK, UNPACK, UNPACK_FROM, CALCSIZE, KINDS }; V *slow[2][KINDS], *layout; std::unordered_map<std::string, V>* formats;
V* format_of(const V& v) {                         // null: not a str, or a wrong format
    static V last_text, last; if (v.t == OBJ && v.o == last_text.o && last_text.set()) return &last;
    if (!v.is(K_STR)) return nullptr; auto& s = v.as<StrObj>()->s; auto i = formats->find(s);
    if (i == formats->end()) { V f = callv(*layout, v); if (formats->size() >= 200) formats->clear(); i = formats->emplace(s, f).first; } if (i->second.none()) return nullptr; last = i->second; last_text = v; return &last;
}
const std::string* plain_bytes(const V& v) { return v.is(K_BYTES) ? &v.as<BytesObj>()->s : nullptr; }
template <int kind, bool method> V fast(const Args& a) {
    static const int id = intern("format"); const int least = kind == PACK || kind == CALCSIZE ? 1 : 2;
    if (a.n >= least && !a.named()) {
        const V* t = &a[0]; if (method) { t = a[0].is(K_INST) ? a[0].as<InstObj>()->attrs.get(id) : nullptr; if (!t) return call(*slow[1][kind], a); }
        if (V* h = format_of(*t)) {
            V hold = *h; auto& f = fmt_of(hold); V r = V::Nil();
            if (kind == PACK) r = write_values(f, a.a + 1, (size_t)(a.n - 1)); else if (kind == CALCSIZE) r = V::Int(f.total);
            else if (auto s = plain_bytes(a[1]); s && a.n <= (kind == UNPACK_FROM ? 3 : 2)) {
                int64_t at = a.n == 3 ? a[2].t == INT ? a[2].i : -1 : 0, n = (int64_t)s->size(); if (at >= 0 && at <= n && (kind == UNPACK_FROM ? n - at >= f.total : n == f.total)) r = read_values(f, (const unsigned char*)s->data() + at);
            }
            if (!r.none()) return r;
        }
    }
    if (!method && kind == PACK && !a.n) raise(E_TypeError, "missing format argument"); if (!method && kind == UNPACK && a.n != 2 && !a.named()) raise(E_TypeError, "unpack expected 2 arguments, got " + std::to_string(a.n));
    return call(*slow[method][kind], a);
}
template <int kind> V hook_struct(const V& cls, const V& function, const char* name) {      // the function that takes the place of the Python version
    slow[0][kind] = new V(function); if (kind != CALCSIZE) { auto& at = cls.as<ClassObj>()->attrs; int id = intern(name); V* p = at.get(id); if (p) { slow[1][kind] = new V(*p); auto n = new NativeObj(name, fast<kind, true>); n->meth = true; at.put(id, V(n)); } }
    return V(new NativeObj(name, fast<kind, false>));
}
// ---------- addresses: the functions of urllib.parse for plain texts; None: let the Python version decide ----------
bool plain(const V& v) { return v.is(K_STR); }
const std::string& chars(const V& v) { return v.as<StrObj>()->s; }
V url_host(const V& netloc) {                       // (host, port or None) of a netloc
    const std::string& s = chars(netloc); size_t at = s.rfind('@'); std::string_view h = std::string_view(s).substr(at == std::string::npos ? 0 : at + 1), port; const size_t none = std::string_view::npos;
    if (size_t b = h.find('['); b != none) { h = h.substr(b + 1); size_t e = h.find(']'); if (e != none) { port = h.substr(e + 1); h = h.substr(0, e); size_t c = port.find(':'); port = c == none ? std::string_view() : port.substr(c + 1); } }
    else if (size_t c = h.find(':'); c != none) { port = h.substr(c + 1); h = h.substr(0, c); }
    return tuple({str(std::string(h)), port.empty() ? V::Nil() : str(std::string(port))});
}
V url_split(const V& url, const V& scheme0, bool fragments) {
    if (!plain(url) || !plain(scheme0)) return V::Nil(); std::string s, scheme = chars(scheme0); const std::string& all = chars(url); const size_t none = std::string::npos;
    for (unsigned char c : scheme) if (c <= ' ' || c >= 128) return V::Nil();
    size_t from = 0; while (from < all.size() && (unsigned char)all[from] <= ' ') ++from; s.reserve(all.size() - from);
    for (size_t i = from; i < all.size(); ++i) { unsigned char c = all[i]; if (c >= 128 || c == '[' || c == ']') return V::Nil(); if (c != '\t' && c != '\r' && c != '\n') s += (char)c; }
    auto letter = [](char c) { return (c | 32) >= 'a' && (c | 32) <= 'z'; }; std::string netloc, query, fragment; size_t i = s.find(':');
    if (i != none && i > 0 && letter(s[0])) { bool ok = true; for (size_t k = 0; k < i && ok; ++k) ok = letter(s[k]) || (s[k] >= '0' && s[k] <= '9') || s[k] == '+' || s[k] == '-' || s[k] == '.'; if (ok) { scheme = s.substr(0, i); for (char& c : scheme) if (c >= 'A' && c <= 'Z') c |= 32; s.erase(0, i + 1); } }
    if (s.compare(0, 2, "//") == 0) { size_t e = s.find_first_of("/?#", 2); netloc = s.substr(2, e == none ? none : e - 2); s = e == none ? "" : s.substr(e); }
    if (size_t e; fragments && (e = s.find('#')) != none) { fragment = s.substr(e + 1); s.erase(e); }
    if (size_t e = s.find('?'); e != none) { query = s.substr(e + 1); s.erase(e); }
    return tuple({str(std::move(scheme)), str(std::move(netloc)), str(std::move(s)), str(std::move(query)), str(std::move(fragment))});
}
V url_unsplit(const V& parts) {
    const V& t = unwrapped(parts); if (!t.is(K_TUPLE)) return V::Nil(); auto v = to_vec(t); if (v.size() != 5) return V::Nil(); for (auto& x : v) if (!plain(x)) return V::Nil();
    const std::string &scheme = chars(v[0]), &netloc = chars(v[1]), &path = chars(v[2]), &query = chars(v[3]), &fragment = chars(v[4]); std::string o; o.reserve(scheme.size() + netloc.size() + path.size() + query.size() + fragment.size() + 6); if (!scheme.empty()) { o += scheme; o += ':'; }
    if (!netloc.empty()) { o += "//"; o += netloc; if (!path.empty() && path[0] != '/') o += '/'; } else if (path.compare(0, 2, "//") == 0) o += "//"; else if (!scheme.empty() && (path.empty() || path[0] == '/')) return V::Nil();      // the list uses_netloc says
    o += path; if (!query.empty()) { o += '?'; o += query; } if (!fragment.empty()) { o += '#'; o += fragment; } return str(std::move(o));
}
V url_quote(const V& text, const V& safe) {         // of a str or of bytes
    if (!plain(safe) || !(plain(text) || text.is(K_BYTES))) return V::Nil(); const std::string& s = plain(text) ? chars(text) : text.as<BytesObj>()->s; struct Set { uint64_t w[4]; bool operator[](unsigned char c) const { return w[c >> 6] >> (c & 63) & 1; } } ok{{0x03FF600000000000ull, 0x47FFFFFE87FFFFFEull, 0, 0}};      // digits - . and letters _ ~
    for (unsigned char c : chars(safe)) if (c < 128) ok.w[c >> 6] |= 1ull << (c & 63);
    size_t n = 0; for (size_t i = 0; i < s.size(); ++i) { unsigned char c = s[i]; n += !ok[c]; if (c == 0xED && plain(text) && i + 1 < s.size() && (unsigned char)s[i + 1] >= 0xA0) return V::Nil(); }      // half of a surrogate pair cannot be encoded
    if (!n) return plain(text) ? text : str(s); std::string o; o.reserve(s.size() + 2 * n); for (unsigned char c : s) if (ok[c]) o += (char)c; else { o += '%'; o += "0123456789ABCDEF"[c >> 4]; o += "0123456789ABCDEF"[c & 15]; } return str(std::move(o));
}
bool utf8(const std::string& s) {
    for (size_t i = 0; i < s.size();) {
        unsigned char c = s[i]; if (c < 128) { ++i; continue; } const int n = c >= 0xC2 && c < 0xE0 ? 1 : c >= 0xE0 && c < 0xF0 ? 2 : c >= 0xF0 && c < 0xF5 ? 3 : 0; if (!n || i + (size_t)n >= s.size()) return false;
        const unsigned char d = s[i + 1]; if (d < (c == 0xE0 ? 0xA0 : c == 0xF0 ? 0x90 : 0x80) || d > (c == 0xED ? 0x9F : c == 0xF4 ? 0x8F : 0xBF)) return false; for (int k = 2; k <= n; ++k) if (((unsigned char)s[i + k] & 0xC0) != 0x80) return false; i += n + 1;
    }
    return true;
}
V url_unquote(const V& text) {                      // as UTF-8; each run of ASCII characters is decoded by itself
    if (!plain(text)) return V::Nil(); const std::string& s = chars(text); auto hex = [](unsigned char c) { return c >= '0' && c <= '9' ? c - '0' : (c | 32) >= 'a' && (c | 32) <= 'f' ? (c | 32) - 'a' + 10 : -1; };
    std::string o, run; o.reserve(s.size()); for (size_t i = 0; i < s.size();) {
        if ((unsigned char)s[i] >= 128) { o += s[i++]; continue; } run.clear(); bool high = false;
        for (; i < s.size() && (unsigned char)s[i] < 128; ++i) { int a, b; if (s[i] == '%' && i + 2 < s.size() && (a = hex(s[i + 1])) >= 0 && (b = hex(s[i + 2])) >= 0) { run += (char)(a << 4 | b); high = high || a > 7; i += 2; } else run += s[i]; }
        if (high && !utf8(run)) return V::Nil(); o += run;
    }
    return str(std::move(o));
}
// ---------- texts for HTML ----------
V escaped(const V& x, int64_t mode) {
    const V& v = unwrapped(x); std::string own; const bool plain = v.is(K_STR); if (!plain) own = data(v); const std::string& s = plain ? v.as<StrObj>()->s : own; std::string o; size_t from = 0;
    for (size_t i = 0; i < s.size(); ++i) {
        const char* r; switch (s[i]) { case '&': r = "&amp;"; break; case '<': r = "&lt;"; break; case '>': r = "&gt;"; break; case '"': r = mode == 0 ? nullptr : mode == 1 ? "&quot;" : "&#34;"; break; case '\'': r = mode == 0 ? nullptr : mode == 1 ? "&#x27;" : "&#39;"; break; default: continue; }
        if (r) { o.append(s, from, i - from); o += r; from = i + 1; }
    }
    if (!from) return v; o.append(s, from, std::string::npos); return str(std::move(o));
}
V text_of(const V& cls, const V& text) { auto o = new InstObj; V r(o); o->cls = cls; o->payload = unwrapped(text); return r; }
}
V mod_accel() {
    V m = new_module("_accel", {});
    def(m, "json_scan", FN {                       // (text, index, strict, object_hook, pairs_hook, parse_float, parse_int, parse_constant, fail) -> (value, end), or the index where no value is
        Reader r{unwrapped(a[0]).as<StrObj>()->s, truth(a[2]), a[3], a[4], a[5], a[6], a[7], a[8]}; bool ascii = (int64_t)r.s.size() == len(a[0]); int64_t idx = integer(a[1]);
        if (idx < 0) raise(E_ValueError, "idx cannot be negative"); size_t i = ascii ? (size_t)idx : offset(r.s, idx);
        try { V v = r.value(i); return tuple({v, V::Int(ascii ? (int64_t)i : r.index(i))}); } catch (Stop& e) { return V::Int(ascii ? (int64_t)e.at : r.index(e.at)); } });
    def(m, "flat_items", FN { auto r = new ListObj; V l(r); auto& es = a[0].as<DictObj>()->es; r->v.reserve(es.size() * 2); for (auto& e : es) if (e.k.set()) { r->v.push_back(e.k); r->v.push_back(e.v); } return l; });      // of a dict: [key, value, key, value...]
    def(m, "json_fields", FN {                     // (list of texts, flat, i, table, first, skip_none) -> where the run ends
        std::string o; bool first = truth(a[4]); V r = fields_run(a[1], (size_t)integer(a[2]), a[3], truth(a[5]), [&](auto& row, const V& v) {
            size_t n = o.size(); if (!first || n) o += ','; o += data(row[1]); if (put_plain(o, v, row[0].i)) return true; o.resize(n); return false; });
        if (!o.empty()) a[0].as<ListObj>()->v.push_back(str(std::move(o))); return r; });
    // The same for a whole dict: its text, or a dict; None if a value or a key isn't in the table.
    def(m, "json_object", FN { std::string o; return json_object(o, a[0], a[1], truth(a[2])) ? str(std::move(o)) : V::Nil(); });      // (dict, table, skip_none)
    def(m, "plain_object", FN { return plain_object(a[0], a[1], truth(a[2])); });      // (dict, table, skip_none)
    // Models of exactly this class: one, or a list. (value, class, table, skip_none)
    def(m, "json_model", FN { std::string o; const V* d = model_dict(a[0], a[1]); return d && json_object(o, *d, a[2], truth(a[3])) ? str(std::move(o)) : V::Nil(); });
    def(m, "json_models", FN {
        std::string o = "["; bool skip = truth(a[3]); for (auto& x : a[0].as<ListObj>()->v) { const V* d = model_dict(x, a[1]); if (o.size() > 1) o += ','; if (!d || !json_object(o, *d, a[2], skip)) return V::Nil(); } o += ']'; return str(std::move(o)); });
    def(m, "plain_model", FN {                     // (class, dict, rows as in take_plain) -> (new instance of a pydantic model, how many fields were there), None if a field needs more than that
        V out = dict(), there = set_(); auto d = a[1].as<DictObj>(), o = out.as<DictObj>(); auto s = there.as<SetObj>();
        for (auto& row : a[2].as<ListObj>()->v) {
            auto& r = row.as<TupleObj>()->v; if (r[0].none()) return V::Nil(); V* e = d->get(r[0]); if (!e) { if (r.size() < 4) return V::Nil(); o->put(r[2], r[3]); continue; }
            if (!(plain_bit(*e) & r[1].i)) return V::Nil(); o->put(r[2], *e); s->add(r[2]);
        }
        static const int ids[] = {intern("__pydantic_extra__"), intern("__pydantic_private__"), intern("__pydantic_fields_set__")};
        auto i = new InstObj; V r(i); i->cls = a[0]; i->attrs.start_dict(ids, {V::Nil(), V::Nil(), there}, out); return tuple({r, V::Int(s->used)}); });
    def(m, "plain_fields", FN {                    // (dict, flat, i, table, skip_none) -> where the run ends
        auto d = a[0].as<DictObj>(); return fields_run(a[1], (size_t)integer(a[2]), a[3], truth(a[4]), [&](auto& row, const V& v) { if (!(plain_bit(v) & row[0].i)) return false; d->put(row[2], v); return true; }); });
    def(m, "take_plain", FN {                      // (dict, rows, i, out, there, used or None): the values that need no validation, up to the first that does; a row: (key or None, mask, name[, default])
        auto d = a[0].as<DictObj>(), out = a[3].as<DictObj>(); auto there = a[4].as<SetObj>(); auto used = a[5].none() ? nullptr : a[5].as<SetObj>(); auto& rows = a[1].as<ListObj>()->v; size_t i = (size_t)integer(a[2]);
        for (; i < rows.size(); ++i) {
            auto& r = rows[i].as<TupleObj>()->v; if (r[0].none()) break; V* e = d->get(r[0]); if (!e) { if (r.size() < 4) break; out->put(r[2], r[3]); continue; }
            if (!(plain_bit(*e) & r[1].i)) break; out->put(r[2], *e); there->add(r[2]); if (used) used->add(r[0]);
        }
        return V::Int((int64_t)i); });
    def(m, "is_plain", FN { return V::Bool(plain_bit(a[0]) & a[1].i); });      // (value, mask)
    def(m, "plain_dict", FN { int64_t mask = a[1].i; for (auto& e : a[0].as<DictObj>()->es) if (e.k.set() && !(e.k.is(K_STR) && plain_bit(e.v) & mask)) return V::Bool(false); return V::Bool(true); });      // (dict, mask of the values): text keys and plain values?
    def(m, "all_plain", FN { int64_t mask = a[1].i; for (auto& x : a[0].as<ListObj>()->v) if (!(plain_bit(x) & mask)) return V::Bool(false); return V::Bool(true); });      // (list, mask)
    def(m, "json_list", FN {                       // (list, mask) -> its text, None if not all are plain
        std::string o = "["; int64_t mask = a[1].i; for (auto& x : a[0].as<ListObj>()->v) { if (o.size() > 1) o += ','; if (!put_plain(o, x, mask)) return V::Nil(); } o += ']'; return str(std::move(o)); });
    def(m, "json_dict", FN {                       // (dict with text keys, mask of the values) -> its text, None if it isn't one
        std::string o = "{"; int64_t mask = a[1].i; for (auto& e : a[0].as<DictObj>()->es) if (e.k.set()) { if (o.size() > 1) o += ','; if (!put_plain(o, e.k, 16)) return V::Nil(); o += ':'; if (!put_plain(o, e.v, mask)) return V::Nil(); } o += '}'; return str(std::move(o)); });
    def(m, "json_quick", FN {                      // (bytes, keep) -> (value,), or None when the slow parser is needed; keep: also for a key twice in an object
        if (!a[0].is(K_BYTES)) return V::Nil(); V hold = a[0]; std::string t = data(a[0]); Quick q{t.data(), t.data() + t.size(), truth(a[1])}; try { return tuple({q.whole()}); } catch (Quick::GiveUp&) { return V::Nil(); } });
    def(m, "iso_quick", FN {                       // (bytes, 0 datetime, 1 date, 2 time) -> its parts and the offset in seconds or None; None: not in the usual form, or out of range
        const std::string t = data(a[0]); const char *p = t.data(), *e = p + t.size(); const int what = (int)integer(a[1]); int64_t v[7] = {0, 0, 0, 0, 0, 0, 0}; V off = V::Nil();
        auto two = [&](int64_t& x) { if (e - p < 2 || p[0] < '0' || p[0] > '9' || p[1] < '0' || p[1] > '9') return false; x = (p[0] - '0') * 10 + p[1] - '0'; p += 2; return true; }; auto is = [&](char c) { return p < e && *p == c && ++p; };
        if (what != 2) {
            int64_t hi, lo; if (!two(hi) || !two(lo) || !is('-') || !two(v[1]) || !is('-') || !two(v[2])) return V::Nil(); int64_t y = v[0] = hi * 100 + lo; static const int days[] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
            if (!y || v[1] < 1 || v[1] > 12 || v[2] < 1 || v[2] > days[v[1] - 1] + (v[1] == 2 && y % 4 == 0 && (y % 100 || y % 400 == 0))) return V::Nil();
            if (what == 1) return p == e ? tuple({V::Int(y), V::Int(v[1]), V::Int(v[2])}) : V::Nil(); if (!is('T') && !is(' ') && !is('t') && !is('_')) return V::Nil();
        }
        if (!two(v[3]) || !is(':') || !two(v[4]) || v[3] > 23 || v[4] > 59) return V::Nil();
        if (is(':')) { if (!two(v[5]) || v[5] > 59) return V::Nil(); if (is('.')) { int n = 0; while (p < e && *p >= '0' && *p <= '9') { if (++n > 6) return V::Nil(); v[6] = v[6] * 10 + *p++ - '0'; } if (!n) return V::Nil(); while (n++ < 6) v[6] *= 10; } }
        if (p < e) { if (is('Z') || is('z')) off = V::Int(0); else { int64_t h, n, sign = is('+') ? 1 : is('-') ? -1 : 0; if (!sign || !two(h)) return V::Nil(); is(':'); if (!two(n) || n > 59 || h > 23) return V::Nil(); off = V::Int(sign * (h * 3600 + n * 60)); } if (p != e) return V::Nil(); }
        if (what == 2) return tuple({V::Int(v[3]), V::Int(v[4]), V::Int(v[5]), V::Int(v[6]), off}); return tuple({V::Int(v[0]), V::Int(v[1]), V::Int(v[2]), V::Int(v[3]), V::Int(v[4]), V::Int(v[5]), V::Int(v[6]), off}); });
    def(m, "json_string", FN { Reader r{unwrapped(a[0]).as<StrObj>()->s, truth(a[2]), V::Nil(), V::Nil(), V::Nil(), V::Nil(), V::Nil(), a[3]}; size_t i = offset(r.s, integer(a[1])); std::string t = r.text(i); return tuple({str(t), V::Int(r.index(i))}); });
    def(m, "json_quote", FN { const V& s = unwrapped(a[0]); if (!s.is(K_STR)) raise(E_TypeError, "first argument must be a string, not " + to_str(getattr(type_of(a[0]), intern("__name__")))); std::string o; quote(o, s.as<StrObj>()->s, truth(a[1])); return str(o); });
    def(m, "json_write", FN { Writer w{a[1], a[2], a[3], data(a[4]), data(a[5]), truth(a[6]), truth(a[7]), truth(a[8]), (int)integer(a[9]), a[10]}; w.value(a[0]); return str(w.o.take()); });
    def(m, "escape", FN { return escaped(a[0], integer(a[1])); });      // (text, 0 | 1 html.escape with quotes | 2 markupsafe)
    def(m, "url_host", FN { return url_host(a[0]); }); def(m, "url_split", FN { return url_split(a[0], a[1], truth(a[2])); }); def(m, "url_unsplit", FN { return url_unsplit(a[0]); });
    def(m, "url_quote", FN { return url_quote(a[0], a[1]); }); def(m, "url_unquote", FN { return url_unquote(a[0]); });
    def(m, "unseen", FN { return V::Bool(unseen()); });
    def(m, "plain_value", FN { const V* p = a[1].is(K_STR) ? plain_value(a[0], name_id(a[1]), false) : nullptr; return p ? *p : a[2]; });      // (object, name, what to give back when Python has to look)
    def(m, "lazy_ask", FN { lazy_ask = a[0]; lazy_empty = a[1]; return a[0]; });      // its __getattr__, which asks the wrapped object, and what it holds before there is one
    def(m, "lazy_get", FN { lazy_get = a[0]; return a[0]; });      // decorates the __getattribute__ of LazyObject, which leaves alone the values without a _mask_wrapped: for those it need not run
    def(m, "field_value", FN { const V* p = a[1].is(K_STR) ? plain_value(a[0], name_id(a[1]), true) : nullptr; return p ? *p : a[2]; });      // the same, but nothing for objects with o[k]
    def(m, "from_dicts", FN {                      // (list of dicts, key, none): the value in the last one that has it; none: nobody has it, or one is no simple dict
        static const int in = intern("__contains__"), gi = intern("__getitem__"); if (!a[0].is(K_LIST) || !a[1].is(K_STR)) return a[2]; auto& v = a[0].as<ListObj>()->v;
        for (size_t i = v.size(); i--;) {
            const V& d = v[i]; if (d.is(K_INST)) for (int id : {in, gi}) { const V* f = d.as<InstObj>()->c()->lookup(id); if (f && f->is(K_FUNC)) return a[2]; }
            const V& u = unwrapped(d); if (!u.is(K_DICT)) return a[2]; if (const V* x = u.as<DictObj>()->get(a[1])) return *x;
        }
        return a[2]; });
    def(m, "number_text", FN {                     // (digits, decimal separator, places or None), None: not so simple
        if (!a[0].is(K_STR) || !a[1].is(K_STR) || (a[2].t != INT && !a[2].none())) return V::Nil(); const std::string& s = a[0].as<StrObj>()->s; const size_t p = s.find('.'), end = p == std::string::npos ? s.size() : p;
        if (s.empty() || (p != s.npos && s.find('.', p + 1) != s.npos) || std::any_of(s.begin(), s.end(), [](char c) { return c & 128; }) || (a[2].t == INT && (a[2].i < 0 || a[2].i > 1000))) return V::Nil();
        std::string o(s, 0, end), d = p == s.npos ? std::string() : s.substr(p + 1); if (a[2].t == INT) d.resize((size_t)a[2].i, '0'); if (!d.empty()) { o += a[1].as<StrObj>()->s; o += d; } return str(std::move(o)); });
    def(m, "text_of", FN { return text_of(a[0], a[1]); });              // (class that derives from str, text): what str.__new__ does
    def(m, "escaped", FN { return text_of(a[0], escaped(a[1], integer(a[2]))); });      // (class that derives from str, text, as above)
    def(m, "b64_encode", FN {                      // (data[, line end])
        std::string own; const bool plain = a[0].is(K_BYTES); if (!plain) own = data(a[0]); const std::string& s = plain ? a[0].as<BytesObj>()->s : own; std::string o; o.reserve(s.size() / 3 * 4 + 5); const char* T = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"; auto p = (const unsigned char*)s.data(); size_t n = s.size(), i = 0;
        for (; i + 2 < n; i += 3) { uint32_t w = p[i] << 16 | p[i + 1] << 8 | p[i + 2]; char t[4] = {T[w >> 18], T[w >> 12 & 63], T[w >> 6 & 63], T[w & 63]}; o.append(t, 4); }
        if (n - i == 1) { uint32_t w = p[i] << 4; o += T[w >> 6]; o += T[w & 63]; o += "=="; } else if (n - i == 2) { uint32_t w = (p[i] << 8 | p[i + 1]) << 2; o += T[w >> 12]; o += T[w >> 6 & 63]; o += T[w & 63]; o += '='; }
        if (a.n > 1 && truth(a[1])) o += '\n'; return bytes(std::move(o)); });
    def(m, "b64_decode", FN {                      // clean input only: None sends anything odd to the Python version
        const std::string s = data(a[0]); static signed char R[256]; static bool ready = false; if (!ready) { std::memset(R, -1, 256); const char* T = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"; for (int i = 0; i < 64; ++i) R[(unsigned char)T[i]] = (signed char)i; ready = true; }
        size_t n = s.size(), pad = 0; if (n % 4) return V::Nil(); while (pad < 2 && n && s[n - 1] == '=') { --n; ++pad; } std::string o; o.reserve(n / 4 * 3 + 3); uint32_t w = 0;
        for (size_t i = 0; i < n; ++i) { int v = R[(unsigned char)s[i]]; if (v < 0) return V::Nil(); w = w << 6 | (uint32_t)v; if (i % 4 == 3) { char t[3] = {(char)(w >> 16), (char)(w >> 8), (char)w}; o.append(t, 3); w = 0; } }
        if (pad == 1) { o += (char)(w >> 10); o += (char)(w >> 2); } else if (pad == 2) o += (char)(w >> 4); return bytes(std::move(o)); });
    def(m, "unhex", FN { const std::string s = data(a[0]); std::string o(s.size() / 2, 0); auto v = [](char c) { return c >= '0' && c <= '9' ? c - '0' : (c | 32) >= 'a' && (c | 32) <= 'f' ? (c | 32) - 'a' + 10 : -1; }; for (size_t i = 0; i < o.size(); ++i) { int h = v(s[2 * i]), l = v(s[2 * i + 1]); if (h < 0 || l < 0) return V::Nil(); o[i] = (char)(h << 4 | l); } return bytes(std::move(o)); });
    def(m, "crc32", FN { static uint32_t T[8][256]; if (!T[0][1]) { for (uint32_t i = 0; i < 256; ++i) { uint32_t c = i; for (int k = 0; k < 8; ++k) c = c >> 1 ^ (c & 1 ? 0xEDB88320u : 0); T[0][i] = c; } for (int j = 1; j < 8; ++j) for (int i = 0; i < 256; ++i) T[j][i] = T[j - 1][i] >> 8 ^ T[0][T[j - 1][i] & 255]; }
        const std::string s = data(a[0]); uint32_t c = ~(uint32_t)integer(a[1]); size_t i = 0, n = s.size(); for (; i + 8 <= n; i += 8) { uint32_t x, y; std::memcpy(&x, &s[i], 4); std::memcpy(&y, &s[i + 4], 4); x ^= c; c = T[7][x & 255] ^ T[6][x >> 8 & 255] ^ T[5][x >> 16 & 255] ^ T[4][x >> 24] ^ T[3][y & 255] ^ T[2][y >> 8 & 255] ^ T[1][y >> 16 & 255] ^ T[0][y >> 24]; }
        for (; i < n; ++i) c = T[0][(c ^ (unsigned char)s[i]) & 255] ^ c >> 8; return V::Int((int64_t)(uint32_t)~c); });
    def(m, "struct_format", FN { auto f = new Format; V r(f); f->big = truth(a[0]); f->total = integer(a[2]); for (auto& x : to_vec(a[1])) { auto t = to_vec(x); f->f.push_back({data(t[0])[0], integer(t[1]), integer(t[2])}); } return r; });
    def(m, "struct_unpack", FN {                   // (format, data, offset)
        auto& f = fmt_of(a[0]); const V& b = unwrapped(a[1]); std::string copy; const std::string* s; if (b.is(K_BYTES)) s = &b.as<BytesObj>()->s; else { copy = data(a[1]); s = &copy; }
        int64_t at = integer(a[2]); if (at < 0 || at + f.total > (int64_t)s->size()) raise(E_ValueError, "buffer too small"); return read_values(f, (const unsigned char*)s->data() + at); });
    def(m, "struct_iterator", FN { return V(new UnpackIter(a[0], a[1])); });      // (format, bytes)
    def(m, "struct_pack", FN { auto v = to_vec(a[1]); return write_values(fmt_of(a[0]), v.data(), v.size()); });      // (format, values) -> bytes, or None: let the Python version decide
    def(m, "struct_setup", FN {                    // (Struct, pack, unpack, unpack_from, calcsize, format -> struct_format) -> native pack, unpack, unpack_from, calcsize
        formats = new std::unordered_map<std::string, V>; layout = new V(a[5]); V p = hook_struct<PACK>(a[0], a[1], "pack"), u = hook_struct<UNPACK>(a[0], a[2], "unpack"), f = hook_struct<UNPACK_FROM>(a[0], a[3], "unpack_from"), c = hook_struct<CALCSIZE>(a[0], a[4], "calcsize"); ++class_ver; return tuple({p, u, f, c}); });
    return m;
}
}

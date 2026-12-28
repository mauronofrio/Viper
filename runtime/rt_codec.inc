// Text encodings and memoryview. Charmap tables come from the building Python (see build.py).
#include "gen_charmap.inc"
static const V& mem_snap(const V& v) { auto m = v.as<MemObj>(); m->snap = bytes(m->copy()); return m->snap; }
static int64_t mem_len(const V& v) { auto m = v.as<MemObj>(); if (!m->open) raise(E_ValueError, "operation forbidden on released memoryview object"); return m->n; }
static V mem_get(const V& c, const V& k) {
    auto m = c.as<MemObj>(); mem_len(c);
    if (k.is(K_SLICE)) { int64_t a, st, n; slice_idx(k.as<SliceObj>(), m->n, a, st, n); return V(new MemObj(*m, m->off + a * m->step, n, m->step * st, m->ro)); }
    int64_t i = index_of(k); if (i < 0) i += m->n; if (i < 0 || i >= m->n) raise(E_IndexError, "index out of bounds on dimension 1"); return V::Int((unsigned char)m->at(i));
}
static void mem_set(const V& c, const V& k, const V& v) {
    auto m = c.as<MemObj>(); mem_len(c); if (m->ro) raise(E_TypeError, "cannot modify read-only memory");
    if (k.is(K_SLICE)) {
        int64_t a, st, n; slice_idx(k.as<SliceObj>(), m->n, a, st, n); const V& x = uw(v); if (!x.is(K_BYTES)) raise(E_TypeError, "a bytes-like object is required, not '" + tname(v) + "'"); std::string s = x.as<BytesObj>()->s;
        if ((int64_t)s.size() != n) raise(E_ValueError, "memoryview assignment: lvalue and rvalue have different structures"); for (int64_t i = 0; i < n; ++i) m->at(a + i * st) = s[i]; return;
    }
    int64_t i = index_of(k); if (i < 0) i += m->n; if (i < 0 || i >= m->n) raise(E_IndexError, "index out of bounds on dimension 1"); if (!is_int(v)) raise(E_TypeError, "memoryview: invalid type for format 'B'"); int64_t x = index_of(v); if (x < 0 || x > 255) raise(E_ValueError, "memoryview: invalid value for format 'B'"); m->at(i) = (char)x;
}
static bool mem_attr(const V& o, int id, V& out) {
    auto m = o.as<MemObj>(); const std::string& n = name_str(id);
    if (n == "nbytes") out = V::Int(m->n); else if (n == "itemsize" || n == "ndim") out = V::Int(1); else if (n == "format") out = str("B"); else if (n == "readonly") out = V::Bool(m->ro); else if (n == "obj") out = m->raw ? m->owner : m->base; else if (n == "shape") out = tuple({V::Int(m->n)}); else if (n == "strides") out = tuple({V::Int(m->step)}); else if (n == "contiguous" || n == "c_contiguous" || n == "f_contiguous") out = V::Bool(m->step == 1); else if (n == "suboffsets") out = tuple({}); else return false;
    return true;
}
static V mem_new(const Args& a) { a.need(1, 1, "memoryview"); static int bu = intern("__buffer__"); if (a[0].is(K_INST)) if (const V* f = class_lookup(a[0], bu)) return call_unbound(*f, a[0], V::Int(0)); const V& b = a[0].is(K_INST) ? uw(a[0]) : a[0]; if (b.is(K_MEM)) { auto m = b.as<MemObj>(); mem_len(b); return V(new MemObj(*m, m->off, m->n, m->step, m->ro)); } if (!b.is(K_BYTES)) raise(E_TypeError, "memoryview: a bytes-like object is required, not '" + tname(a[0]) + "'"); return V(new MemObj(b, 0, len(b), 1, !b.as<BytesObj>()->mut)); }
static void init_mem() {
    reg(K_MEM, "tobytes", FN { return bytes(a[0].as<MemObj>()->copy()); }); reg(K_MEM, "tolist", FN { return list(to_vec(mem_snap(a[0]))); });
    reg(K_MEM, "hex", FN { static int id = intern("hex"); return callm(mem_snap(a[0]), id); });
    reg(K_MEM, "release", FN { a[0].as<MemObj>()->release(); return V::Nil(); }); reg(K_MEM, "__enter__", FN { return a[0]; }); reg(K_MEM, "__exit__", FN { a[0].as<MemObj>()->release(); return V::Nil(); });
    reg(K_MEM, "toreadonly", FN { auto m = a[0].as<MemObj>(); return V(new MemObj(*m, m->off, m->n, m->step, true)); });
    reg(K_MEM, "cast", FN { std::string f = S(a[1]); if (f != "B" && f != "@B") raise(E_NotImplementedError, "memoryview.cast() only supports format 'B' in Viper"); return a[0]; });
}

// ---------- codecs ----------
[[noreturn]] static void bad_text(const V& cls, const std::string& enc, const V& obj, int64_t a, int64_t b, const std::string& why) { throw_exc(mkexc(cls, {str(enc), obj, V::Int(a), V::Int(b), str(why)})); }
static std::string uni_err_str(const V& cls, const std::vector<V>& a) {
    int64_t s = index_of(a[2]), e = index_of(a[3]); std::string h = "'" + to_str(a[0]) + "' codec can't "; bool one = e == s + 1; char t[16];
    if (a[1].is(K_BYTES)) { std::snprintf(t, 16, "0x%02x", s >= 0 && s < len(a[1]) ? (unsigned char)a[1].as<BytesObj>()->s[s] : 0); h += one ? std::string("decode byte ") + t : "decode bytes"; }
    else { if (one) { uint32_t c = cps(S(a[1]))[s]; std::snprintf(t, 16, c < 0x100 ? "\\x%02x" : c < 0x10000 ? "\\u%04x" : "\\U%08x", c); h += std::string("encode character '") + t + "'"; } else h += "encode characters"; }
    return h + " in position " + std::to_string(s) + (one ? "" : "-" + std::to_string(e - 1)) + ": " + to_str(a[4]);
}
// Handlers of codecs.register_error. The answer: what to put in place of the characters from a to b, and where to go on.
static std::unordered_map<std::string, V>& err_handlers() { static auto* m = new std::unordered_map<std::string, V>(); return *m; }
static V handle_text(const V& f, bool dec, const std::string& enc, const V& obj, int64_t a, int64_t b, const std::string& why, int64_t n, int64_t& next) {
    V r = callv(f, mkexc(dec ? E_UnicodeDecodeError : E_UnicodeEncodeError, {str(enc), obj, V::Int(a), V::Int(b), str(why)}));
    if (!r.is(K_TUPLE) || T(r).size() != 2 || !is_int(T(r)[1]) || !(T(r)[0].is(K_STR) || (!dec && T(r)[0].is(K_BYTES)))) raise(E_TypeError, dec ? "decoding error handler must return (str, int) tuple" : "encoding error handler must return (str/bytes, int) tuple");
    next = index_of(T(r)[1]); if (next < 0) next += n; if (next < 0 || next > n) raise(E_IndexError, "position " + std::to_string(index_of(T(r)[1])) + " from error handler out of bounds"); return T(r)[0];
}
struct Resume { int64_t at; };                     // a handler that goes on from somewhere else
struct Dec {                                       // collects output and applies the error handler
    std::string name; V obj; const std::string& er; std::string out; int64_t at = 0;
    void fail(int64_t a, int64_t b, const char* why) {
        const std::string& s = obj.as<BytesObj>()->s;
        if (er == "ignore") return; if (er == "replace") { put_u8(out, 0xFFFD); return; }
        if (er == "backslashreplace") { char t[8]; for (int64_t i = a; i < b; ++i) { std::snprintf(t, 8, "\\x%02x", (unsigned char)s[i]); out += t; } return; }
        if (er == "surrogateescape") { bool ok = true; for (int64_t i = a; i < b; ++i) ok &= (s[i] & 0x80) != 0; if (ok) { for (int64_t i = a; i < b; ++i) put_u8(out, 0xDC00 + (unsigned char)s[i]); return; } }
        else if (auto h = err_handlers().find(er); h != err_handlers().end()) { V f = h->second; int64_t next; out += S(handle_text(f, true, name, obj, a, b, why, (int64_t)s.size(), next)); if (next != b) throw Resume{next}; return; }
        else if (er != "strict" && er != "surrogatepass") raise(E_LookupError, "unknown error handler name '" + er + "'");
        bad_text(E_UnicodeDecodeError, name, obj, a, b, why);
    }
};
static void dec_utf8(Dec& d, const std::string& s) {
    int64_t n = s.size();
    for (int64_t p = d.at; p < n;) {
        unsigned char c = s[p]; if (c < 0x80) { int64_t q = p; while (q < n && !(s[q] & 0x80)) ++q; d.out.append(s, p, q - p); p = q; continue; }
        int k = c >= 0xF0 && c < 0xF5 ? 3 : c >= 0xE0 && c < 0xF0 ? 2 : c >= 0xC2 && c < 0xE0 ? 1 : 0; if (!k) { d.fail(p, p + 1, "invalid start byte"); ++p; continue; }
        unsigned lo = c == 0xE0 ? 0xA0 : c == 0xF0 ? 0x90 : 0x80, hi = c == 0xED ? 0x9F : c == 0xF4 ? 0x8F : 0xBF; if (c == 0xED && d.er == "surrogatepass") hi = 0xBF;
        int i = 1; for (; i <= k && p + i < n; ++i) { unsigned char x = s[p + i]; if (x < lo || x > hi) break; lo = 0x80; hi = 0xBF; }
        if (i > k) { d.out.append(s, p, k + 1); p += k + 1; } else { d.fail(p, p + i, p + i >= n ? "unexpected end of data" : "invalid continuation byte"); p += i; }
    }
}
static void dec_wide(Dec& d, const std::string& s, int w, bool big, int64_t p) {
    int64_t n = s.size(); auto u = [&](int64_t q) { uint32_t r = 0; for (int i = 0; i < w; ++i) r |= (uint32_t)(unsigned char)s[q + i] << 8 * (big ? w - 1 - i : i); return r; };
    while (p < n) {
        if (p + w > n) { d.fail(p, n, "truncated data"); return; } uint32_t c = u(p);
        if (w == 4) { if (c > 0x10FFFF) d.fail(p, p + 4, "code point not in range(0x110000)"); else if (c >= 0xD800 && c < 0xE000 && d.er != "surrogatepass") d.fail(p, p + 4, "code point in surrogate code point range(0xd800, 0xe000)"); else put_u8(d.out, c); p += 4; continue; }
        if (c >= 0xD800 && c < 0xDC00) { if (p + 4 > n) { if (d.er == "surrogatepass") put_u8(d.out, c); else d.fail(p, n, "unexpected end of data"); return; } uint32_t e = u(p + 2); if (e >= 0xDC00 && e < 0xE000) { put_u8(d.out, 0x10000 + ((c - 0xD800) << 10) + (e - 0xDC00)); p += 4; continue; } }
        if (c >= 0xD800 && c < 0xE000 && d.er != "surrogatepass") d.fail(p, p + 2, c < 0xDC00 ? "illegal UTF-16 surrogate" : "illegal encoding"); else put_u8(d.out, c); p += 2;
    }
}
struct Hook { V enc, dec; std::string name; };
static std::unordered_map<std::string, Hook>& hooks() { static auto* m = new std::unordered_map<std::string, Hook>(); return *m; }
static std::string enc_key(const std::string& n) { std::string s; for (char c : n) if (c != '-' && c != '_' && c != ' ') s += c >= 'A' && c <= 'Z' ? (char)(c + 32) : c; return s; }
static const Charmap* charmap(const std::string& key) { auto lo = std::lower_bound(std::begin(CHARMAP_NAMES), std::end(CHARMAP_NAMES), key, [](const CharmapName& a, const std::string& k) { return k.compare(a.name) > 0; }); return lo != std::end(CHARMAP_NAMES) && key == lo->name ? &CHARMAPS[lo->index] : nullptr; }
// Canonical names of the native encodings; "" if `n` is not one of them.
static std::string enc_native(const std::string& k) {
    static const std::unordered_map<std::string, std::string> M = {{"", "utf-8"}, {"unicodeescape", "unicode-escape"}, {"rawunicodeescape", "raw-unicode-escape"}, {"utf8", "utf-8"}, {"u8", "utf-8"}, {"utf", "utf-8"}, {"cp65001", "utf-8"}, {"ascii", "ascii"}, {"usascii", "ascii"}, {"us", "ascii"}, {"646", "ascii"}, {"ansix3.41968", "ascii"}, {"iso646us", "ascii"}, {"latin1", "latin-1"}, {"latin", "latin-1"}, {"l1", "latin-1"}, {"iso88591", "latin-1"}, {"88591", "latin-1"}, {"8859", "latin-1"}, {"cp819", "latin-1"}, {"utf8sig", "utf-8-sig"},
        {"utf16", "utf-16"}, {"u16", "utf-16"}, {"utf16le", "utf-16-le"}, {"utf16be", "utf-16-be"}, {"unicodelittleunmarked", "utf-16-le"}, {"unicodebigunmarked", "utf-16-be"}, {"utf32", "utf-32"}, {"u32", "utf-32"}, {"utf32le", "utf-32-le"}, {"utf32be", "utf-32-be"}};
    auto i = M.find(k); return i == M.end() ? "" : i->second;
}
static const Hook* find_hook(const std::string& key) {
    auto i = hooks().find(key); if (i != hooks().end()) return &i->second;
    auto j = compiled().find("encodings." + key); if (j == compiled().end()) return nullptr;     // translated standard codec: idna, punycode
    V info = callm(j->second.get(), intern("getregentry")); return &(hooks()[key] = Hook{getattr(info, intern("encode")), getattr(info, intern("decode")), to_str(getattr(info, intern("name")))});
}
static void dec_escape(Dec& d, const std::string& s, bool raw) {      // unicode-escape and raw-unicode-escape
    int64_t n = s.size();
    for (int64_t p = d.at; p < n;) {
        unsigned char c = s[p]; if (c != '\\') { put_u8(d.out, c); ++p; continue; }
        char e = p + 1 < n ? s[p + 1] : 0; int64_t q = p + 2;
        if (raw && e != 'u' && e != 'U') { d.out += '\\'; ++p; if (e == '\\') { d.out += '\\'; ++p; } continue; }
        if (p + 1 >= n) { d.fail(p, n, "\\ at end of string"); return; }
        int w = e == 'x' ? 2 : e == 'u' ? 4 : e == 'U' ? 8 : 0;
        if (w) {
            uint64_t v = 0; int k = 0; for (; k < w && q < n && std::isxdigit((unsigned char)s[q]); ++k, ++q) v = v * 16 + (std::isdigit((unsigned char)s[q]) ? s[q] - '0' : (s[q] | 32) - 'a' + 10);
            if (k < w) d.fail(p, q, w == 2 ? "truncated \\xXX escape" : w == 4 ? "truncated \\uXXXX escape" : "truncated \\UXXXXXXXX escape"); else if (v > 0x10FFFF) d.fail(p, q, raw ? "\\Uxxxxxxxx out of range" : "illegal Unicode character"); else put_u8(d.out, (uint32_t)v);
        } else if (e >= '0' && e <= '7') { uint32_t v = e - '0'; for (int k = 0; k < 2 && q < n && s[q] >= '0' && s[q] <= '7'; ++k, ++q) v = v * 8 + (s[q] - '0'); put_u8(d.out, v); }
        else if (e == 'N') { size_t z = q < n && s[q] == '{' ? s.find('}', q) : std::string::npos; if (z == std::string::npos || (int64_t)z == q + 1) { d.fail(p, z == std::string::npos ? (q < n && s[q] == '{' ? n : q) : z + 1, "malformed \\N character escape"); q = z == std::string::npos ? (q < n && s[q] == '{' ? n : q) : z + 1; } else raise(E_NotImplementedError, "decoding \\N{...} escapes is not supported by Viper"); }
        else { static const char *from = "\n\\'\"bftnrva", *to = "\0\\'\"\b\f\t\n\r\v\a"; const char* at = std::strchr(from, e); if (!e || !at) { d.out += '\\'; put_u8(d.out, (unsigned char)e); } else if (e != '\n') d.out += to[at - from]; }
        p = q;
    }
}
static std::string enc_escape(const std::string& s, bool raw) {
    std::string out; char t[16]; auto u = cps(s);
    for (uint32_t c : u) {
        if (raw ? c < 256 : c >= 32 && c < 127 && c != '\\') { out += (char)c; continue; }
        if (!raw && (c == '\\' || c == '\n' || c == '\r' || c == '\t')) { out += c == '\\' ? "\\\\" : c == '\n' ? "\\n" : c == '\r' ? "\\r" : "\\t"; continue; }
        std::snprintf(t, 16, c < 0x100 ? "\\x%02x" : c < 0x10000 ? "\\u%04x" : "\\U%08x", c); out += t;
    }
    return out;
}
// The usual spellings of the encodings where ASCII text stays as it is.
static bool ascii_based(const std::string& e) { for (auto x : {"utf-8", "latin1", "ascii", "utf8", "latin-1", "UTF-8", "iso-8859-1"}) if (e == x) return true; return false; }
static bool all_ascii(const std::string& s) { const char* p = s.data(); size_t n = s.size(), i = 0; uint64_t w; for (; i + 8 <= n; i += 8) { std::memcpy(&w, p + i, 8); if (w & 0x8080808080808080ull) return false; } for (; i < n; ++i) if (p[i] & 0x80) return false; return true; }
static V codec_decode(const V& b, const std::string& enc, const std::string& er) {
    if (const auto& t = b.as<BytesObj>()->s; ascii_based(enc) && all_ascii(t)) return str(t);
    std::string k = enc_key(enc), n = enc_native(k); const std::string s = b.as<BytesObj>()->s; Dec d{n, b, er, {}};
    for (;;) try {
    if (n == "utf-8") { bool ok = true; for (char c : s) if (c & 0x80) { ok = false; break; } if (ok) return str(s); dec_utf8(d, s); }
    else if (n == "utf-8-sig") { bool bom = !s.compare(0, 3, "\xef\xbb\xbf"); d.name = "utf-8"; V rest = bom ? bytes(s.substr(3)) : b; d.obj = rest; dec_utf8(d, rest.as<BytesObj>()->s); }
    else if (n == "ascii") { for (size_t i = d.at; i < s.size(); ++i) if (s[i] & 0x80) d.fail(i, i + 1, "ordinal not in range(128)"); else d.out += s[i]; }
    else if (n == "latin-1") for (unsigned char c : s) put_u8(d.out, c);
    else if (n == "unicode-escape" || n == "raw-unicode-escape") { d.name = n[0] == 'r' ? "rawunicodeescape" : "unicodeescape"; dec_escape(d, s, n[0] == 'r'); }
    else if (!n.empty()) {
        int w = n[4] == '1' ? 2 : 4; bool big = n.find("-be") != std::string::npos; int64_t p = 0;
        if (n.size() == 6) { static const std::string L2("\xff\xfe"), B2("\xfe\xff"), L4("\xff\xfe\0\0", 4), B4("\0\0\xfe\xff", 4); if (!s.compare(0, w, w == 2 ? L2 : L4)) p = w; else if (!s.compare(0, w, w == 2 ? B2 : B4)) { p = w; big = true; } if (!p) d.name = n + "-le"; else d.name = n + (big ? "-be" : "-le"); if (s.size() < (size_t)w && s.size()) d.name = n + "-le"; }
        dec_wide(d, s, w, big, std::max(p, d.at));
    }
    else if (auto m = charmap(k)) { d.name = "charmap"; for (size_t i = d.at; i < s.size(); ++i) { uint16_t c = m->to[(unsigned char)s[i]]; if (c == 0xFFFE) d.fail(i, i + 1, "character maps to <undefined>"); else put_u8(d.out, c); } }
    else if (auto h = find_hook(k)) { V dec = h->dec; return getitem(callv(dec, b, str(er)), V::Int(0)); }
    else raise(E_LookupError, "unknown encoding: " + enc);
    return str(d.out);
    } catch (Resume& r) { d.at = r.at; }
}
static V codec_encode(const V& v, const std::string& enc, const std::string& er) {
    if (v.is(K_STR) && v.as<StrObj>()->ascii() && ascii_based(enc)) return bytes(v.as<StrObj>()->s);
    std::string k = enc_key(enc), n = enc_native(k); const std::string& s = S(v); std::string out, name = n; const char* why = "";
    if (n == "utf-8" || n == "utf-8-sig") { std::string pre = n == "utf-8" ? "" : "\xef\xbb\xbf"; bool bad = false; for (size_t p = s.find('\xed'); p != std::string::npos && !bad; p = s.find('\xed', p + 1)) bad = p + 1 < s.size() && (unsigned char)s[p + 1] >= 0xA0; if (!bad || er == "surrogatepass") return bytes(pre + s); out = pre; name = "utf-8"; }
    if (n == "unicode-escape" || n == "raw-unicode-escape") return bytes(enc_escape(s, n[0] == 'r'));
    std::function<bool(uint32_t)> put; auto wide = [&](int w, bool big, uint32_t c) { for (int i = 0; i < w; ++i) out += (char)(c >> 8 * (big ? w - 1 - i : i)); };
    if (name == "utf-8") { why = "surrogates not allowed"; put = [&](uint32_t c) { if (c >= 0xD800 && c < 0xE000) return false; put_u8(out, c); return true; }; }
    else if (n == "ascii" || n == "latin-1") { uint32_t lim = n == "ascii" ? 128 : 256; why = lim == 128 ? "ordinal not in range(128)" : "ordinal not in range(256)"; put = [&, lim](uint32_t c) { if (c >= lim) return false; out += (char)c; return true; }; }
    else if (!n.empty()) { int w = n[4] == '1' ? 2 : 4; bool big = n.find("-be") != std::string::npos; why = "surrogates not allowed"; if (n.size() == 6) wide(w, false, 0xFEFF); put = [&, w, big](uint32_t c) { if (c >= 0xD800 && c < 0xE000 && er != "surrogatepass") return false; if (w == 2 && c > 0xFFFF) { c -= 0x10000; wide(2, big, 0xD800 + (c >> 10)); wide(2, big, 0xDC00 + (c & 1023)); } else wide(w, big, c); return true; }; }
    else if (auto m = charmap(k)) {
        static std::unordered_map<const Charmap*, std::unordered_map<uint32_t, char>> back; auto& t = back[m]; if (t.empty()) for (int i = 0; i < 256; ++i) if (m->to[i] != 0xFFFE) t[m->to[i]] = (char)i;
        name = "charmap"; why = "character maps to <undefined>"; put = [&](uint32_t c) { auto i = t.find(c); if (i == t.end()) return false; out += i->second; return true; };
    }
    else if (auto h = find_hook(k)) { V e = h->enc; return getitem(callv(e, v, str(er)), V::Int(0)); }
    else raise(E_LookupError, "unknown encoding: " + enc);
    auto u = cps(s); int64_t z = u.size();
    for (int64_t i = 0; i < z; ++i) {
        if (put(u[i])) continue; if (er == "ignore") continue;
        if (er == "replace") { put('?'); continue; }
        if (er == "surrogateescape" && u[i] >= 0xDC80 && u[i] < 0xDD00) { out += (char)(u[i] - 0xDC00); continue; }
        if (er == "xmlcharrefreplace" || er == "backslashreplace") { char t[16]; uint32_t c = u[i]; if (er[0] == 'x') std::snprintf(t, 16, "&#%u;", c); else std::snprintf(t, 16, c < 0x100 ? "\\x%02x" : c < 0x10000 ? "\\u%04x" : "\\U%08x", c); for (char* p = t; *p; ++p) put((unsigned char)*p); continue; }
        auto h = err_handlers().find(er); if (h == err_handlers().end() && er != "strict" && er != "surrogateescape" && er != "surrogatepass") raise(E_LookupError, "unknown error handler name '" + er + "'");
        int64_t e = i + 1; while (e < z) { size_t keep = out.size(); if (put(u[e])) { out.resize(keep); break; } ++e; }
        if (h != err_handlers().end()) {
            V f = h->second; int64_t next; V r = handle_text(f, false, name, v, i, e, why, z, next);
            if (r.is(K_BYTES)) out += r.as<BytesObj>()->s; else for (uint32_t c : cps(S(r))) if (!put(c)) bad_text(E_UnicodeEncodeError, name, v, i, e, why);
            i = next - 1; continue;
        }
        bad_text(E_UnicodeEncodeError, name, v, i, e, why);
    }
    return bytes(out);
}
static std::string enc_arg(const Args& a, int i) { V e = a.opt(i, "encoding"); return !e.set() || e.none() ? "utf-8" : S(e); }
static std::string err_arg(const Args& a, int i) { V e = a.opt(i, "errors"); return !e.set() || e.none() ? "strict" : S(e); }
static std::string enc_canon(const std::string& e) {                   // as codecs.lookup(e).name; "" if unknown
    std::string k = enc_key(e), n = enc_native(k); if (n == "latin-1") return "iso8859-1"; if (!n.empty()) return n; if (auto m = charmap(k)) return m->name; auto h = find_hook(k); return h ? h->name : "";
}

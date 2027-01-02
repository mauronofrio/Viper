// Interning, big integers, numbers, text conversion, hashing, containers.
int intern(const std::string& s) {
    static std::unordered_map<std::string, int>* m = new std::unordered_map<std::string, int>();
    auto it = m->find(s);
    if (it != m->end()) return it->second;
    int id = (int)names().size();
    names().push_back(s); (*m)[s] = id;
    return id;
}
const std::string& name_str(int id) { return names()[id]; }
static std::vector<V*> name_vals;                  // in blocks of 256, which never move
__attribute__((noinline)) static const V& name_made(int id) {
    size_t b = (size_t)id >> 8; while (name_vals.size() <= b) name_vals.push_back(nullptr);
    if (!name_vals[b]) name_vals[b] = new V[256]; V& x = name_vals[b][id & 255]; if (!x.set()) { V s = str(names()[id]); s.as<StrObj>()->know_id(id); x = s; } return x;
}
const V& name_val(int id) { size_t b = (size_t)id >> 8; if (b < name_vals.size() && name_vals[b]) { const V& x = name_vals[b][id & 255]; if (x.set()) return x; } return name_made(id); }
// std::string_view::find(), which compares again and again what it has seen already; when that costs too much, Knuth-Morris-Pratt goes on from there.
static size_t find_in(std::string_view s, std::string_view d, size_t p = 0) {
    const size_t N = s.size(), M = d.size(), none = std::string_view::npos; if (M < 32) return s.find(d, p); if (p > N || M > N - p) return none;
    for (size_t work = 0, from = p;; ++p) {
        if (M > N - p) return none; const void* c = std::memchr(s.data() + p, d[0], N - p - M + 1); if (!c) return none; p = (size_t)((const char*)c - s.data());
        size_t k = 1; while (k < M && s[p + k] == d[k]) ++k; if (k == M) return p; work += k; if (work > 4 * (p - from) + 4096 + M) { ++p; break; }
    }
    std::vector<size_t> back(M + 1, 0); for (size_t i = 1, k = 0; i < M; ++i) { while (k && d[i] != d[k]) k = back[k]; if (d[i] == d[k]) ++k; back[i + 1] = k; }
    for (size_t k = 0; p < N; ++p) { while (k && s[p] != d[k]) k = back[k]; if (s[p] == d[k]) ++k; if (k == M) return p + 1 - M; }
    return none;
}
static V bind_attr(const V& f, const V& self);
static int id_of(const V& v) {
    const V& s = v.is(K_INST) ? uw(v) : v;
    if (!s.is(K_STR)) raise(E_TypeError, "attribute name must be string, not '" + tname(v) + "'");
    return s.as<StrObj>()->id();
}
int name_id(const V& s) { return id_of(s); }

static int64_t u8len(const std::string& s) {
    const char* p = s.data(); size_t n = s.size(), i = 0; uint64_t w;
    for (; i + 8 <= n; i += 8) { std::memcpy(&w, p + i, 8); if (w & 0x8080808080808080ull) break; }
    if (i + 8 > n && n - i >= 4) { uint32_t x, y; std::memcpy(&x, p + i, 4); std::memcpy(&y, p + n - 4, 4); if (!((x | y) & 0x80808080u)) return (int64_t)n; }
    int64_t r = (int64_t)n; const uint64_t one = 0x0101010101010101ull; while (i + 8 <= n) { uint64_t sum = 0; for (int k = 0; k < 255 && i + 8 <= n; ++k, i += 8) { std::memcpy(&w, p + i, 8); sum += (w >> 7) & ~(w >> 6) & one; } for (; sum; sum >>= 8) r -= sum & 255; }      // without the bytes that go on with a character
    for (; i < n; ++i) r -= (p[i] & 0xC0) == 0x80;
    return r;
}
StrObj::StrObj(std::string x) : Obj(K_STR), s(std::move(x)), len(u8len(s)) {}
int StrObj::id() const { if (!ascii()) return intern(s); if (!known) known = intern(s) + 1; return (int)known - 1; }
void StrObj::append(const StrObj& o) { int64_t n = o.len; if (!ascii()) delete marks; known = 0; s += o.s; len += n; hashed = false; }
V str(std::string s) { return V(new StrObj(std::move(s))); }
V bytes(std::string s) { return V(new BytesObj(std::move(s))); }
static V bytes_like(const V& v, std::string s) { return V(new BytesObj(std::move(s), v.as<BytesObj>()->mut)); }   // bytearray in, bytearray out
V list(std::vector<V> v) { auto l = new ListObj; l->v = std::move(v); return V(l); }
static const V& no_items() { static const V e(TupleObj::make(0)); return e; }      // (), which is always the same object
V tuple(std::vector<V> v) { if (v.empty()) return no_items(); auto t = TupleObj::make(v.size()); std::swap_ranges(v.begin(), v.end(), t->v.begin()); return V(t); }
V tuple(std::initializer_list<V> v) { if (!v.size()) return no_items(); auto t = TupleObj::make(v.size()); V* q = t->v.begin(); for (auto& x : v) *q++ = std::move(const_cast<V&>(x)); return V(t); }      // the list is always one made for this call
V tuple_from(V* v, size_t n) { if (!n) return no_items(); auto t = TupleObj::make(n); for (size_t i = 0; i < n; ++i) { V& x = t->v[i]; x.t = v[i].t; x.i = v[i].i; v[i].t = UNDEF; } return V(t); }
V list_from(V* v, size_t n) { auto l = new ListObj; V r(l); l->v.reserve(n); for (size_t i = 0; i < n; ++i) l->v.push_back(std::move(v[i])); return r; }
V dict_from(V* v, size_t n) { V r = dict(); auto d = r.as<DictObj>(); d->es.reserve(n / 2); for (size_t i = 0; i < n; i += 2) d->put(v[i], v[i + 1]); return r; }
V dict() { return V(new DictObj); }
V set_(bool frozen) { auto s = new SetObj; s->frozen = frozen; return V(s); }
V set_const(std::vector<V> v) {
    V a = set_(); for (auto& x : v) a.as<SetObj>()->add(x);
    if (v.size() < 3) return a;
    V b = set_(); b.as<SetObj>()->merge(*a.as<SetObj>()); return b;
}
V slice(const V& a, const V& b, const V& s) { auto o = new SliceObj; o->a = a; o->b = b; o->s = s; if (a.t == OBJ || b.t == OBJ || s.t == OBJ) gc_track(o); return V(o); }
int64_t range_len(int64_t x, int64_t y, int64_t z) {
    int64_t n; if (z == 1 && !__builtin_sub_overflow(y, x, &n)) return n < 0 ? 0 : n;
    __int128 d = z > 0 ? (__int128)y - x : (__int128)x - y; uint64_t st = z > 0 ? (uint64_t)z : 0 - (uint64_t)z;
    if (d <= 0) return 0; d = (d - 1) / st + 1; return d > INT64_MAX ? -1 : (int64_t)d;
}
RangeObj::RangeObj(int64_t x, int64_t y, int64_t z) : Obj(K_RANGE), a(x), b(y), s(z), n(range_len(x, y, z)) {}
RangeObj::RangeObj(const V& x, const V& y, const V& z) : Obj(K_RANGE), A(x), B(y), C(z) {
    bool up = gt(z, V::Int(0)); V lo = up ? x : y, hi = up ? y : x, st = up ? z : neg(z);
    N = lt(lo, hi) ? add(fdiv(sub(sub(hi, lo), V::Int(1)), st), V::Int(1)) : V::Int(0); n = N.t == INT ? N.i : -1;
}
static V range_v(const V& a, const V& b, const V& s) {
    if (a.t == INT && b.t == INT && s.t == INT && range_len(a.i, b.i, s.i) >= 0) return V(new RangeObj(a.i, b.i, s.i)); return V(new RangeObj(a, b, s));
}
static V r_start(const RangeObj* r) { return r->big() ? r->A : V::Int(r->a); } static V r_stop(const RangeObj* r) { return r->big() ? r->B : V::Int(r->b); }
static V r_step(const RangeObj* r) { return r->big() ? r->C : V::Int(r->s); } static V r_len(const RangeObj* r) { return r->big() ? r->N : V::Int(r->n); }
static V r_at(const RangeObj* r, const V& i) { return add(r_start(r), mul(i, r_step(r))); }
// Checked accessors: accept subclasses of the builtin, raise TypeError for anything else.
[[noreturn]] void bad_kind(const V& v, const char* want);
static const V& unwrap(const V& v, Kind k, const char* want) { if (v.is(K_INST) && v.as<InstObj>()->payload.is(k)) return v.as<InstObj>()->payload; bad_kind(v, want); }
#define SMALL __attribute__((always_inline)) static inline       // a few instructions, everywhere: a call would cost more
SMALL const std::string& S(const V& v) { return (__builtin_expect(v.is(K_STR), 1) ? v : unwrap(v, K_STR, "str")).as<StrObj>()->s; }
SMALL std::vector<V>& L(const V& v) { return (__builtin_expect(v.is(K_LIST), 1) ? v : unwrap(v, K_LIST, "list")).as<ListObj>()->v; }
SMALL Items& T(const V& v) { return (__builtin_expect(v.is(K_TUPLE), 1) ? v : unwrap(v, K_TUPLE, "tuple")).as<TupleObj>()->v; }

static void put_u8(std::string& o, uint32_t c) {
    if (c < 0x80) o += (char)c;
    else if (c < 0x800) { char b[2] = {(char)(0xC0 | c >> 6), (char)(0x80 | (c & 63))}; o.append(b, 2); }
    else if (c < 0x10000) { char b[3] = {(char)(0xE0 | c >> 12), (char)(0x80 | ((c >> 6) & 63)), (char)(0x80 | (c & 63))}; o.append(b, 3); }
    else { o += (char)(0xF0 | c >> 18); o += (char)(0x80 | ((c >> 12) & 63)); o += (char)(0x80 | ((c >> 6) & 63)); o += (char)(0x80 | (c & 63)); }
}
static uint32_t get_u8(const std::string& s, size_t& p) {
    unsigned char c = s[p++];
    if (c < 0x80) return c;
    int n = c >= 0xF0 ? 3 : c >= 0xE0 ? 2 : 1; uint32_t r = c & (0x3F >> n);
    while (n-- && p < s.size()) r = r << 6 | (s[p++] & 0x3F);
    return r;
}
static std::vector<uint32_t> cps(const std::string& s) { std::vector<uint32_t> r; r.reserve(s.size()); for (size_t p = 0; p < s.size();) r.push_back(get_u8(s, p)); return r; }
static size_t u8off(const std::string& s, int64_t i) { size_t p = 0; while (i > 0 && p < s.size()) { ++p; while (p < s.size() && (s[p] & 0xC0) == 0x80) ++p; --i; } return p; }
const std::vector<size_t>& StrObj::index() const {
    if (!marks) { marks = new std::vector<size_t>; marks->reserve((size_t)len / 64 + 1); int64_t n = 0; for (size_t p = 0; p < s.size(); ++p) if ((s[p] & 0xC0) != 0x80 && (n++ & 63) == 0) marks->push_back(p); }
    return *marks;
}
size_t StrObj::off(int64_t i) const {
    if (ascii()) return (size_t)std::min(i, len);
    if (i >= len) return s.size();
    if (i < 64) return u8off(s, i);
    size_t p = index()[(size_t)i / 64]; for (i &= 63; i > 0; --i) { ++p; while (p < s.size() && (s[p] & 0xC0) == 0x80) ++p; }
    return p;
}
int64_t StrObj::chr_at(size_t p) const {
    if (ascii()) return (int64_t)p;
    size_t b = 0; int64_t n = 0;
    if (p >= 64) { auto& m = index(); size_t k = std::upper_bound(m.begin(), m.end(), p) - m.begin() - 1; b = m[k]; n = (int64_t)k * 64; }
    for (; b < p; ++b) n += (s[b] & 0xC0) != 0x80;
    return n;
}
#include "gen_print.inc"
static bool printable(uint32_t c) {
    if (c < 128) return c >= 32 && c != 127;
    auto e = std::end(UNPRINTABLE), r = std::lower_bound(std::begin(UNPRINTABLE), e, c, [](const uint32_t (&x)[2], uint32_t v) { return x[1] < v; });
    return r == e || c < (*r)[0];
}
static V chr_v(uint32_t c) {
    static V cache[128];
    if (c < 128) { if (!cache[c].set()) cache[c] = str(std::string(1, (char)c)); return cache[c]; }
    std::string o; put_u8(o, c); return str(o);
}
static std::string substr_u(const StrObj* s, int64_t a, int64_t b) {
    if (a >= b) return "";
    if (s->ascii()) return s->s.substr(a, b - a);
    size_t p = s->off(a); return s->s.substr(p, s->off(b) - p);
}

// ---------- big integers ----------
struct Big { bool neg = false; std::vector<uint32_t> d; };
static void trim(Big& a) { while (!a.d.empty() && !a.d.back()) a.d.pop_back(); if (a.d.empty()) a.neg = false; }
static Big big_i(int64_t v) { Big r; r.neg = v < 0; uint64_t u = v < 0 ? 0 - (uint64_t)v : (uint64_t)v; while (u) { r.d.push_back((uint32_t)u); u >>= 32; } return r; }
static bool is_int(const V& v) { return v.t == INT || v.t == BOOL || v.is(K_BIG); }
static bool is_num(const V& v) { return v.t == FLOAT || is_int(v); }
static int64_t small(const V& v) { return v.t == BOOL ? (int64_t)v.b : v.i; }
static Big to_big(const V& v) { if (v.is(K_BIG)) { auto b = v.as<BigObj>(); return Big{b->neg, b->d}; } return big_i(small(v)); }
static V from_big(Big a) {
    trim(a);
    if (a.d.size() <= 2) {
        uint64_t u = 0; for (size_t i = a.d.size(); i--;) u = u << 32 | a.d[i];
        if (!a.neg && u <= (uint64_t)INT64_MAX) return V::Int((int64_t)u);
        if (a.neg && u <= (uint64_t)INT64_MAX + 1) return V::Int((int64_t)(0 - u));
    }
    auto o = new BigObj; o->neg = a.neg; o->d = std::move(a.d); return V(o);
}
static int mcmp(const std::vector<uint32_t>& a, const std::vector<uint32_t>& b) {
    if (a.size() != b.size()) return a.size() < b.size() ? -1 : 1;
    for (size_t i = a.size(); i--;) if (a[i] != b[i]) return a[i] < b[i] ? -1 : 1;
    return 0;
}
static std::vector<uint32_t> madd(const std::vector<uint32_t>& a, const std::vector<uint32_t>& b) {
    std::vector<uint32_t> r; uint64_t c = 0;
    for (size_t i = 0; i < std::max(a.size(), b.size()) || c; ++i) { c += (i < a.size() ? a[i] : 0ull) + (i < b.size() ? b[i] : 0ull); r.push_back((uint32_t)c); c >>= 32; }
    return r;
}
static std::vector<uint32_t> msub(const std::vector<uint32_t>& a, const std::vector<uint32_t>& b) {
    std::vector<uint32_t> r(a.size()); int64_t c = 0;
    for (size_t i = 0; i < a.size(); ++i) { c += (int64_t)a[i] - (i < b.size() ? b[i] : 0); r[i] = (uint32_t)c; c >>= 32; }
    return r;
}
static Big badd(const Big& a, const Big& b) {
    Big r;
    if (a.neg == b.neg) { r.d = madd(a.d, b.d); r.neg = a.neg; }
    else { int c = mcmp(a.d, b.d); if (c >= 0) { r.d = msub(a.d, b.d); r.neg = a.neg; } else { r.d = msub(b.d, a.d); r.neg = b.neg; } }
    trim(r); return r;
}
static Big bneg(Big a) { if (!a.d.empty()) a.neg = !a.neg; return a; }
typedef std::vector<uint64_t> U64s;
static void mul_raw(uint64_t* r, const uint64_t* a, size_t n, const uint64_t* b, size_t m) {       // r[n + m] = a * b
    std::fill(r, r + n + m, 0);
    for (size_t i = 0; i < n; ++i) { unsigned __int128 c = 0; for (size_t j = 0; j < m; ++j) { c += (unsigned __int128)a[i] * b[j] + r[i + j]; r[i + j] = (uint64_t)c; c >>= 64; } r[i + m] = (uint64_t)c; }
}
static uint64_t add_raw(uint64_t* r, size_t n, const uint64_t* a, size_t m) { unsigned char c = 0; size_t i = 0; for (; i < m; ++i) { unsigned __int128 t = (unsigned __int128)r[i] + a[i] + c; r[i] = (uint64_t)t; c = (unsigned char)(t >> 64); } for (; c && i < n; ++i) { c = ++r[i] == 0; } return c; }
static void sub_raw(uint64_t* r, size_t n, const uint64_t* a, size_t m) { unsigned char c = 0; size_t i = 0; for (; i < m; ++i) { unsigned __int128 t = (unsigned __int128)r[i] - a[i] - c; r[i] = (uint64_t)t; c = (unsigned char)(t >> 64) & 1; } for (; c && i < n; ++i) { c = r[i]-- == 0; } }
static void kmul(uint64_t* r, const uint64_t* a, const uint64_t* b, size_t n, uint64_t* t) {       // Karatsuba, equal sizes; t: 4 * n + 128 of room
    if (n < 40) { mul_raw(r, a, n, b, n); return; }
    size_t h = (n + 1) / 2, l = n - h; kmul(r, a, b, h, t); kmul(r + 2 * h, a + h, b + h, l, t);
    uint64_t *x = t, *y = t + h + 1, *z = t + 2 * h + 2, *u = t + 4 * h + 4;
    std::copy(a, a + h, x); x[h] = 0; add_raw(x, h + 1, a + h, l); std::copy(b, b + h, y); y[h] = 0; add_raw(y, h + 1, b + h, l);
    kmul(z, x, y, h + 1, u); sub_raw(z, 2 * h + 2, r, 2 * h); sub_raw(z, 2 * h + 2, r + 2 * h, 2 * l); size_t zn = 2 * h + 2; while (zn && !z[zn - 1]) --zn; add_raw(r + h, 2 * n - h, z, zn);
}
static Big bmul(const Big& a, const Big& b) {
    Big r; r.neg = a.neg != b.neg; size_t n = a.d.size(), m = b.d.size(); if (n < m) return bmul(b, a);
    if (m < 8) {
        r.d.assign(n + m, 0);
        for (size_t i = 0; i < m; ++i) { uint64_t c = 0; for (size_t j = 0; j < n; ++j) { c += (uint64_t)b.d[i] * a.d[j] + r.d[i + j]; r.d[i + j] = (uint32_t)c; c >>= 32; } r.d[i + n] = (uint32_t)c; }
        trim(r); return r;
    }
    auto wide = [](const std::vector<uint32_t>& d, size_t k) { U64s o(k); std::memcpy(o.data(), d.data(), d.size() * 4); return o; };
    size_t k = (m + 1) / 2, w = (n + 1) / 2; U64s y = wide(b.d, k), x = wide(a.d, w), o(w + k);
    if (k < 40) mul_raw(o.data(), x.data(), w, y.data(), k);
    else {
        U64s t(6 * k + 512), p(2 * k), pad(k); o.assign(w + 2 * k, 0);
        for (size_t i = 0; i < w; i += k) { size_t c = std::min(k, w - i); const uint64_t* q = &x[i]; if (c < k) { std::fill(pad.begin(), pad.end(), 0); std::copy(q, q + c, pad.begin()); q = pad.data(); } kmul(p.data(), q, y.data(), k, t.data()); add_raw(&o[i], o.size() - i, p.data(), 2 * k); }
    }
    r.d.resize(o.size() * 2); std::memcpy(r.d.data(), o.data(), o.size() * 8); trim(r); return r;
}
static uint32_t mdivs(std::vector<uint32_t>& a, uint32_t m) {
    uint64_t r = 0; for (size_t i = a.size(); i--;) { r = r << 32 | a[i]; a[i] = (uint32_t)(r / m); r %= m; }
    while (!a.empty() && !a.back()) a.pop_back();
    return (uint32_t)r;
}
static void mdivmod(const std::vector<uint32_t>& a, const std::vector<uint32_t>& b, std::vector<uint32_t>& q, std::vector<uint32_t>& r) {
    if (mcmp(a, b) < 0) { q.clear(); r = a; return; }
    if (b.size() == 1) { q = a; uint32_t x = mdivs(q, b[0]); r.clear(); if (x) r.push_back(x); return; }
    int s = __builtin_clz(b.back()); size_t n = b.size(), m = a.size() - n;     // Knuth algorithm D
    std::vector<uint32_t> u(a.size() + 1), v(n);
    for (size_t i = n; i--;) v[i] = b[i] << s | (s && i ? b[i - 1] >> (32 - s) : 0);
    u[a.size()] = s ? a.back() >> (32 - s) : 0;
    for (size_t i = a.size(); i--;) u[i] = a[i] << s | (s && i ? a[i - 1] >> (32 - s) : 0);
    q.assign(m + 1, 0);
    for (size_t j = m + 1; j--;) {
        uint64_t num = (uint64_t)u[j + n] << 32 | u[j + n - 1], qh = num / v[n - 1], rh = num % v[n - 1];
        while (qh >> 32 || qh * v[n - 2] > (rh << 32 | u[j + n - 2])) { --qh; rh += v[n - 1]; if (rh >> 32) break; }
        int64_t bor = 0; uint64_t car = 0;
        for (size_t i = 0; i < n; ++i) { uint64_t p = qh * v[i] + car; car = p >> 32; int64_t t = (int64_t)u[i + j] - (int64_t)(uint32_t)p + bor; u[i + j] = (uint32_t)t; bor = t >> 32; }
        int64_t t = (int64_t)u[j + n] - (int64_t)car + bor; u[j + n] = (uint32_t)t;
        if (t < 0) { --qh; uint64_t c = 0; for (size_t i = 0; i < n; ++i) { c += (uint64_t)u[i + j] + v[i]; u[i + j] = (uint32_t)c; c >>= 32; } u[j + n] += (uint32_t)c; }
        q[j] = (uint32_t)qh;
    }
    r.assign(n, 0); for (size_t i = 0; i < n; ++i) r[i] = u[i] >> s | (s ? (uint32_t)((uint64_t)u[i + 1] << (32 - s)) : 0);
}
static void bdivmod(const Big& a, const Big& b, Big& q, Big& r) {      // floor semantics
    mdivmod(a.d, b.d, q.d, r.d); q.neg = a.neg != b.neg; r.neg = a.neg; trim(q); trim(r);
    if (!r.d.empty() && a.neg != b.neg) { q = badd(q, big_i(-1)); r = badd(r, b); }
}
static std::string bstr(Big a, unsigned base = 10) {
    if (a.d.empty()) return "0";
    if (!(base & (base - 1))) {                   // 2, 4, 8, 16, 32: bits as they are
        int k = __builtin_ctz(base); size_t n = a.d.size() * 32 - __builtin_clz(a.d.back()); std::string s((n + k - 1) / k, '0'); size_t e = s.size();
        for (size_t p = 0; p < n; p += k) { uint64_t w = a.d[p / 32] | (p / 32 + 1 < a.d.size() ? (uint64_t)a.d[p / 32 + 1] << 32 : 0); s[--e] = "0123456789abcdefghijklmnopqrstuvwxyz"[w >> (p % 32) & (base - 1)]; }
        return a.neg ? "-" + s : s;
    }
    if (base == 10) {                             // digits in base 10**9, as CPython does
        std::vector<uint32_t> o; o.reserve(a.d.size() * 32 / 29 + 2);
        for (size_t i = a.d.size(); i--;) { uint64_t hi = a.d[i]; for (auto& x : o) { uint64_t z = (uint64_t)x << 32 | hi; hi = z / 1000000000u; x = (uint32_t)(z - hi * 1000000000u); } while (hi) { o.push_back((uint32_t)(hi % 1000000000u)); hi /= 1000000000u; } }
        std::string s = (a.neg ? "-" : "") + std::to_string(o.back()); for (size_t i = o.size() - 1; i--;) { char t[10]; uint32_t x = o[i]; for (int j = 9; j--;) { t[j] = (char)('0' + x % 10); x /= 10; } s.append(t, 9); } return s;
    }
    uint32_t chunk = base; int nd = 1; while ((uint64_t)chunk * base < (1ull << 32)) { chunk *= base; ++nd; }
    std::string s;
    while (!a.d.empty()) { uint32_t r = mdivs(a.d, chunk); for (int i = 0; i < nd && (r || !a.d.empty()); ++i) { s += "0123456789abcdefghijklmnopqrstuvwxyz"[r % base]; r /= base; } }
    if (a.neg) s += '-';
    std::reverse(s.begin(), s.end()); return s;
}
static size_t bbits(const Big& a) { return a.d.empty() ? 0 : a.d.size() * 32 - __builtin_clz(a.d.back()); }
static double bdbl(const Big& a) {
    size_t n = bbits(a); if (!n) return 0;
    if (n > 1024) raise(E_OverflowError, "int too large to convert to float");
    uint64_t m = 0; int64_t sh = n > 64 ? (int64_t)n - 64 : 0; bool sticky = false;
    for (size_t i = 0; i < a.d.size(); ++i) { int64_t at = (int64_t)i * 32 - sh; if (at <= -32) sticky |= a.d[i] != 0; else if (at < 0) { m |= a.d[i] >> -at; sticky |= (uint32_t)(a.d[i] << (32 + at)) != 0; } else m |= (uint64_t)a.d[i] << at; }
    if (sticky) m |= 1;
    double r = std::ldexp((double)m, (int)sh);
    if (std::isinf(r)) raise(E_OverflowError, "int too large to convert to float");
    return a.neg ? -r : r;
}
static V int_from_double(double d) {
    if (std::isnan(d)) raise(E_ValueError, "cannot convert float NaN to integer");
    if (std::isinf(d)) raise(E_OverflowError, "cannot convert float infinity to integer");
    d = std::trunc(d); if (std::fabs(d) < 9e18) return V::Int((int64_t)d);
    int e; double m = std::frexp(std::fabs(d), &e); uint64_t u = (uint64_t)std::ldexp(m, 64); e -= 64;
    Big r; r.d.assign(e / 32, 0); __uint128_t w = (__uint128_t)u << (e % 32);
    while (w) { r.d.push_back((uint32_t)w); w >>= 32; }
    r.neg = d < 0; return from_big(r);
}
static bool warn_(const char* cat, const std::string& text);
// How far two names are, as suggestions.c of CPython counts it: 2 for a letter, 1 for its case.
static size_t name_distance(std::string a, std::string b, size_t most) {
    auto cost = [](char x, char y) -> size_t { return x == y ? 0 : std::tolower((unsigned char)x) == std::tolower((unsigned char)y) ? 1 : 2; };
    while (!a.empty() && !b.empty() && a[0] == b[0]) { a.erase(0, 1); b.erase(0, 1); } while (!a.empty() && !b.empty() && a.back() == b.back()) { a.pop_back(); b.pop_back(); }
    if (a.empty() || b.empty()) return (a.size() + b.size()) * 2; if (a.size() > 40 || b.size() > 40) return most + 1; if (b.size() < a.size()) std::swap(a, b); if ((b.size() - a.size()) * 2 > most) return most + 1;
    std::vector<size_t> row; for (size_t i = 0; i < a.size(); ++i) row.push_back((i + 1) * 2); size_t r = 0;
    for (size_t j = 0; j < b.size(); ++j) { size_t dist = r = j * 2, low = SIZE_MAX; for (size_t i = 0; i < a.size(); ++i) { size_t sub = dist + cost(b[j], a[i]); dist = row[i]; r = std::min(sub, std::min(r, dist) + 2); row[i] = r; low = std::min(low, r); } if (low > most) return most + 1; }
    return r;
}
template <class C> static std::string did_you_mean(const std::string& name, const C& names) {
    std::string best; size_t least = SIZE_MAX; if (name.size() > 40) return "";
    for (const std::string& x : names) if (x != name) { size_t most = std::min((name.size() + x.size() + 3) * 2 / 6, least - 1), n = name_distance(name, x, most); if (n <= most) { best = x; least = n; } }
    return best.empty() ? "" : ". Did you mean '" + best + "'?";
}
template <class C> [[noreturn]] static void odd_keyword(const std::string& fn, const std::string& name, const C& names) { raise(E_TypeError, fn + " got an unexpected keyword argument '" + name + "'" + did_you_mean(name, names)); }
using Names = std::vector<std::string>;
// What a method gave for a number: one of a subclass (or a bool for an int) is taken with a warning.
static V strict_number(const V& r, const std::string& method, bool whole) {
    const V& u = uw(r); const char* t = whole ? "int" : "float"; if (whole ? !is_int(u) : u.t != FLOAT) raise(E_TypeError, method + " returned non-" + t + " (type " + tname(r) + ")");
    if (&u == &r && u.t != BOOL) return r;
    warn_("DeprecationWarning", method + " returned non-" + t + " (type " + tname(r) + ").  The ability to return an instance of a strict subclass of " + t + " is deprecated, and may be removed in a future version of Python.");
    return u.t == BOOL ? V::Int(u.b) : u;
}
static double num(const V& v) {
    if (v.t == FLOAT) return v.f;
    if (v.is(K_BIG)) return bdbl(to_big(v));
    if (v.t == INT || v.t == BOOL) return (double)small(v);
    if (uw(v).t == FLOAT) return uw(v).f;
    V r; if (v.is(K_INST) && user_dunder(v, "__float__", r)) return strict_number(r, tname(v) + ".__float__", false).f;
    if (v.is(K_INST) && user_dunder(v, "__index__", r)) return num(strict_number(r, "__index__", true));
    if (&uw(v) != &v) return num(uw(v));
    raise(E_TypeError, "must be real number, not " + tname(v));
}
static V as_int(const V& v0, const char* what = nullptr) {               // operator.index()
    const V& v = uw(v0); if (v.t == INT || v.is(K_BIG)) return v; if (v.t == BOOL) return V::Int(v.b);
    V r; if (v.is(K_INST) && user_dunder(v, "__index__", r)) return strict_number(r, "__index__", true);
    raise(E_TypeError, what ? std::string(what) : "'" + tname(v0) + "' object cannot be interpreted as an integer");
}
[[noreturn]] static void too_large() { raise(E_OverflowError, "Python int too large to convert to C ssize_t"); }
static int64_t index_of(const V& v0, const char* what = nullptr) { if (v0.t == INT) return v0.i; V v = as_int(v0, what); if (v.t != INT) too_large(); return v.i; }
static int64_t clamp_of(const V& v0, const char* what = nullptr) { if (v0.t == INT) return v0.i; V v = as_int(v0, what); return v.t == INT ? v.i : v.as<BigObj>()->neg ? INT64_MIN : INT64_MAX; }      // the ends of slices: any number beyond the end will do
static std::string tname_none(const V& v) { return v.none() ? "None" : tname(v); }        // as argument clinic names it
static bool not_iterable(const PyExc& e, const V& v);
static int64_t item_of(const V& v0) { if (v0.t == INT) return v0.i; V v = as_int(v0); if (v.t != INT) raise(E_IndexError, "cannot fit 'int' into an index-sized integer"); return v.i; }
static char byte_of(const V& v0) { V v = as_int(v0); if (v.t != INT || v.i < 0 || v.i > 255) raise(E_ValueError, "byte must be in range(0, 256)"); return (char)v.i; }
static bool parse_int(std::string s, int base, V& out) {
    size_t a = s.find_first_not_of(" \t\n\r\f\v"); if (a == std::string::npos) return false;
    s = s.substr(a, s.find_last_not_of(" \t\n\r\f\v") - a + 1);
    bool neg = false; size_t p = 0; if (s[0] == '-' || s[0] == '+') { neg = s[0] == '-'; p = 1; }
    bool pre = false;
    if (p + 1 < s.size() && s[p] == '0') { char c = (char)std::tolower(s[p + 1]); int b = c == 'x' ? 16 : c == 'o' ? 8 : c == 'b' ? 2 : 0; if (b && (base == 0 || base == b)) { base = b; p += 2; pre = true; } }
    if (base == 0) { base = 10; if (p < s.size() && s[p] == '0' && s.find_first_not_of("0_", p) != std::string::npos) return false; }      // 010 is not a number
    if (pre && p < s.size() && s[p] == '_') ++p;
    if (p >= s.size()) return false;
    Big r; int64_t acc = 0; bool isbig = false, us = true; uint32_t part = 0, scale = 1;
    auto push = [&] { uint64_t c2 = part; for (auto& x : r.d) { c2 += (uint64_t)x * scale; x = (uint32_t)c2; c2 >>= 32; } if (c2) r.d.push_back((uint32_t)c2); part = 0; scale = 1; };
    if (!(base & (base - 1)) && s.size() - p > 64) {     // power of two: bits as they are
        int k = __builtin_ctz(base); size_t bit = 0; r.d.assign((s.size() - p) * k / 32 + 2, 0); us = s[s.size() - 1] == '_'; if (s[p] == '_') return false;
        for (size_t i = s.size(); i-- > p;) { char c = (char)std::tolower(s[i]); if (c == '_') { if (s[i - 1] == '_') return false; continue; } int v = c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'z' ? c - 'a' + 10 : 99; if (v >= base) return false; uint64_t w = (uint64_t)v << (bit % 32); r.d[bit / 32] |= (uint32_t)w; r.d[bit / 32 + 1] |= (uint32_t)(w >> 32); bit += k; }
        if (us) return false; r.neg = neg; out = from_big(r); return true;
    }
    for (; p < s.size(); ++p) {
        char c = (char)std::tolower(s[p]);
        if (c == '_') { if (us) return false; us = true; continue; }
        us = false; int v = c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'z' ? c - 'a' + 10 : 99;
        if (v >= base) return false;
        if (!isbig) { int64_t t; if (__builtin_mul_overflow(acc, base, &t) || __builtin_add_overflow(t, v, &t)) { isbig = true; r = big_i(acc); } else { acc = t; continue; } }
        part = part * base + v; scale *= base; if ((uint64_t)scale * base >> 32) push();
    }
    if (us) return false;
    if (isbig) { if (scale > 1) push(); r.neg = neg; out = from_big(r); } else out = V::Int(neg ? -acc : acc);
    return true;
}
static int64_t max_digits = 4300;                                       // sys.set_int_max_str_digits
static void check_digits(const std::string& s, int base) {
    if (!max_digits || (int64_t)s.size() <= max_digits || (base & (base - 1)) == 0 && base) return;
    if (base == 0 && s.find_first_of("xXoObB") != std::string::npos) return; int64_t n = 0; for (char c : s) n += std::isalnum((unsigned char)c) != 0;
    if (n > max_digits) raise(E_ValueError, "Exceeds the limit (" + std::to_string(max_digits) + " digits) for integer string conversion: value has " + std::to_string(n) + " digits; use sys.set_int_max_str_digits() to increase the limit");
}
V bigint(const char* dec) { V r; parse_int(dec, 10, r); return r; }

char* few_decimals(char* q, double d) {            // as in most programs: a whole number divided by a power of ten, with less than 16 digits, gives back only the double it stands for
    static const int64_t TEN[] = {1, 10, 100, 1000, 10000}; double a = std::fabs(d); if (!(a >= 1e-3 && a < 1e10)) return nullptr;
    for (int k = 0; k < 5; ++k) if (double m = a * (double)TEN[k]; m == std::floor(m) && m / (double)TEN[k] == a) {
        if (d < 0) *q++ = '-'; int64_t n = (int64_t)m; q = std::to_chars(q, q + 24, n / TEN[k]).ptr; *q++ = '.'; if (!k) *q++ = '0'; else { int64_t r = n % TEN[k]; for (int j = k; j--; r /= 10) q[j] = (char)('0' + r % 10); q += k; while (q[-1] == '0' && q[-2] != '.') --q; } return q;      // zeros: the product with the smaller power may have been rounded
    }
    return nullptr;
}
static std::string float_repr(double d) {
    if (std::isnan(d)) return "nan";
    if (std::isinf(d)) return d < 0 ? "-inf" : "inf";
    if (d == 0) return std::signbit(d) ? "-0.0" : "0.0";
    char c[32]; if (char* q = few_decimals(c, d)) return std::string(c, q);
    char b[48]; char *p = b, *z = std::to_chars(b, b + 48, d, std::chars_format::scientific).ptr, *e = z - 1; while (*e != 'e') --e; std::string o; o.reserve(26); if (*p == '-') { o = '-'; ++p; }
    int ex = std::atoi(std::string(e + 1, z).c_str()), n = (int)(e - p); if (n > 1) { p[1] = p[0]; ++p; --n; }      // now p: the n digits, without the point
    if (ex < -4 || ex >= 16) { o += *p; if (n > 1) { o += '.'; o.append(p + 1, n - 1); } char t[16]; std::snprintf(t, 16, "e%c%02d", ex < 0 ? '-' : '+', std::abs(ex)); o += t; }
    else if (ex < 0) { o += "0."; o.append(-ex - 1, '0'); o.append(p, n); }
    else if (n <= ex + 1) { o.append(p, n); o.append(ex + 1 - n, '0'); o += ".0"; }
    else { o.append(p, ex + 1); o += '.'; o.append(p + ex + 1, n - ex - 1); }
    return o;
}
static std::string int_str(const V& v, int base = 10, bool free = false) {
    if (v.is(K_BIG)) {
        auto text = [&] { return bstr(to_big(v), base); }; if (base != 10 || free || !max_digits) return text();
        auto over = [&] { return (int64_t)(std::max(v.as<BigObj>()->d.size(), (size_t)1) - 1) * 32 * 0.30102999 > (double)max_digits; }; std::string s; if (!over()) s = text();
        if (s.empty() || (int64_t)s.size() - (s[0] == '-') > max_digits) raise(E_ValueError, "Exceeds the limit (" + std::to_string(max_digits) + " digits) for integer string conversion; use sys.set_int_max_str_digits() to increase the limit"); return s;
    }
    if (base == 10) return std::to_string(small(v));
    return bstr(big_i(small(v)), base);
}
static std::string str_repr(const std::string& s) {
    size_t n = s.size(), i = 0; while (i < n && s[i] >= ' ' && s[i] < 0x7F && s[i] != '\'' && s[i] != '\\') ++i;
    if (i == n) { std::string o; o.reserve(n + 2); o += '\''; o += s; o += '\''; return o; }
    char q = s.find('\'') != std::string::npos && s.find('"') == std::string::npos ? '"' : '\''; std::string o(1, q);
    for (size_t p = 0; p < s.size();) {
        size_t st = p; uint32_t c = get_u8(s, p); char t[16];
        if (c == (uint32_t)q || c == '\\') { o += '\\'; o += (char)c; }
        else if (c == '\n') o += "\\n"; else if (c == '\r') o += "\\r"; else if (c == '\t') o += "\\t";
        else if (!printable(c)) { std::snprintf(t, 16, c < 256 ? "\\x%02x" : c < 65536 ? "\\u%04x" : "\\U%08x", c); o += t; }
        else o += s.substr(st, p - st);
    }
    return o + q;
}
static std::string bytes_repr(const std::string& s) {
    char q = s.find('\'') != std::string::npos && s.find('"') == std::string::npos ? '"' : '\''; std::string o = std::string("b") + q;
    for (unsigned char c : s) { char t[8];
        if (c == (unsigned char)q || c == '\\') { o += '\\'; o += (char)c; } else if (c == '\n') o += "\\n"; else if (c == '\r') o += "\\r"; else if (c == '\t') o += "\\t";
        else if (c < 32 || c > 126) { std::snprintf(t, 8, "\\x%02x", c); o += t; } else o += (char)c; }
    return o + q;
}

// ---------- hashing / equality ----------
// The entries of a set one by one, whatever happens to it meanwhile.
#define EACH_ENTRY(x_, s_) for (size_t i_ = 0; i_ < (s_)->tab.size(); ++i_) if (SetObj::E x_ = (s_)->tab[i_]; x_.k.set())
static const uint64_t HM = (1ull << 61) - 1;
static int64_t hash_double(double d) {
    if (std::isinf(d)) return d > 0 ? 314159 : -314159;
    if (std::isnan(d)) return 0;
    int e; double m = std::frexp(d, &e); int sg = 1; if (m < 0) { sg = -1; m = -m; }
    uint64_t x = 0;
    while (m != 0) { x = ((x << 28) & HM) | x >> 33; m *= 268435456.0; e -= 28; uint64_t y = (uint64_t)m; m -= (double)y; x += y; if (x >= HM) x -= HM; }
    e = e >= 0 ? e % 61 : 60 - ((-1 - e) % 61); x = ((x << e) & HM) | x >> (61 - e);
    int64_t r = (int64_t)x * sg; return r == -1 ? -2 : r;
}
static int64_t cplx_hash(const V& v);
static int64_t hash_given(const V& r) {                // what a __hash__() returned
    const V& n = uw(r); if (n.t == INT) return n.i == -1 ? -2 : n.i; if (n.t != BOOL && !n.is(K_BIG)) raise(E_TypeError, "__hash__ method should return an integer"); return hash(n);
}
int64_t hash_slow(const V& v) {
    switch (v.t) {
        case INT: { uint64_t u = v.i < 0 ? 0 - (uint64_t)v.i : (uint64_t)v.i; int64_t r = (int64_t)(u % HM); if (v.i < 0) r = -r; return r == -1 ? -2 : r; }
        case BOOL: return v.b;
        case NONE: return 0xFCA86420;
        case FLOAT: return hash_double(v.f);
        default: break;
    }
    switch (v.kind()) {
        case K_STR: { auto s = v.as<StrObj>(); if (!s->hashed) { s->h = s->s.empty() ? 0 : (int64_t)std::hash<std::string>()(s->s); if (s->h == -1) s->h = -2; s->hashed = true; } return s->h; }
        case K_MEM: return hash(mem_hash(v)); case K_CPLX: return cplx_hash(v);
        case K_BYTES: if (v.as<BytesObj>()->mut) break; if (v.as<BytesObj>()->s.empty()) return 0; return (int64_t)std::hash<std::string>()(v.as<BytesObj>()->s);
        case K_BIG: { Big b = to_big(v); uint64_t r = 0; for (size_t i = b.d.size(); i--;) r = (uint64_t)(((__uint128_t)r << 32 | b.d[i]) % HM); int64_t x = b.neg ? -(int64_t)r : (int64_t)r; return x == -1 ? -2 : x; }
        case K_TUPLE: {
            const uint64_t P1 = 11400714785074694791ull, P2 = 14029467366897019727ull, P5 = 2870177450012600261ull; uint64_t a = P5;
            for (auto& x : T(v)) { a += (uint64_t)hash(x) * P2; a = a << 31 | a >> 33; a *= P1; }
            a += T(v).size() ^ (P5 ^ 3527539ull); return a == (uint64_t)-1 ? 1546275796 : (int64_t)a;
        }
        case K_SET: if (!v.as<SetObj>()->frozen) break; { uint64_t h = 0; for (auto& e : v.as<SetObj>()->tab) if (e.k.set()) h ^= ((uint64_t)e.h ^ 89869747ull ^ ((uint64_t)e.h << 16)) * 3644798167ull; h ^= (v.as<SetObj>()->used + 1) * 1927868237ull; h ^= (h >> 11) ^ (h >> 25); h = h * 69069ull + 907133923ull; return (int64_t)h; }
        case K_RANGE: { auto r = v.as<RangeObj>(); return hash(tuple({r_len(r), r->n ? r_start(r) : V::Nil(), r->n > 1 || r->n < 0 ? r_step(r) : V::Nil()})); }
        case K_LIST: case K_DICT: case K_DEQUE: break; case K_VIEW: if (v.as<ViewObj>()->what != 1) break; return (int64_t)((uintptr_t)v.o >> 4);
        case K_SLICE: { auto s = v.as<SliceObj>(); uint64_t a = 2870177450012600261ull; for (const V* x : {&s->a, &s->b, &s->s}) { a += (uint64_t)hash(x->set() ? *x : V::Nil()) * 14029467366897019727ull; a = a << 31 | a >> 33; a *= 11400714785074694791ull; } return a == (uint64_t)-1 ? 1546275796 : (int64_t)a; }
        case K_INST: {
            V r; auto c = v.as<InstObj>()->c(); auto& core = c->core(); if (core.hashed == 1) return (int64_t)((uintptr_t)v.o >> 4); if (core.hashed == 3) goto bad;
            if (core.hashed == 2) { V f = *core.hash; return hash_given(f.is(K_MEMBER) ? callv(bind_attr(f, v)) : callv(f, v)); }
            static int hid = intern("__hash__"), eid = intern("__eq__");
            for (auto k : c->mro) { V* h = k->attrs.get(hid); if (h) { if (h->none()) goto bad; return hash_given(callv(*h, v)); } if (k->attrs.get(eid)) goto bad; if (k->builtin && !k->bases.empty() && &uw(v) != &v) break; }
            if (&uw(v) != &v) return hash(uw(v));
            return (int64_t)((uintptr_t)v.o >> 4);
        }
        case K_CLASS: if (v.as<ClassObj>()->meta.is(K_CLASS)) { static int hid = intern("__hash__"); const V* f = v.as<ClassObj>()->meta.as<ClassObj>()->lookup(hid); if (f && f->none()) goto bad; if (f && f->is(K_FUNC)) { V g = *f; return hash_given(callv(g, v)); } } return (int64_t)((uintptr_t)v.o >> 4);
        case K_MEMBER: return (int64_t)(intptr_t)v.as<MemberObj>()->cls.o >> 4 ^ v.as<MemberObj>()->id;
        case K_BOUND: { auto b = v.as<BoundObj>(); return (b->self.t == OBJ ? (int64_t)(intptr_t)b->self.o >> 4 : hash(b->self)) ^ (b->fn.is(K_NATIVE) ? (int64_t)std::hash<std::string>()(b->fn.as<NativeObj>()->name) : hash(b->fn)); }
        default: return (int64_t)((uintptr_t)v.o >> 4);
    }
bad:
    raise(E_TypeError, "unhashable type: '" + tname(v) + "'");
}
static int num_cmp(const V& a, const V& b, bool& nan) {
    nan = false;
    if (a.t == FLOAT || b.t == FLOAT) {
        double x, y;
        if (a.is(K_BIG) || b.is(K_BIG)) { const V& f = a.t == FLOAT ? a : b;
            if (std::isnan(f.f)) { nan = true; return 0; }
            if (std::isinf(f.f)) return (f.f > 0) == (&f == &a) ? 1 : -1;
            bool n2; V fi = int_from_double(f.f); return &f == &a ? num_cmp(fi, b, n2) : num_cmp(a, fi, n2); }
        if (a.t != FLOAT || b.t != FLOAT) { // int vs double: compare exactly
            const V& f = a.t == FLOAT ? a : b; const V& i = a.t == FLOAT ? b : a; int64_t n = small(i);
            if (std::isnan(f.f)) { nan = true; return 0; }
            int c; if (f.f >= 9.3e18) c = -1; else if (f.f <= -9.3e18) c = 1;
            else { long double lf = f.f, ln = n; c = ln < lf ? -1 : ln > lf ? 1 : 0; }
            return &i == &a ? c : -c;
        }
        x = a.f; y = b.f;
        if (std::isnan(x) || std::isnan(y)) { nan = true; return 0; }
        return x < y ? -1 : x > y ? 1 : 0;
    }
    if (!a.is(K_BIG) && !b.is(K_BIG)) { int64_t x = small(a), y = small(b); return x < y ? -1 : x > y; }
    Big x = to_big(a), y = to_big(b); if (x.neg != y.neg) return x.neg ? -1 : 1;
    int c = mcmp(x.d, y.d); return x.neg ? -c : c;
}
bool is_(const V& a, const V& b) {
    if (a.t != b.t) return false;
    switch (a.t) { case BOOL: return a.b == b.b; case INT: return a.i == b.i; case FLOAT: return std::memcmp(&a.f, &b.f, 8) == 0; case OBJ:
        if (a.o == b.o) return true;
        if (a.is(K_STR) && b.is(K_STR)) return S(a).size() <= 20 && S(a) == S(b);     // short strings behave as interned
        if (a.is(K_TUPLE) && b.is(K_TUPLE)) return T(a).empty() && T(b).empty();
        return false;
        default: return true; }
}
bool eq(const V& a, const V& b) {
    if (a.t == OBJ && b.t == OBJ && a.o == b.o) return true;
    if (a.is(K_STR) && b.is(K_STR)) return S(a) == S(b);
    if (a.t == INT && b.t == INT) return a.i == b.i;
    return truth(compare(EQ, a, b));
}

// ---------- dict / set ----------
// eq() of numbers and bytes, that cannot run code of the program; -1 for the others
static int eq_safe(const V& a, const V& b) {
    if (a.t == OBJ && b.t == OBJ && a.o->kind == b.o->kind) {
        if (a.o->kind == K_STR) return a.as<StrObj>()->s == b.as<StrObj>()->s;
        if (a.o->kind == K_TUPLE) { auto &x = a.as<TupleObj>()->v, &y = b.as<TupleObj>()->v; if (x.size() != y.size()) return 0; for (size_t i = 0; i < x.size(); ++i) if (!is_same(x[i], y[i])) if (int r = eq_safe(x[i], y[i]); r <= 0) return r; return 1; }
        if (a.o->kind == K_CLASS && !a.as<ClassObj>()->meta.set() && !b.as<ClassObj>()->meta.set()) return a.o == b.o;
    }
    auto plain = [](const V& v) { return v.t != OBJ || v.o->kind == K_BIG || v.o->kind == K_STR || v.o->kind == K_BYTES; }; return plain(a) && plain(b) ? eq(a, b) : -1; }
static inline size_t slot(int64_t h, size_t m) { return (size_t)h * 0x9E3779B97F4A7C15ull >> __builtin_clzll(m); }
void DictObj::Index::make(size_t size) {
    if (size != n) { auto q = (int32_t*)::operator new(size * 4); if (p) ::operator delete(p); p = q; n = (uint32_t)size; }
    std::memset(p, 0xFF, size * 4);
}
// Entry j has the hash of k. 1: it is the one; 0: it is not; -1: comparing changed the dict, look again.
static int same_key(const DictObj* d, size_t j, const V& k) {
    const V& e = d->es[j].k; if (is_same(e, k)) return 1; if (int r = eq_safe(e, k); r >= 0) return r;
    V mine = e, key = k; auto p = d->es.data(); auto q = d->idx.p; size_t n = d->es.size(); bool same = eq(mine, key);
    return d->es.data() != p || d->idx.p != q || d->es.size() != n || !is_same(d->es[j].k, mine) ? -1 : same;
}
int64_t DictObj::find(const V& k, int64_t h) const {
    if (idx.empty()) {
        for (size_t j = head, n = es.size(); j < n; ++j) if (const E& e = es[j]; e.has(h) && e.k.set()) { if (e.k.t == OBJ && k.t == OBJ && e.k.o == k.o) return (int64_t)j; V key; if (!k.is(K_STR)) key = k; int r = same_key(this, j, key.set() ? key : k); if (r > 0) return (int64_t)j; if (r < 0) return find(key, h); }
        return -1;
    }
    size_t m = idx.size() - 1, i = slot(h, m);
    if (k.is(K_STR)) {                             // nearly always, and then the keys are strings too: no code of the program runs
        const std::string& t = k.as<StrObj>()->s; const E* p = es.data();
        for (;; i = (i + 1) & m) {
            int32_t j = idx[i]; if (j == -1) return -1; if (j < 0) continue; const E& e = p[j]; if (!e.has(h) || e.k.t != OBJ) continue;
            if (e.k.o == k.o) return j; if (e.k.o->kind != K_STR) break; if (e.k.as<StrObj>()->s == t) return j;
        }
    }
    for (; idx[i] != -1; i = (i + 1) & m) {
        int64_t j = idx[i]; if (j < 0 || !es[j].has(h) || !es[j].k.set()) continue;
        if (is_same(es[j].k, k)) return j; V key = k; int r = same_key(this, (size_t)j, key); if (r > 0) return j; if (r < 0) return find(key, h);
    }
    return -1;
}
V* DictObj::get(const V& k) const { int64_t h = hash(k), i = find(k, h); return i < 0 ? nullptr : const_cast<V*>(&es[i].v); }
void DictObj::rebuild(size_t gap) {
    size_t w = (size_t)live, n = 8; while (n * 2 / 3 < w + w / 4) n *= 2; if (w < FEW) n = 0;      // without an index there is room for FEW entries
    size_t room = gap + (n ? n * 2 / 3 : 0);
    if (gap || room > es.capacity()) { std::vector<E> to; to.reserve(std::max(room, gap + w + 1)); to.resize(gap); for (auto& e : es) if (e.k.set()) to.push_back(std::move(e)); es.swap(to); }
    else { size_t q = 0; for (size_t r = 0; r < es.size(); ++r) if (es[r].k.set()) { if (q != r) es[q] = std::move(es[r]); ++q; } es.resize(q); }
    head = (uint32_t)gap; fill = 0; if (!n) { idx.clear(); fill = (int32_t)w; return; }
    idx.make(n); fill = (int32_t)w;
    for (size_t j = gap; j < es.size(); ++j) { size_t i = slot(es[j].h(), n - 1); while (idx[i] != -1) i = (i + 1) & (n - 1); idx[i] = (int32_t)j; }
}
bool DictObj::full() const { return idx.empty() ? fill >= (int32_t)FEW : (size_t)(fill + 1) * 3 > idx.size() * 2; }      // always leaves free slots, or find() would never stop
void DictObj::name(size_t j) { ++fill; if (idx.empty()) return; size_t m = idx.size() - 1, i = slot(es[j].h(), m); while (idx[i] != -1) i = (i + 1) & m; idx[i] = (int32_t)j; }
void DictObj::unname(size_t j) { if (idx.empty()) return; size_t m = idx.size() - 1, i = slot(es[j].h(), m); while (idx[i] != (int32_t)j) i = (i + 1) & m; idx[i] = -2; }
void DictObj::put(const V& k, const V& v) { put(k, v, hash(k)); }
void DictObj::put(const V& k, const V& v, int64_t h) {
    int64_t j = find(k, h);
    if (j >= 0) { V keep = v; std::swap(es[j].v, keep); return; }
    add(k, v, h);
}
void DictObj::add(const V& k, const V& v, int64_t h) { if (full()) rebuild(); if (__builtin_expect(!es.capacity(), 0)) es.reserve(4); es.emplace_back(k, v, h); ++live; name(es.size() - 1); }
bool DictObj::erase(const V& k, V* old) {
    int64_t h = hash(k), j = find(k, h); if (j < 0) return false;
    V kk = es[j].k, vv = es[j].v; es[j].k = V(); es[j].v = V(); --live; if (old) *old = vv;
    if (live == 0) { es.clear(); idx.clear(); head = 0; fill = 0; }
    else {                                                            // drop dead entries at the ends, so that popitem() stays fast
        while (!es.back().k.set()) { unname(es.size() - 1); es.pop_back(); }
        while (!es[head].k.set()) unname(head++);
    }
    return true;
}
void DictObj::to_back(int64_t j) {
    if ((size_t)j + 1 == es.size()) return; E e = es[j]; es[j].k = V(); es[j].v = V(); --live; while (!es[head].k.set()) unname(head++);
    if (full()) rebuild();
    es.push_back(std::move(e)); ++live; name(es.size() - 1);
}
void DictObj::to_front(int64_t j) {
    if ((size_t)j == head) return; E e = es[j]; es[j].k = V(); es[j].v = V(); --live; while (!es.back().k.set()) { unname(es.size() - 1); es.pop_back(); }
    if (!head || full()) rebuild((size_t)std::max<int64_t>(8, live));
    es[--head] = std::move(e); ++live; name(head);
}
int64_t SetObj::find(const V& k, int64_t h) const {
    size_t m = tab.size() - 1, i = (size_t)h & m; uint64_t pt = (uint64_t)h;
    for (;;) {
        int pr = i + 9 <= m ? 9 : 0; size_t j = i;
        do {
            const E& e = tab[j]; if (!e.k.set()) { if (e.h == 0) return -1; }
            else if (e.h == h) {
                if (is_same(e.k, k)) return (int64_t)j;
                if (int r = eq_safe(e.k, k); r >= 0) { if (r) return (int64_t)j; }
                else { V mine = e.k, key = k; auto p = tab.data(); bool same = eq(mine, key); if (tab.data() != p || !is_same(tab[j].k, mine)) return find(key, h); if (same) return (int64_t)j; }
            }
            ++j;
        } while (pr--);
        pt >>= 5; i = (i * 5 + 1 + pt) & m;
    }
}
static const V& set_key(const V& k0, V& tmp) { const V& k = uw(k0); if (k.is(K_SET) && !k.as<SetObj>()->frozen) { static int hs = intern("__hash__"); if (&k != &k0) if (const V* h = class_lookup(k0, hs); h && !h->none()) return k0; tmp = set_(true); tmp.as<SetObj>()->merge(*k.as<SetObj>()); return tmp; } return k0; }
bool SetObj::has(const V& k0) const { V t; const V& k = set_key(k0, t); return find(k, hash(k)) >= 0; }
static void set_clean(std::vector<SetObj::E>& tab, const V& k, int64_t h) {
    size_t m = tab.size() - 1, i = (size_t)h & m; uint64_t pt = (uint64_t)h;
    for (;;) {
        int pr = i + 9 <= m ? 9 : 0; size_t j = i;
        do { if (!tab[j].k.set()) { tab[j].k = k; tab[j].h = h; return; } ++j; } while (pr--);
        pt >>= 5; i = (i * 5 + 1 + pt) & m;
    }
}
void SetObj::resize(int64_t mu) {
    size_t n = 8; while ((int64_t)n <= mu) n <<= 1;
    std::vector<E> old(n); old.swap(tab); for (auto& e : old) if (e.k.set()) set_clean(tab, e.k, e.h);
    fill = used;
}
void SetObj::add(const V& k) { add(k, hash(k)); }
void SetObj::add(const V& k, int64_t h) {
    if (find(k, h) >= 0) return;
    size_t m = tab.size() - 1, i = (size_t)h & m; uint64_t pt = (uint64_t)h;
    for (;;) {
        int pr = i + 9 <= m ? 9 : 0; size_t j = i;
        do { E& e = tab[j]; if (!e.k.set() && e.h == 0) { e.k = k; e.h = h; ++fill; ++used; if (fill * 5 >= (int64_t)m * 3) resize(used > 50000 ? used * 2 : used * 4); return; } ++j; } while (pr--);
        pt >>= 5; i = (i * 5 + 1 + pt) & m;
    }
}
bool SetObj::erase(const V& k0) { V t; const V& k = set_key(k0, t); return erase(k, hash(k)); }
bool SetObj::erase(const V& k, int64_t h) { int64_t j = find(k, h); if (j < 0) return false; V keep = std::move(tab[j].k); tab[j].k = V(); tab[j].h = -1; --used; return true; }
void SetObj::merge(const SetObj& o) {
    if (&o == this || !o.used) return;
    if ((fill + o.used) * 5 >= (int64_t)(tab.size() - 1) * 3) resize((used + o.used) * 2);
    if (fill == 0 && tab.size() == o.tab.size() && o.fill == o.used) { tab = o.tab; fill = o.fill; used = o.used; return; }
    if (fill == 0) { for (auto& e : o.tab) if (e.k.set()) set_clean(tab, e.k, e.h); fill = used = o.used; return; }
    std::vector<E> src = o.tab; for (auto& e : src) if (e.k.set()) add(e.k, e.h);
}
static V copy_set(const V& s, bool frozen) { V r = set_(frozen); r.as<SetObj>()->merge(*s.as<SetObj>()); return r; }
static void set_keys(const V& s, const V& d) { for (auto& e : std::vector<DictObj::E>(d.as<DictObj>()->es)) if (e.k.set()) s.as<SetObj>()->add(e.k, e.h()); }      // of a dictionary, with the hashes that it has
static V mkset(const V& it, bool frozen) { if (it.is(K_SET)) return copy_set(it, frozen); V r = set_(frozen); if (it.is(K_DICT)) { set_keys(r, it); return r; } ForIter f(it); V x; while (f.next(x)) r.as<SetObj>()->add(x); return r; }
static void set_update(const V& s, const V& it) { if (it.is(K_SET)) { s.as<SetObj>()->merge(*it.as<SetObj>()); return; } if (it.is(K_DICT)) { set_keys(s, it); return; } ForIter f(it); V x; while (f.next(x)) s.as<SetObj>()->add(x); }
static V set_op(Op op, const V& a, const V& b0) {
    bool fz = a.as<SetObj>()->frozen; V b = b0.is(K_SET) ? b0 : mkset(b0, false); auto A = a.as<SetObj>(), B = b.as<SetObj>();
    if (op == OR) { V r = copy_set(a, fz); r.as<SetObj>()->merge(*B); return r; }
    if (op == AND) { if (b0.is(K_SET) && B->used > A->used) std::swap(A, B); V r = set_(fz); EACH_ENTRY(e, B) if (A->find(e.k, e.h) >= 0) r.as<SetObj>()->add(e.k, e.h); return r; }
    if (op == SUB) {
        if ((A->used >> 2) > B->used) { V r = copy_set(a, fz); EACH_ENTRY(e, B) r.as<SetObj>()->erase(e.k, e.h); return r; }
        V r = set_(fz); EACH_ENTRY(e, A) if (B->find(e.k, e.h) < 0) r.as<SetObj>()->add(e.k, e.h); return r;
    }
    V r = copy_set(b, fz); EACH_ENTRY(e, A) if (!r.as<SetObj>()->erase(e.k, e.h)) r.as<SetObj>()->add(e.k, e.h); return r;
}

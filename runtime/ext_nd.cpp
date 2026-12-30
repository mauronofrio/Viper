// _nd: typed n-dimensional arrays. pylib/numpy builds numpy's interface on top of it.
#include "viper_ext.hpp"
#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#endif
#include <algorithm>
#include <cfenv>
#include <charconv>
#include <functional>
#include <numeric>
#include <unordered_set>
#pragma GCC optimize("O3", "no-trapping-math")
namespace vp {
using namespace ext;
#define FN [](const Args& a) -> V
typedef std::vector<int64_t> Dims;
typedef _Float16 f16;

// ---- element types ----
enum DT : int { B1, I1, I2, I4, I8, U1, U2, U4, U8, F2, F4, F8, OB, US, SS, DT_N };
static const int SIZE[] = {1, 1, 2, 4, 8, 1, 2, 4, 8, 2, 4, 8, sizeof(V), 0, 0};
struct Bool8 { uint8_t x; operator uint8_t() const { return x; } Bool8() = default; template <class T> Bool8(T v) : x(v != T(0)) {} };
static bool is_i(int t) { return t >= I1 && t <= I8; } static bool is_u(int t) { return t >= U1 && t <= U8; } static bool is_f(int t) { return t >= F2 && t <= F8; } static bool is_n(int t) { return t < OB; }
static int promote(int a, int b) {
    if (a == b) return a; if (a > b) std::swap(a, b);
    if (b == OB) return OB; if (b == US || b == SS) return a == SS || b == US ? US : b; if (a == B1) return b;
    if (is_f(b)) { if (is_f(a)) return b; int s = SIZE[a]; int need = s == 1 ? F2 : s == 2 ? F4 : F8; return std::max(need, b); }
    if (is_i(a) && is_u(b)) { if (SIZE[a] > SIZE[b]) return a; return b == U8 ? F8 : I1 + (b - U1) + 1; }
    return b;
}
#define NUMS(X) X(B1, Bool8) X(I1, int8_t) X(I2, int16_t) X(I4, int32_t) X(I8, int64_t) X(U1, uint8_t) X(U2, uint16_t) X(U4, uint32_t) X(U8, uint64_t) X(F2, f16) X(F4, float) X(F8, double)
template <class T> struct Code;
#define X(c, t) template <> struct Code<t> { static const int v = c; };
NUMS(X)
#undef X
template <class F> static void by_type(int t, F f) {
    switch (t) {
#define X(c, T) case c: f(T()); break;
        NUMS(X)
#undef X
        default: raise(E_TypeError, "operation not supported for this dtype");
    }
}

// ---- arrays ----
struct Buf { int64_t rc = 0; char* p; size_t n; V owner; bool objs = false;
    Buf(size_t bytes, bool o) : n(bytes), objs(o) { p = bytes > (size_t)INT64_MAX - 64 ? nullptr : (char*)std::calloc(1, bytes + 64); if (!p) raise(E_MemoryError, "Unable to allocate " + std::to_string(bytes) + " bytes"); own = p; if (objs) for (size_t i = 0; i < n / sizeof(V); ++i) ((V*)p)[i] = V::Nil(); }
    Buf(char* from, size_t bytes, const V& keep) : p(from), n(bytes), owner(keep), own(nullptr) {}       // memory of another object, that `keep` keeps alive
    ~Buf() { if (objs) for (size_t i = 0; i < n / sizeof(V); ++i) ((V*)p)[i] = V(); std::free(own); }
    char* own; };
struct Mem { Buf* b = nullptr; Mem() {} explicit Mem(Buf* x) : b(x) { ++b->rc; } Mem(const Mem& m) : b(m.b) { if (b) ++b->rc; } Mem& operator=(const Mem& m) { if (m.b) ++m.b->rc; drop(); b = m.b; return *this; } ~Mem() { drop(); } void drop() { if (b && --b->rc == 0) delete b; b = nullptr; } };
struct Nd : InstObj { Mem mem; char* data = nullptr; int dt = F8; int isz = 8; Dims shape, st; bool write = true; V base;
    int nd() const { return (int)shape.size(); } int64_t size() const { int64_t n = 1; for (auto x : shape) n *= x; return n; } };
static V array_cls, scalar_cls[DT_N];
static Nd* as_nd(const V& v) { return v.is(K_INST) && v.as<InstObj>()->cls.o == array_cls.o ? static_cast<Nd*>(v.as<InstObj>()) : nullptr; }
static Nd* sub_nd(const V& v) { if (Nd* n = as_nd(v)) return n; return v.is(K_INST) && v.as<InstObj>()->c()->subof(array_cls.as<ClassObj>()) ? static_cast<Nd*>(v.as<InstObj>()) : nullptr; }
static Nd& nd(const V& v) { Nd* p = sub_nd(v); if (!p) raise(E_TypeError, "an array is required"); return *p; }
static Dims cstrides(const Dims& s, int isz) { Dims r(s.size()); int64_t k = isz; for (size_t i = s.size(); i--;) { r[i] = k; k *= s[i] ? s[i] : 1; } return r; }
static int64_t count(const Dims& s) { int64_t n = 1; for (auto x : s) { if (x < 0) raise(E_ValueError, "negative dimensions are not allowed"); if (x && n > INT64_MAX / 64 / x) raise(E_ValueError, "array is too big; `arr.size * arr.dtype.itemsize` is larger than the maximum possible size."); n *= x; } return n; }
static void few_dims(size_t n) { if (n > 64) raise(E_ValueError, "maximum supported dimension for an ndarray is currently 64, found " + std::to_string(n)); }
static V make(const Dims& s, int dt, int isz = 0) {
    few_dims(s.size()); if (int64_t z = isz ? isz : dt == US ? 4 : dt == SS ? 1 : SIZE[dt]; z < 0 || (z && count(s) > (INT64_MAX - 64) / z)) raise(E_ValueError, "array is too big; `arr.size * arr.dtype.itemsize` is larger than the maximum possible size.");
    auto n = new Nd; V r(n); n->cls = array_cls; n->dt = dt; n->isz = isz ? isz : dt == US ? 4 : dt == SS ? 1 : SIZE[dt]; n->shape = s; n->st = cstrides(s, n->isz); n->mem = Mem(new Buf((size_t)(count(s) * n->isz), dt == OB)); n->data = n->mem.b->p; return r;
}
static V view_of(const V& a, char* data, Dims shape, Dims st) { Nd& x = nd(a); auto n = new Nd; V r(n); n->cls = array_cls; n->dt = x.dt; n->isz = x.isz; n->mem = x.mem; n->data = data; n->shape = std::move(shape); n->st = std::move(st); n->write = x.write; n->base = x.base.set() ? x.base : a; return r; }
static Dims dims_of(const V& v); static bool contig(const Nd& n); static V convert(const V& a, int dt, int isz = 0);
static bool odd_bools(const char* p, size_t n) { return std::any_of(p, p + n, [](char c) { return (unsigned char)c > 1; }); }
// Memory of another object seen as an array: a memoryview, or an address with the object that owns it.
static V foreign(const V& from, int dt, int isz, int64_t at, const Dims& shape, const V& strides, const V& base, bool write) {
    if (dt == OB) raise(E_ValueError, "cannot create an OBJECT array from memory buffer"); auto n = new Nd; V r(n); n->cls = array_cls; n->dt = dt; n->isz = isz; n->shape = shape; few_dims(shape.size());
    n->st = strides.none() ? cstrides(shape, isz) : dims_of(strides); if (n->st.size() != shape.size()) raise(E_ValueError, "strides must be the same length as shape"); int64_t total = count(shape); __int128 lo = at, hi = (__int128)at + (total ? isz : 0);
    if (total) for (size_t i = 0; i < shape.size(); ++i) { __int128 d = (__int128)(shape[i] - 1) * n->st[i]; (d < 0 ? lo : hi) += d; }
    if (from.is(K_MEM)) {
        auto m = from.as<MemObj>(); if (m->flat && m->n > 1 && m->step != m->size1) raise(E_ValueError, "ndarray is not C-contiguous"); int64_t size = m->n * m->size1; char* p = m->n ? m->item(0) : nullptr;
        if (lo < 0 || hi > size) raise(E_TypeError, "buffer is too small for requested array"); n->mem = Mem(new Buf(p, (size_t)size, from)); n->data = p + at; n->write = write && !m->ro;
    } else { char* p = (char*)integer(from); if (total && !p) raise(E_ValueError, "the address of an array is null"); n->mem = Mem(new Buf(p + (int64_t)lo, (size_t)(hi - lo), base)); n->data = p + at; n->write = write; }
    n->base = base; if (dt == B1 && total && odd_bools(n->data + (int64_t)(lo - at), (size_t)(hi - lo))) {          // any other byte is True too, but the engine wants 1
        if (n->write) raise(E_ValueError, "Viper cannot share memory as bool when it has other values than 0 and 1"); V c = convert(r, B1, 1); Nd& x = nd(c); for (int64_t i = 0; i < total; ++i) x.data[i] = x.data[i] != 0; x.write = false; return c;
    }
    return r;
}
// The memory of an array for others: C-contiguous, or with one dimension.
static V buffer(const V& a) {
    static const char F[] = {'?', 'b', 'h', 0, 0, 'B', 'H', 0, 0, 'e', 'f', 'd'}; Nd& n = nd(a); constexpr bool wide = sizeof(long) == 8;
    char f = n.dt == I4 ? (wide ? 'i' : 'l') : n.dt == I8 ? (wide ? 'l' : 'q') : n.dt == U4 ? (wide ? 'I' : 'L') : n.dt == U8 ? (wide ? 'L' : 'Q') : n.dt < OB ? F[n.dt] : 0;
    if (!f) raise(E_BufferError, "Viper cannot give the memory of an array of this type"); bool flat = n.nd() == 1; if (!flat && !contig(n)) raise(E_BufferError, "Viper cannot give the memory of an array with several dimensions that is not C-contiguous");
    int64_t k = n.size(), step = flat ? n.st[0] : n.isz; int64_t span = k ? (k - 1) * std::abs(step) + n.isz : 0; char* low = k && step < 0 ? n.data + (k - 1) * step : n.data;
    auto m = new MemObj(a, n.data - low, k, k > 1 ? step : n.isz, !n.write); V r(m); m->raw = low; m->size = span; m->owner = a; m->fmt = f; m->size1 = n.isz; if (!flat) { m->flat = false; m->dims = n.shape; } return r;
}
// Whether every element of an array with this shape and these strides is inside the memory of `a`.
static bool inside(const Nd& a, int64_t at, const Dims& shape, const Dims& st, int isz) {
    if (shape.size() != st.size()) raise(E_ValueError, "strides must be the same length as shape"); few_dims(shape.size()); if (!count(shape)) return true;
    __int128 lo = (a.data - a.mem.b->p) + (__int128)at, hi = lo + isz; int64_t unit = a.dt == OB ? (int64_t)sizeof(V) : 1; if (lo % unit) return false;
    for (size_t i = 0; i < shape.size(); ++i) { __int128 d = (__int128)(shape[i] - 1) * st[i]; (d < 0 ? lo : hi) += d; if (shape[i] > 1 && st[i] % unit) return false; }
    return lo >= 0 && hi <= (__int128)a.mem.b->n;
}
static bool contig(const Nd& n) { int64_t k = n.isz; for (int i = n.nd(); i--;) { if (n.shape[i] != 1 && n.st[i] != k) return n.size() == 0; k *= n.shape[i]; } return true; }
static bool fcontig(const Nd& n) { int64_t k = n.isz; for (int i = 0; i < n.nd(); ++i) { if (n.shape[i] != 1 && n.st[i] != k) return n.size() == 0; k *= n.shape[i]; } return true; }
static V dims_v(const Dims& d) { std::vector<V> r; for (auto x : d) r.push_back(V::Int(x)); return tuple(std::move(r)); }
static Dims dims_of(const V& v) { if (v.t == INT) return {v.i}; if (!v.is(K_LIST) && !v.is(K_TUPLE)) if (!sub_nd(v)) return {integer(v)}; Dims d; for (auto& x : to_vec(v)) d.push_back(integer(x)); return d; }
static std::string shape_s(const Dims& d) { std::string s = "("; for (size_t i = 0; i < d.size(); ++i) s += (i ? "," : "") + std::to_string(d[i]); return s + (d.size() == 1 ? ",)" : ")"); }
static void writable(const Nd& n) { if (!n.write) raise(E_ValueError, "assignment destination is read-only"); }

// Calls f(ptrs, n) for every innermost run over k operands of the same shape.
template <class F> static void walk(Dims shape, std::vector<char*> p, std::vector<Dims> st, F f) {
    int k = (int)p.size(); for (auto s : shape) if (!s) return;
    Dims sh; std::vector<Dims> ss(k);              // join dimensions that are contiguous for every operand
    for (size_t i = 0; i < shape.size(); ++i) {
        if (shape[i] == 1) continue; bool join = !sh.empty(); if (join) for (int j = 0; j < k; ++j) join &= ss[j].back() == st[j][i] * shape[i];
        if (join) { sh.back() *= shape[i]; for (int j = 0; j < k; ++j) ss[j].back() = st[j][i]; } else { sh.push_back(shape[i]); for (int j = 0; j < k; ++j) ss[j].push_back(st[j][i]); }
    }
    if (sh.empty()) { sh = {1}; for (auto& s : ss) s = {0}; }
    int m = (int)sh.size(); Dims at(m, 0), in(k); for (int j = 0; j < k; ++j) in[j] = ss[j][m - 1];
    for (;;) {
        f(p.data(), in.data(), sh[m - 1]);
        int d = m - 2; for (; d >= 0; --d) { if (++at[d] < sh[d]) { for (int j = 0; j < k; ++j) p[j] += ss[j][d]; break; } for (int j = 0; j < k; ++j) p[j] -= ss[j][d] * (sh[d] - 1); at[d] = 0; }
        if (d < 0) return;
    }
}

// ---- elements <-> Python values ----
static uint64_t as_u64(const V& v) { V w = callv(bi("int"), v); if (w.t == INT) return (uint64_t)w.i; auto b = w.as<BigObj>(); uint64_t r = b->d.size() ? b->d[0] : 0; if (b->d.size() > 1) r |= (uint64_t)b->d[1] << 32; return b->neg ? 0 - r : r; }
static V load(const char* p, int dt, int isz) {
    switch (dt) {
        case B1: return V::Bool(*p != 0); case I1: return V::Int(*(int8_t*)p); case I2: return V::Int(*(int16_t*)p); case I4: return V::Int(*(int32_t*)p); case I8: return V::Int(*(int64_t*)p);
        case U1: return V::Int(*(uint8_t*)p); case U2: return V::Int(*(uint16_t*)p); case U4: return V::Int(*(uint32_t*)p);
        case U8: { uint64_t x = *(uint64_t*)p; if (x <= INT64_MAX) return V::Int((int64_t)x); auto b = new BigObj; V r(b); b->d = {(uint32_t)x, (uint32_t)(x >> 32)}; return r; }
        case F2: return V::Flt((double)*(f16*)p); case F4: return V::Flt(*(float*)p); case F8: return V::Flt(*(double*)p); case OB: return *(V*)p;
        case US: { std::string s; auto u = (const uint32_t*)p; int n = isz / 4; while (n && !u[n - 1]) --n; V r = str(""); static V chr = bi("chr"); bool ascii = true; for (int i = 0; i < n; ++i) ascii &= u[i] < 128; if (ascii) { for (int i = 0; i < n; ++i) s += (char)u[i]; return str(s); } for (int i = 0; i < n; ++i) s += to_str(callv(chr, V::Int(u[i]))); return str(s); }
        default: { int n = isz; while (n && !p[n - 1]) --n; return bytes(std::string(p, n)); }
    }
}
static V plain(const V& v) { if (v.is(K_INST)) { if (Nd* n = sub_nd(v)) if (n->size() == 1) return load(n->data, n->dt, n->isz); if (v.as<InstObj>()->payload.set()) return v.as<InstObj>()->payload; } return v; }
static const char* TNAME[] = {"bool", "int8", "int16", "int32", "int64", "uint8", "uint16", "uint32", "uint64", "float16", "float32", "float64", "object", "str", "bytes"};
static std::vector<uint32_t> utf32(const std::string& s) { std::vector<uint32_t> r; for (size_t i = 0; i < s.size();) { unsigned char c = s[i]; int n = c < 0x80 ? 1 : c < 0xe0 ? 2 : c < 0xf0 ? 3 : 4; uint32_t u = n == 1 ? c : c & (0xff >> (n + 1)); for (int k = 1; k < n && i + k < s.size(); ++k) u = u << 6 | ((unsigned char)s[i + k] & 63); r.push_back(u); i += n; } return r; }
static void store(char* p, int dt, int isz, const V& v0) {
    if (dt == OB) { *(V*)p = v0; return; }
    V v = plain(v0);
    if (dt == US) { auto u = utf32(to_str(v)); std::memset(p, 0, isz); std::memcpy(p, u.data(), std::min<size_t>(isz, u.size() * 4)); return; }
    if (dt == SS) { std::string s = v.is(K_STR) ? to_str(v) : v.is(K_BYTES) ? data(v) : to_str(v); std::memset(p, 0, isz); std::memcpy(p, s.data(), std::min<size_t>(isz, s.size())); return; }
    if (dt == B1) { *p = truth(v); return; }
    if (is_f(dt)) { double d; if (v.t == FLOAT) d = v.f; else if (v.t == INT) d = (double)v.i; else if (v.none()) d = NAN; else { if (v.is(K_LIST) || v.is(K_TUPLE) || sub_nd(v)) raise(E_ValueError, "setting an array element with a sequence."); d = number(callv(bi("float"), v)); } if (dt == F8) *(double*)p = d; else if (dt == F4) *(float*)p = (float)d; else *(f16*)p = (f16)d; return; }
    if (v.t == FLOAT) { if (std::isnan(v.f)) raise(E_ValueError, "cannot convert float NaN to integer"); if (std::isinf(v.f)) raise(E_OverflowError, "cannot convert float infinity to integer"); }
    else if (v.is(K_LIST) || v.is(K_TUPLE) || sub_nd(v)) raise(E_ValueError, "setting an array element with a sequence.");
    V w = v.t == INT ? v : callv(bi("int"), v);
    static const int64_t LO[] = {0, -128, -32768, INT32_MIN, INT64_MIN, 0, 0, 0, 0}, HI[] = {0, 127, 32767, INT32_MAX, INT64_MAX, 255, 65535, UINT32_MAX, INT64_MAX};
    if (w.t != INT) { if (dt == U8 && !w.as<BigObj>()->neg && w.as<BigObj>()->d.size() <= 2) { *(uint64_t*)p = as_u64(w); return; } if (dt == U8 || dt == I8) raise(E_OverflowError, "Python int too large to convert to C long"); raise(E_OverflowError, "Python integer " + to_str(w) + " out of bounds for " + TNAME[dt]); }
    if (w.i < LO[dt] || w.i > HI[dt]) raise(E_OverflowError, "Python integer " + to_str(w) + " out of bounds for " + TNAME[dt]);
    switch (SIZE[dt]) { case 1: *(int8_t*)p = (int8_t)w.i; break; case 2: *(int16_t*)p = (int16_t)w.i; break; case 4: *(int32_t*)p = (int32_t)w.i; break; default: *(int64_t*)p = w.i; }
}
static V scalar(int dt, const V& x) { if (dt == OB || !scalar_cls[dt].set()) return x; auto o = new InstObj; V r(o); o->cls = scalar_cls[dt]; o->payload = x; return r; }
static V item(const Nd& n, const char* p) { return scalar(n.dt, load(p, n.dt, n.isz)); }
static V unbox(const V& a) { Nd& n = nd(a); return n.nd() ? a : item(n, n.data); }

// ---- copies and conversions ----
template <class A, class B> static void cast_run(char** p, const int64_t* s, int64_t n) {
    if (s[0] == sizeof(A) && s[1] == sizeof(B)) { auto x = (const A*)p[0]; auto y = (B*)p[1]; for (int64_t i = 0; i < n; ++i) y[i] = (B)x[i]; return; }
    for (int64_t i = 0; i < n; ++i) *(B*)(p[1] + i * s[1]) = (B)*(const A*)(p[0] + i * s[0]);
}
static void assign(Nd& to, const Nd& from) {       // same shape
    if (to.dt == from.dt && to.isz == from.isz && to.dt != OB) {
        int z = to.isz; if (contig(to) && contig(from)) { std::memmove(to.data, from.data, (size_t)(to.size() * z)); return; }
        walk(to.shape, {from.data, to.data}, {from.st, to.st}, [z](char** p, const int64_t* s, int64_t n) {
            if (s[0] == z && s[1] == z) { std::memmove(p[1], p[0], (size_t)(n * z)); return; }
            if (z == 8) for (int64_t i = 0; i < n; ++i) *(int64_t*)(p[1] + i * s[1]) = *(int64_t*)(p[0] + i * s[0]); else for (int64_t i = 0; i < n; ++i) std::memmove(p[1] + i * s[1], p[0] + i * s[0], z); });
        return;
    }
    if (is_n(to.dt) && is_n(from.dt)) { by_type(from.dt, [&](auto x) { by_type(to.dt, [&](auto y) { walk(to.shape, {from.data, to.data}, {from.st, to.st}, cast_run<decltype(x), decltype(y)>); }); }); return; }
    walk(to.shape, {from.data, to.data}, {from.st, to.st}, [&](char** p, const int64_t* s, int64_t n) { for (int64_t i = 0; i < n; ++i) store(p[1] + i * s[1], to.dt, to.isz, from.dt == OB ? *(V*)(p[0] + i * s[0]) : load(p[0] + i * s[0], from.dt, from.isz)); });
}
static int str_size(const Nd& n, int dt) {         // item size needed to hold n's elements as text
    int64_t m = 1; static const int W[] = {5, 4, 6, 11, 21, 3, 5, 10, 20, 32, 32, 32}; if (is_n(n.dt)) m = W[n.dt]; else if (n.dt == US) m = n.isz / 4; else if (n.dt == SS) m = n.isz;
    else walk(n.shape, {n.data}, {n.st}, [&](char** p, const int64_t* s, int64_t k) { for (int64_t i = 0; i < k; ++i) m = std::max(m, len(str(to_str(plain(*(V*)(p[0] + i * s[0])))))); });
    return (int)(dt == US ? m * 4 : m);
}
static V convert(const V& a, int dt, int isz) { Nd& n = nd(a); if ((dt == US || dt == SS) && !isz) isz = str_size(n, dt); V r = make(n.shape, dt, isz); assign(nd(r), n); return r; }
static V as_type(const V& a, int dt) { return nd(a).dt == dt ? a : convert(a, dt); }

// ---- building from Python values ----
static bool is_seq_v(const V& v) { return v.is(K_LIST) || v.is(K_TUPLE) || v.is(K_RANGE) || (v.is(K_INST) && !sub_nd(v) && v.as<InstObj>()->payload.set() && (v.as<InstObj>()->payload.is(K_LIST) || v.as<InstObj>()->payload.is(K_TUPLE))); }
static int scalar_dt(const V& v) { if (!v.is(K_INST)) return -1; Obj* c = v.as<InstObj>()->cls.o; for (int i = 0; i < DT_N; ++i) if (scalar_cls[i].o == c && scalar_cls[i].set()) return i; return -1; }
static int dt_of(const V& v) {
    switch (v.t) { case BOOL: return B1; case INT: return I8; case FLOAT: return F8; default: break; }
    if (v.is(K_MEM) || (v.is(K_BYTES) && v.as<BytesObj>()->mut)) raise(E_TypeError, "Viper cannot make an array from a list with a " + type_name(v) + ": give numpy.asarray() of it");
    if (v.is(K_STR)) return US; if (v.is(K_BYTES)) return SS; if (Nd* n = sub_nd(v)) return n->dt; int s = scalar_dt(v); if (s >= 0) return s;
    if (v.is(K_BIG)) { auto b = v.as<BigObj>(); return !b->neg && b->d.size() <= 2 ? U8 : OB; }
    if (v.is(K_INST) && v.as<InstObj>()->payload.set()) { const V& p = v.as<InstObj>()->payload; if (p.t == INT || p.t == FLOAT || p.t == BOOL || p.is(K_STR) || p.is(K_BYTES)) return dt_of(p); }
    return OB;
}
struct Found { Dims shape; int dt = -1; bool ragged = false; size_t leaf = (size_t)-1; };
static void discover(const V& v, size_t depth, Found& f, bool objs) {
    Dims own; std::vector<V> kids; bool seq = is_seq_v(v); Nd* n = sub_nd(v);
    if (depth >= 64 && (seq || n)) raise(E_ValueError, "setting an array element with a sequence. The requested array would exceed the maximum number of dimension of 64.");
    if (seq) kids = to_vec(v);
    if (n) own = n->shape;
    if (seq || n) {
        if (n) { f.dt = f.dt < 0 ? n->dt : promote(f.dt, n->dt); }
        Dims mine = n ? own : Dims{(int64_t)kids.size()};
        for (size_t i = 0; i < mine.size(); ++i) {
            if (f.shape.size() <= depth + i) { if (f.shape.size() == (size_t)-1) return; f.shape.push_back(mine[i]); } else if (f.shape[depth + i] != mine[i]) f.ragged = true;
        }
        if (seq) for (auto& k : kids) { if (depth + 1 < f.shape.size() && !is_seq_v(k) && !sub_nd(k)) f.ragged = true; discover(k, depth + 1, f, objs); }
        return;
    }
    f.leaf = std::min(f.leaf, depth);
    int d = dt_of(v); f.dt = f.dt < 0 ? d : (f.dt == I8 && d == U8) || (f.dt == U8 && d == I8 && v.t == INT && v.i >= 0) ? U8 : promote(f.dt, d);
}
static void fill_from(const V& v, const Nd& n, size_t depth, char* p) {
    if (depth == n.shape.size()) { store(p, n.dt, n.isz, v); return; }
    if (Nd* s = sub_nd(v)) { if (!std::equal(s->shape.begin(), s->shape.end(), n.shape.begin() + depth, n.shape.end())) raise(E_ValueError, "setting an array element with a sequence."); Nd t; t.dt = n.dt; t.isz = n.isz; t.data = p; t.shape.assign(n.shape.begin() + depth, n.shape.end()); t.st.assign(n.st.begin() + depth, n.st.end()); assign(t, *s); return; }
    if (v.is(K_LIST) || v.is(K_TUPLE)) { auto all = [&](auto& x) { for (size_t i = 0; i < x.size() && (int64_t)i < n.shape[depth]; ++i) { V e = x[i]; fill_from(e, n, depth + 1, p + i * n.st[depth]); } if ((int64_t)x.size() != n.shape[depth]) raise(E_RuntimeError, "the sequence changed size while it was read"); }; if (v.is(K_LIST)) all(v.as<ListObj>()->v); else all(v.as<TupleObj>()->v); return; }
    auto x = to_vec(v); if ((int64_t)x.size() != n.shape[depth]) raise(E_ValueError, "setting an array element with a sequence."); for (size_t i = 0; i < x.size(); ++i) fill_from(x[i], n, depth + 1, p + i * n.st[depth]);
}
static int text_size(const V& v, int dt) { if (is_seq_v(v)) { int m = 0; for (auto& x : to_vec(v)) m = std::max(m, text_size(x, dt)); return m; } if (Nd* n = sub_nd(v)) return str_size(*n, dt); V p = plain(v); return dt == US ? (int)utf32(to_str(p)).size() * 4 : (int)(p.is(K_BYTES) ? data(p) : to_str(p)).size(); }
static V build(const V& v, int dt = -1, int isz = 0) {     // np.array
    if (Nd* n = sub_nd(v)) { if (dt < 0) { dt = n->dt; isz = n->isz; } return convert(v, dt, isz); }
    if (v.t != OBJ || !(is_seq_v(v))) { int d = dt < 0 ? dt_of(v) : dt; if ((d == US || d == SS) && !isz) isz = std::max(d == US ? 4 : 1, text_size(v, d)); V r = make({}, d, isz); store(nd(r).data, d, isz ? isz : SIZE[d], v); return r; }
    Found f; discover(v, 0, f, dt == OB); if (f.leaf < f.shape.size()) f.ragged = true; int d = dt >= 0 ? dt : f.dt < 0 ? F8 : f.dt;
    if (f.ragged) {
        Dims ok; std::function<bool(const V&, size_t)> same = [&](const V& x, size_t depth) { if (depth == ok.size()) return true; if (!is_seq_v(x) && !sub_nd(x)) return false; if (len(x) != ok[depth]) return false; for (auto& k : to_vec(x)) if (!same(k, depth + 1)) return false; return true; };
        for (size_t k = f.shape.size(); k--;) { ok.assign(f.shape.begin(), f.shape.begin() + k); if (same(v, 0)) break; }
        if (d != OB || dt < 0) raise(E_ValueError, "setting an array element with a sequence. The requested array has an inhomogeneous shape after " + std::to_string(ok.size()) + " dimensions. The detected shape was " + (ok.size() == 1 ? "(" + std::to_string(ok[0]) + ",)" : to_str(callv(bi("str"), dims_v(ok)))) + " + inhomogeneous part.");
        f.shape = ok;
    }
    if ((d == US || d == SS) && !isz) isz = std::max(d == US ? 4 : 1, text_size(v, d));
    V r = make(f.shape, d, isz); fill_from(v, nd(r), 0, nd(r).data); return r;
}
static V arr(const V& v) { return sub_nd(v) ? v : build(v); }
static bool weak(const V& v) { return v.t == INT || v.t == FLOAT || v.t == BOOL || v.is(K_BIG); }     // Python numbers adapt to the array's type

// ---- broadcasting ----
static Dims broadcast(const std::vector<const Nd*>& in) {
    size_t m = 0; for (auto n : in) m = std::max(m, n->shape.size()); Dims r(m, 1);
    for (auto n : in) for (size_t i = 0; i < n->shape.size(); ++i) { auto& x = r[m - n->shape.size() + i]; int64_t y = n->shape[i]; if (x == 1) x = y; else if (y != 1 && y != x) { std::string s = "operands could not be broadcast together with shapes "; for (auto k : in) s += shape_s(k->shape) + " "; raise(E_ValueError, s); } }
    return r;
}
static Dims stretch(const Nd& n, const Dims& to) { Dims r(to.size(), 0); size_t o = to.size() - n.shape.size(); for (size_t i = 0; i < n.shape.size(); ++i) r[o + i] = n.shape[i] == 1 ? 0 : n.st[i]; return r; }
static bool can_stretch(const Dims& from, const Dims& to) { if (from.size() > to.size()) return false; size_t o = to.size() - from.size(); for (size_t i = 0; i < from.size(); ++i) if (from[i] != 1 && from[i] != to[o + i]) return false; return true; }
static bool overlap(const Nd& a, const Nd& b) { return a.mem.b == b.mem.b; }
static void put_value(const V& target, const V& value) {
    Nd& t = nd(target); writable(t); V v = sub_nd(value) ? value : weak(value) || !is_seq_v(value) ? build(value, t.dt, t.isz) : t.dt == OB || t.dt == US || t.dt == SS ? build(value, t.dt, t.isz) : build(value);
    Dims vs = nd(v).shape; while (vs.size() > t.shape.size() && vs[0] == 1) vs.erase(vs.begin()); if (vs.size() != nd(v).shape.size()) { Dims s(nd(v).st.end() - vs.size(), nd(v).st.end()); v = view_of(v, nd(v).data, vs, s); }
    if (!can_stretch(nd(v).shape, t.shape)) raise(E_ValueError, "could not broadcast input array from shape " + shape_s(nd(v).shape) + " into shape " + shape_s(t.shape));
    if (overlap(t, nd(v)) && !(nd(v).data == t.data && nd(v).st == t.st && nd(v).shape == t.shape)) v = convert(v, nd(v).dt, nd(v).isz);
    Nd tmp; Nd& n = nd(v); tmp.dt = n.dt; tmp.isz = n.isz; tmp.data = n.data; tmp.shape = t.shape; tmp.st = stretch(n, t.shape); assign(t, tmp);
}

// ---- element by element operations ----
static int flags_;                                 // floating point events: 1 divide by zero, 2 overflow, 4 underflow, 8 invalid
static void clear_flags() { std::feclearexcept(FE_ALL_EXCEPT); flags_ = 0; }
static V read_flags() { int e = std::fetestexcept(FE_ALL_EXCEPT); return V::Int(flags_ | (e & FE_DIVBYZERO ? 1 : 0) | (e & FE_OVERFLOW ? 2 : 0) | (e & FE_INVALID ? 8 : 0)); }
enum Bin { ADD_, SUB_, MUL_, DIV_, FDIV_, MOD_, POW_, FMOD_, MAX_, MIN_, FMAX_, FMIN_, AND_, OR_, XOR_, LSH_, RSH_, EQ_, NE_, LT_, LE_, GT_, GE_, LAND_, LOR_, LXOR_, ATAN2_, HYPOT_, COPYSIGN_, LOGADD_, LOGADD2_, NEXT_, HEAVI_, GCD_, LCM_, FPOW_, BIN_N };
template <class T, class R, class F> static void run2(char** p, const int64_t* s, int64_t n, F f) {
    auto x = (const T*)p[0], y = (const T*)p[1]; auto o = (R*)p[2]; const int64_t z = sizeof(T);
    if (s[2] == sizeof(R)) {
        if (s[0] == z && s[1] == z) { for (int64_t i = 0; i < n; ++i) o[i] = f(x[i], y[i]); return; }
        if (s[0] == z && s[1] == 0) { T c = *y; for (int64_t i = 0; i < n; ++i) o[i] = f(x[i], c); return; }
        if (s[0] == 0 && s[1] == z) { T c = *x; for (int64_t i = 0; i < n; ++i) o[i] = f(c, y[i]); return; }
    }
    for (int64_t i = 0; i < n; ++i) *(R*)(p[2] + i * s[2]) = f(*(const T*)(p[0] + i * s[0]), *(const T*)(p[1] + i * s[1]));
}
template <class T> constexpr bool FL = std::is_same_v<T, f16> || std::is_floating_point_v<T>;
template <class T> using Wide = std::conditional_t<std::is_same_v<T, f16>, float, T>;
template <class T> static T fdivide(T a, T b) {
    if constexpr (FL<T>) { typedef Wide<T> W; W x = a, y = b; if (y == 0) return (T)(x / y); W m = std::fmod(x, y), d = (x - m) / y; if (m != 0) { if ((y < 0) != (m < 0)) d -= 1; } W r; if (d != 0) { r = std::floor(d); if (d - r > W(0.5)) r += 1; } else r = std::copysign(W(0), x / y); return (T)r; }
    else { if (b == 0) { flags_ |= 1; return 0; } if constexpr (std::is_signed_v<T>) { if (b == T(-1)) return (T)(0 - (std::make_unsigned_t<T>)a); T q = a / b; return (T)(q - ((a % b != 0) && ((a < 0) != (b < 0)))); } else return (T)(a / b); }
}
template <class T> static T modulo(T a, T b) {
    if constexpr (FL<T>) { typedef Wide<T> W; W x = a, y = b, m = std::fmod(x, y); if (y == 0) return (T)m; if (m != 0) { if ((y < 0) != (m < 0)) m += y; } else m = std::copysign(W(0), y); return (T)m; }
    else { if (b == 0) { flags_ |= 1; return 0; } if constexpr (std::is_signed_v<T>) { if (b == T(-1)) return 0; T m = a % b; return (T)(m && ((m < 0) != (b < 0)) ? m + b : m); } else return (T)(a % b); }
}
template <class T> static T ipow(T a, T b) { typedef std::make_unsigned_t<T> U; if constexpr (std::is_signed_v<T>) if (b < 0) raise(E_ValueError, "Integers to negative integer powers are not allowed."); uint64_t r = 1, x = (uint64_t)a, e = (uint64_t)b; while (e) { if (e & 1) r *= x; x *= x; e >>= 1; } return (T)(U)r; }
template <class T> static T gcd_(T a, T b) { typedef std::make_unsigned_t<T> U; U x = a < 0 ? U(0) - (U)a : (U)a, y = b < 0 ? U(0) - (U)b : (U)b; while (y) { U t = x % y; x = y; y = t; } return (T)x; }
template <class T> static double logadd(T x, T y, double ln2, double (*lg)(double), double (*ex)(double)) { if (x == y) return x + ln2; double d = (double)x - y; if (d > 0) return x + lg(ex(-d)); if (d <= 0) return y + lg(ex(d)); return d; }
static bool isnan_(double x) { return x != x; }

static void bin_run(int op, int dt, char** p, const int64_t* s, int64_t n) {       // both inputs of type dt
    if (dt == OB) {
        static const std::unordered_map<int, Op> OPS = {{ADD_, ADD}, {SUB_, SUB}, {MUL_, MUL}, {DIV_, DIV}, {FDIV_, FDIV}, {MOD_, MOD}, {POW_, POW}, {AND_, AND}, {OR_, OR}, {XOR_, XOR}, {LSH_, LSH}, {RSH_, RSH}};
        auto it = OPS.find(op); if (it == OPS.end() && op != MAX_ && op != MIN_ && op != LAND_ && op != LOR_) raise(E_TypeError, "operation not supported for object arrays");
        for (int64_t i = 0; i < n; ++i) { V x = *(V*)(p[0] + i * s[0]), y = *(V*)(p[1] + i * s[1]); *(V*)(p[2] + i * s[2]) = it != OPS.end() ? binop(it->second, x, y) : op == MAX_ ? (ge(x, y) ? x : y) : op == MIN_ ? (le(x, y) ? x : y) : op == LAND_ ? (truth(x) ? y : x) : (truth(x) ? x : y); }
        return;
    }
    by_type(dt, [&](auto t) {
        typedef decltype(t) T; constexpr bool fl = FL<T>, bo = std::is_same_v<T, Bool8>;
#define R2(...) run2<T, T>(p, s, n, [](T x, T y) -> T { return (T)(__VA_ARGS__); }); return
#define D2(...) run2<T, T>(p, s, n, [](T x, T y) -> T { return (T)__VA_ARGS__((Wide<T>)x, (Wide<T>)y); }); return
        if constexpr (bo) switch (op) {
            case ADD_: case OR_: case LOR_: case MAX_: case FMAX_: R2(x.x | y.x); case MUL_: case AND_: case LAND_: case MIN_: case FMIN_: R2(x.x & y.x); case XOR_: case LXOR_: R2(x.x != y.x);
        } else {
            typedef std::conditional_t<fl, T, std::conditional_t<std::is_same_v<T, Bool8>, uint8_t, T>> N;
            switch (op) {
                case ADD_: if constexpr (fl) { R2(x + y); } else { typedef std::make_unsigned_t<N> U; R2((U)x + (U)y); }
                case SUB_: if constexpr (fl) { R2(x - y); } else { typedef std::make_unsigned_t<N> U; R2((U)x - (U)y); }
                case MUL_: if constexpr (fl) { R2(x * y); } else { R2((uint64_t)x * (uint64_t)y); }
                case FDIV_: R2(fdivide<T>(x, y)); case MOD_: R2(modulo<T>(x, y));
                case MAX_: if constexpr (fl) { R2(x >= y || x != x ? x : y); } else { R2(x > y ? x : y); } case MIN_: if constexpr (fl) { R2(x <= y || x != x ? x : y); } else { R2(x < y ? x : y); }
                case FMAX_: if constexpr (fl) { R2(x >= y || y != y ? x : y); } else { R2(x > y ? x : y); } case FMIN_: if constexpr (fl) { R2(x <= y || y != y ? x : y); } else { R2(x < y ? x : y); }
                default: break;
            }
            if constexpr (fl) switch (op) {
                case DIV_: R2(x / y); case FMOD_: D2(std::fmod); case ATAN2_: D2(std::atan2); case HYPOT_: D2(std::hypot); case COPYSIGN_: D2(std::copysign); case NEXT_: D2(std::nextafter);
                case POW_: case FPOW_: if (s[1] == 0) { double e = (double)*(const T*)p[1]; if (e == 2) { R2(x * x); } if (e == 1) { R2(x); } if (e == 0.5) { run2<T, T>(p, s, n, [](T x, T) -> T { return (T)std::sqrt((Wide<T>)x); }); return; } if (e == -1) { R2(T(1) / x); } } D2(std::pow);
                case LOGADD_: R2(logadd<T>(x, y, 0.69314718055994530942, std::log1p, std::exp)); case LOGADD2_: R2(logadd<T>(x, y, 1.0, [](double v) { return std::log1p(v) / 0.69314718055994530942; }, std::exp2));
                case HEAVI_: R2(x != x ? x : x == 0 ? y : x < 0 ? T(0) : T(1));
            } else switch (op) {
                case AND_: R2(x & y); case OR_: R2(x | y); case XOR_: R2(x ^ y); case POW_: R2(ipow<T>(x, y)); case GCD_: R2(gcd_<T>(x, y)); case LCM_: { typedef std::make_unsigned_t<N> U; R2(x && y ? (U)(gcd_<T>(x, 0)) / (U)gcd_<T>(x, y) * (U)gcd_<T>(y, 0) : 0); }
                case LSH_: R2((uint64_t)y < sizeof(T) * 8 ? (uint64_t)x << y : 0); case RSH_: R2((uint64_t)y < sizeof(T) * 8 ? x >> y : (x < 0 ? -1 : 0));
                case FMOD_: if constexpr (std::is_signed_v<T>) { R2(y == 0 ? (flags_ |= 1, 0) : y == T(-1) ? 0 : x % y); } else { R2(y == 0 ? (flags_ |= 1, 0) : x % y); }
            }
        }
        raise(E_TypeError, "operation not supported for this dtype");
    });
}
static void cmp_run(int op, int dt, int isz, char** p, const int64_t* s, int64_t n) {
    if (!is_n(dt)) {
        for (int64_t i = 0; i < n; ++i) { V x = load(p[0] + i * s[0], dt, isz), y = load(p[1] + i * s[1], dt, isz); bool r; if (op == LAND_) r = truth(x) && truth(y); else if (op == LOR_) r = truth(x) || truth(y); else if (op == LXOR_) r = truth(x) != truth(y); else r = op == EQ_ ? eq_(x, y) : op == NE_ ? ne_(x, y) : op == LT_ ? lt(x, y) : op == LE_ ? le(x, y) : op == GT_ ? gt(x, y) : ge(x, y); *(p[2] + i * s[2]) = r; }
        return;
    }
    by_type(dt, [&](auto t) {
        typedef decltype(t) T0; typedef std::conditional_t<std::is_same_v<T0, Bool8>, uint8_t, T0> T;
#define C2(...) run2<T, uint8_t>(p, s, n, [](T x, T y) -> uint8_t { return __VA_ARGS__; }); return
        switch (op) { case EQ_: C2(x == y); case NE_: C2(x != y); case LT_: C2(x < y); case LE_: C2(x <= y); case GT_: C2(x > y); case GE_: C2(x >= y); case LAND_: C2(x != 0 && y != 0); case LOR_: C2(x != 0 || y != 0); case LXOR_: C2((x != 0) != (y != 0)); }
    });
}
static bool is_cmp(int op) { return op >= EQ_ && op <= LXOR_; }
// Types of the loop and of the result
static int loop_type(int op, int t) {
    if (t == OB) return OB;
    if (op == DIV_ || op == FPOW_) return is_f(t) && !(op == FPOW_) ? t : F8;
    if (op == ATAN2_ || op == HYPOT_ || op == COPYSIGN_ || op == LOGADD_ || op == LOGADD2_ || op == NEXT_ || op == HEAVI_) return is_f(t) ? t : t == B1 || SIZE[t] == 1 ? F2 : SIZE[t] == 2 ? F4 : F8;
    if (t == B1 && (op == FDIV_ || op == MOD_ || op == POW_ || op == FMOD_ || op == LSH_ || op == RSH_)) return I1;
    return t;
}
static int weak_type(const V& v, int t) {          // type of an operation between a Python number and an array of type t
    if (v.t == FLOAT) return is_f(t) || t == OB ? t : F8; if (v.t == BOOL) return t; return t == B1 ? I8 : t;
}
static const char* BNAME[] = {"add", "subtract", "multiply", "divide", "floor_divide", "remainder", "power", "fmod", "maximum", "minimum", "fmax", "fmin", "bitwise_and", "bitwise_or", "bitwise_xor", "left_shift", "right_shift", "equal", "not_equal", "less", "less_equal", "greater", "greater_equal", "logical_and", "logical_or", "logical_xor", "arctan2", "hypot", "copysign", "logaddexp", "logaddexp2", "nextafter", "heaviside", "gcd", "lcm", "float_power"};
static V str_add(const V& x, const V& y) { Nd &a = nd(x), &b = nd(y); Dims sh = broadcast({&a, &b}); V r = make(sh, a.dt, a.isz + b.isz); Nd& o = nd(r); walk(sh, {a.data, b.data, o.data}, {stretch(a, sh), stretch(b, sh), o.st}, [&](char** p, const int64_t* s, int64_t n) { for (int64_t i = 0; i < n; ++i) store(p[2] + i * s[2], o.dt, o.isz, add(load(p[0] + i * s[0], a.dt, a.isz), load(p[1] + i * s[1], b.dt, b.isz))); }); return r; }
[[noreturn]] static void type_error(const std::string& m) { static int hook = intern("_type_error"); throw PyExc(callv(getattr(array_cls, hook), str(m))); }
static V mask_of(const V& where) { return where.set() && !where.none() ? as_type(arr(where), B1) : V(); }
static Dims with_mask(const Dims& sh, const V& mask, const V& out) {        // the mask takes part in the broadcast
    if (!mask.set()) return sh; Nd t; t.shape = sh; Dims f = broadcast({&t, &nd(mask)});
    if (out.set() && !out.none() && f != sh) raise(E_ValueError, "non-broadcastable output operand with shape " + shape_s(sh) + " doesn't match the broadcast shape " + shape_s(f));
    return f;
}
static V binary(int op, const V& x0, const V& y0, const V& out, const V& where, int want) {
    bool wx = weak(x0), wy = weak(y0); V x = wx && !wy ? V() : arr(x0), y = wy && !wx ? V() : arr(y0); int t;
    if (!x.set()) { t = weak_type(x0, nd(y).dt); } else if (!y.set()) t = weak_type(y0, nd(x).dt); else t = promote(nd(x).dt, nd(y).dt);
    bool text = t == US || t == SS;
    if (is_cmp(op) && !text && t != OB && op <= GE_ && (!x.set() || !y.set())) {     // a Python int outside the range of the type still compares correctly
        const V& w = x.set() ? y0 : x0; if (w.is(K_BIG)) t = OB; else if (w.t == INT && !is_f(t) && t != I8) { static const int64_t LO[] = {0, -128, -32768, INT32_MIN, INT64_MIN, 0, 0, 0, 0}, HI[] = {1, 127, 32767, INT32_MAX, INT64_MAX, 255, 65535, UINT32_MAX, INT64_MAX}; if (w.i < LO[t] || w.i > HI[t]) t = t == U8 ? OB : I8; }
    }
    if (is_cmp(op) && x.set() && y.set() && ((nd(x).dt == U8 && is_i(nd(y).dt)) || (nd(y).dt == U8 && is_i(nd(x).dt)))) t = OB;
    if (is_cmp(op) && text && op <= GE_ && (!x.set() || !y.set() || !(nd(x).dt == nd(y).dt))) { if (op == EQ_ || op == NE_) { Dims s = broadcast({x.set() ? &nd(x) : &nd(y), y.set() ? &nd(y) : &nd(x)}); V r = make(s, B1); if (op == NE_) std::memset(nd(r).data, 1, (size_t)nd(r).size()); return r; } }
    if (text && op == ADD_ && x.set() && y.set() && nd(x).dt == nd(y).dt) return str_add(x, y);
    if (!text && !is_cmp(op) && ((x.set() && (nd(x).dt == US || nd(x).dt == SS)) || (y.set() && (nd(y).dt == US || nd(y).dt == SS)))) text = true;
    int lt_ = is_cmp(op) ? t : want >= 0 ? want : loop_type(op, t);
    if ((text && !is_cmp(op)) || (t == B1 && op == SUB_) || (is_f(t) && (op == AND_ || op == OR_ || op == XOR_ || op == LSH_ || op == RSH_ || op == GCD_ || op == LCM_))) {
        if (t == B1) raise(E_TypeError, "numpy boolean subtract, the `-` operator, is not supported, use the bitwise_xor, the `^` operator, or the logical_xor function instead.");
        if (text) { auto tn = [](const V& v, const V& p) { if (v.set()) return nd(v).dt == US ? "'<U" + std::to_string(nd(v).isz / 4) + "'" : nd(v).dt == SS ? "'S" + std::to_string(nd(v).isz) + "'" : std::string("'") + TNAME[nd(v).dt] + "'"; int d = dt_of(p); return d == US ? "'<U" + std::to_string(std::max(1, text_size(p, US) / 4)) + "'" : std::string("'") + TNAME[d] + "'"; };
            type_error(std::string("ufunc '") + BNAME[op] + "' did not contain a loop with signature matching types (dtype(" + tn(x, x0) + "), dtype(" + tn(y, y0) + ")) -> None"); }
        raise(E_TypeError, std::string("ufunc '") + BNAME[op] + "' not supported for the input types, and the inputs could not be safely coerced to any supported types according to the casting rule ''safe''");
    }
    if (!x.set()) x = build(x0, text ? -1 : lt_); if (!y.set()) y = build(y0, text ? -1 : lt_);
    if (text) { int z = std::max(nd(x).isz, nd(y).isz); x = convert(x, t, z); y = convert(y, t, z); } else { x = as_type(x, lt_); y = as_type(y, lt_); }
    Dims sh = broadcast({&nd(x), &nd(y)}); int rt = is_cmp(op) ? B1 : lt_; V r, mask = mask_of(where); if (!out.set() || out.none()) sh = with_mask(sh, mask, V());
    if (out.set() && !out.none()) {
        Nd& o = nd(out); writable(o); Dims f = broadcast({&nd(x), &nd(y), &o}); if (f != o.shape) raise(E_ValueError, "non-broadcastable output operand with shape " + shape_s(o.shape) + " doesn't match the broadcast shape " + shape_s(f)); sh = with_mask(f, mask, out);
        if (o.dt != rt) { if (is_f(rt) && !is_f(o.dt) && o.dt != OB) type_error(std::string("Cannot cast ufunc '") + BNAME[op] + "' output from dtype('" + TNAME[rt] + "') to dtype('" + TNAME[o.dt] + "') with casting rule 'same_kind'"); if (is_i(rt) && (is_u(o.dt) || o.dt == B1)) type_error(std::string("Cannot cast ufunc '") + BNAME[op] + "' output from dtype('" + TNAME[rt] + "') to dtype('" + TNAME[o.dt] + "') with casting rule 'same_kind'"); }
        bool clash = false; for (auto* q : {&x, &y}) if (overlap(o, nd(*q)) && !(nd(*q).data == o.data && nd(*q).st == o.st && nd(*q).shape == o.shape)) clash = true;
        r = o.dt == rt && !clash && (!where.set() || where.none()) ? out : make(sh, rt);
        if (where.set() && !where.none() && r.o != out.o) { V k = convert(out, rt); r = k; }
    } else r = make(sh, rt);
    Nd &a = nd(x), &b = nd(y), &o = nd(r); int isz = a.isz;
    auto go = [&](char** p, const int64_t* s, int64_t n) { if (is_cmp(op)) cmp_run(op, t, isz, p, s, n); else bin_run(op, lt_, p, s, n); };
    if (!mask.set()) walk(sh, {a.data, b.data, o.data}, {stretch(a, sh), stretch(b, sh), o.st}, go);
    else walk(sh, {a.data, b.data, o.data, nd(mask).data}, {stretch(a, sh), stretch(b, sh), o.st, stretch(nd(mask), sh)}, [&](char** p, const int64_t* s, int64_t n) { for (int64_t i = 0; i < n; ++i) if (p[3][i * s[3]]) { char* q[] = {p[0] + i * s[0], p[1] + i * s[1], p[2] + i * s[2]}; go(q, s, 1); } });
    if (out.set() && !out.none()) { if (r.o != out.o) assign(nd(out), o); return out; }
    return r;
}
// The sine of the C runtime is wrong by a lot for large arguments: Windows has a good one.
namespace um {
#ifdef _WIN32
static void* ucrt(const char* n) { static HMODULE h = LoadLibraryExA("ucrtbase.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32); return h ? (void*)GetProcAddress(h, n) : nullptr; }
#define UM(f) static double f(double x) { static auto p = (double (*)(double))ucrt(#f); return p ? p(x) : std::f(x); } static float f(float x) { return std::fabs(x) < 1000 ? std::f(x) : (float)f((double)x); }
#else
#define UM(f) using std::f;
#endif
UM(sin) UM(cos) UM(tan)
}
enum Un { NEG_, POS_, ABS_, SIGN_, INV_, SQRT_, SQUARE_, CBRT_, EXP_, EXP2_, EXPM1_, LOG_, LOG2_, LOG10_, LOG1P_, SIN_, COS_, TAN_, ASIN_, ACOS_, ATAN_, SINH_, COSH_, TANH_, ASINH_, ACOSH_, ATANH_, FLOOR_, CEIL_, TRUNC_, RINT_, RECIP_, D2R_, R2D_, FABS_, SPACING_, ISNAN_, ISINF_, ISFIN_, SIGNBIT_, LNOT_ };
template <class T, class R, class F> static void run1(char** p, const int64_t* s, int64_t n, F f) {
    if (s[0] == sizeof(T) && s[1] == sizeof(R)) { auto x = (const T*)p[0]; auto o = (R*)p[1]; for (int64_t i = 0; i < n; ++i) o[i] = f(x[i]); return; }
    for (int64_t i = 0; i < n; ++i) *(R*)(p[1] + i * s[1]) = f(*(const T*)(p[0] + i * s[0]));
}
static void un_run(int op, int dt, char** p, const int64_t* s, int64_t n) {
    if (dt == OB) { for (int64_t i = 0; i < n; ++i) { V x = *(V*)(p[0] + i * s[0]); char* o = p[1] + i * s[1]; if (op == LNOT_) { *o = !truth(x); continue; } V r; if (op == NEG_) r = neg(x); else if (op == POS_) r = pos(x); else if (op == ABS_) r = callv(bi("abs"), x); else if (op == INV_) r = invert(x); else if (op == SQUARE_) r = mul(x, x); else raise(E_TypeError, "loop of ufunc does not support argument 0 of type " + to_str(getattr(type_of(x), intern("__name__"))) + " which has no callable method"); *(V*)o = r; } return; }
    by_type(dt, [&](auto t) {
        typedef decltype(t) T; constexpr bool fl = FL<T>, bo = std::is_same_v<T, Bool8>; typedef std::conditional_t<bo, uint8_t, T> N; typedef Wide<N> W;
#define R1(...) run1<N, N>(p, s, n, [](N x) -> N { return (N)(__VA_ARGS__); }); return
// The C library does not always set the processor's flags: look at the results instead.
#define M2(f) run1<N, N>(p, s, n, [op](N x) -> N { W r = f((W)x); if (r != r) flags_ |= x == x ? 8 : 0; else if (std::isinf(r) && std::isfinite((W)x)) flags_ |= op == LOG_ || op == LOG2_ || op == LOG10_ || op == LOG1P_ || op == ATANH_ ? 1 : 2; return (N)r; }); return
#define M1(f) run1<N, N>(p, s, n, [](N x) -> N { return (N)f((W)x); }); return
#define P1(...) run1<N, uint8_t>(p, s, n, [](N x) -> uint8_t { return __VA_ARGS__; }); return
        switch (op) {
            case LNOT_: P1(x == 0); case ISNAN_: if constexpr (fl) { P1(x != x); } else { P1(((void)x, 0)); } case ISINF_: if constexpr (fl) { P1(std::isinf((W)x)); } else { P1(((void)x, 0)); } case ISFIN_: if constexpr (fl) { P1(std::isfinite((W)x)); } else { P1(((void)x, 1)); }
            case SIGNBIT_: if constexpr (fl) { P1(std::signbit((W)x)); } else { P1(x < 0); }
            case NEG_: if constexpr (fl) { R1(-x); } else if constexpr (!bo) { typedef std::make_unsigned_t<N> U; R1(U(0) - (U)x); } else break;
            case POS_: R1(x); case ABS_: if constexpr (fl) { M1(std::fabs); } else if constexpr (std::is_signed_v<N>) { typedef std::make_unsigned_t<N> U; R1(x < 0 ? U(0) - (U)x : (U)x); } else { R1(x); }
            case SIGN_: if constexpr (fl) { R1(x > 0 ? 1 : x < 0 ? -1 : x == 0 ? N(0) : x); } else { R1(x > 0 ? 1 : x < 0 ? -1 : 0); }
            case INV_: if constexpr (bo) { R1(!x); } else if constexpr (!fl) { R1(~x); } else break;
            case SQUARE_: if constexpr (fl) { R1(x * x); } else { R1((uint64_t)x * (uint64_t)x); }
            case RECIP_: if constexpr (fl) { R1(N(1) / x); } else { R1(x == 0 ? (flags_ |= 1, 0) : N(1) / x); }
            case FLOOR_: case CEIL_: case TRUNC_: case RINT_: if constexpr (!fl) { R1(x); } break;
        }
        if constexpr (fl) switch (op) {
            case SQRT_: { bool bad = false; for (int64_t i = 0; i < n; ++i) bad |= *(const N*)(p[0] + i * s[0]) < 0; if (bad) flags_ |= 8; M1(std::sqrt); } case CBRT_: M2(std::cbrt); case EXP_: M2(std::exp); case EXP2_: M2(std::exp2); case EXPM1_: M2(std::expm1); case LOG_: M2(std::log); case LOG2_: M2(std::log2); case LOG10_: M2(std::log10); case LOG1P_: M2(std::log1p);
            case SIN_: M2(um::sin); case COS_: M2(um::cos); case TAN_: M2(um::tan); case ASIN_: M2(std::asin); case ACOS_: M2(std::acos); case ATAN_: M2(std::atan); case SINH_: M2(std::sinh); case COSH_: M2(std::cosh); case TANH_: M2(std::tanh); case ASINH_: M2(std::asinh); case ACOSH_: M2(std::acosh); case ATANH_: M2(std::atanh);
            case FLOOR_: M1(std::floor); case CEIL_: M1(std::ceil); case TRUNC_: M1(std::trunc); case RINT_: M1(std::nearbyint); case FABS_: M1(std::fabs);
            case D2R_: R1((W)x * (W)(3.14159265358979323846 / 180.0)); case R2D_: R1((W)x * (W)(180.0 / 3.14159265358979323846)); case SPACING_: R1(std::nextafter((W)x, x < 0 ? -(W)INFINITY : (W)INFINITY) - (W)x);
        }
        raise(E_TypeError, "ufunc not supported for the input types");
    });
}
static V unary(int op, const V& x0, const V& out, const V& where, int want) {
    V x = arr(x0); int t = nd(x).dt; if (t == US || t == SS) raise(E_TypeError, "ufunc did not contain a loop with signature matching types"); bool pred = op >= ISNAN_;
    if (t == B1 && op == NEG_) raise(E_TypeError, "The numpy boolean negative, the `-` operator, is not supported, use the `~` operator or the logical_not function instead.");
    if (is_f(t) && op == INV_) raise(E_TypeError, "ufunc 'invert' not supported for the input types, and the inputs could not be safely coerced to any supported types according to the casting rule ''safe''");
    bool fonly = (op >= SQRT_ && op <= ATANH_ && op != SQUARE_) || (op >= D2R_ && op <= SPACING_) || (op == RINT_ && t != OB); int lt_ = t;
    if (want >= 0 && !pred) lt_ = want; else if (t == OB) lt_ = OB; else if (fonly && !is_f(t)) lt_ = op == FABS_ ? F8 : SIZE[t] == 1 ? F2 : SIZE[t] == 2 ? F4 : F8; else if (t == B1 && (op == SQUARE_ || op == RECIP_ || op == SIGN_)) lt_ = I1;
    x = as_type(x, lt_); int rt = pred ? B1 : lt_; bool has = out.set() && !out.none(); if (has) { writable(nd(out)); if (!can_stretch(nd(x).shape, nd(out).shape)) raise(E_ValueError, "non-broadcastable output operand with shape " + shape_s(nd(out).shape) + " doesn't match the broadcast shape " + shape_s(nd(x).shape)); }
    V mask = mask_of(where); Dims sh = with_mask(has ? nd(out).shape : nd(x).shape, mask, has ? out : V());
    V r = has && nd(out).dt == rt && !overlap(nd(out), nd(x)) ? out : make(sh, rt); Nd &a = nd(x), &o = nd(r);
    if (mask.set() && has && r.o != out.o) assign(o, nd(out));
    if (!mask.set()) walk(o.shape, {a.data, o.data}, {stretch(a, o.shape), o.st}, [&](char** p, const int64_t* s, int64_t n) { un_run(op, lt_, p, s, n); });
    else walk(o.shape, {a.data, o.data, nd(mask).data}, {stretch(a, o.shape), o.st, stretch(nd(mask), o.shape)}, [&](char** p, const int64_t* s, int64_t n) { for (int64_t i = 0; i < n; ++i) if (p[2][i * s[2]]) { char* q[] = {p[0] + i * s[0], p[1] + i * s[1]}; un_run(op, lt_, q, s, 1); } });
    if (has) { if (r.o != out.o) assign(nd(out), o); return out; } return r;
}

// ---- reductions ----
template <class T> static T pairwise(const char* p, int64_t s, int64_t n) {       // same grouping as numpy, for the same rounding
    typedef Wide<T> W; auto at = [&](int64_t i) { return (W)*(const T*)(p + i * s); };
    if (n < 8) { W r = -0.0; for (int64_t i = 0; i < n; ++i) r += at(i); return (T)r; }
    if (n <= 128) { W r[8]; for (int k = 0; k < 8; ++k) r[k] = at(k); int64_t i = 8; for (; i < n - n % 8; i += 8) for (int k = 0; k < 8; ++k) r[k] += at(i + k); W q = ((r[0] + r[1]) + (r[2] + r[3])) + ((r[4] + r[5]) + (r[6] + r[7])); for (; i < n; ++i) q += at(i); return (T)q; }
    int64_t m = n / 2; m -= m % 8; return (T)((W)pairwise<T>(p, s, m) + (W)pairwise<T>(p + m * s, s, n - m));
}
static int norm_axis(int64_t x, int n) { if (x < -n || x >= n) { static V cls; V e = callv(bi("IndexError"), str("axis " + std::to_string(x) + " is out of bounds for array of dimension " + std::to_string(n))); V mk = getattr(array_cls, intern("_axis_error")); throw PyExc(callv(mk, V::Int(x), V::Int(n))); } return (int)(x < 0 ? x + n : x); }
static std::vector<bool> axes_of(const V& axis, int n) { std::vector<bool> r(n, axis.none()); if (!axis.none()) for (auto x : dims_of(axis)) { int k = norm_axis(x, n); if (r[k]) raise(E_ValueError, "duplicate value in 'axis'"); r[k] = true; } return r; }
static V reduce(int op, const V& x0, const V& axis, int want, bool keep, const V& initial, const V& where) {
    V x = arr(x0); int t = nd(x).dt; bool pred = op == LAND_ || op == LOR_;
    if (want >= 0) t = want; else if (pred && t != OB) t = B1; else if ((op == ADD_ || op == MUL_) && t < I8) t = I8; else if ((op == ADD_ || op == MUL_) && (t == U1 || t == U2 || t == U4)) t = U8;
    if ((t == US || t == SS) && op != MAX_ && op != MIN_) raise(E_TypeError, "the resolved dtypes are not compatible with " + std::string(BNAME[op]) + ".reduce");
    if (pred && t == B1 && nd(x).dt != B1) { x = binary(NE_, x, is_n(nd(x).dt) ? V::Int(0) : str(""), V(), V(), -1); } else if (nd(x).dt != t) x = convert(x, t);
    Nd& a = nd(x); auto red = axes_of(axis, a.nd()); Dims rs, ks, os; int64_t cnt = 1;
    for (int i = 0; i < a.nd(); ++i) { if (red[i]) { cnt *= a.shape[i]; ks.push_back(1); if (keep) rs.push_back(1); } else { ks.push_back(a.shape[i]); rs.push_back(a.shape[i]); } }
    V r = make(rs, t, a.isz); Nd& o = nd(r); { Dims c = cstrides(ks, a.isz); for (int i = 0; i < a.nd(); ++i) os.push_back(red[i] ? 0 : c[i]); }
    bool noid = op == MAX_ || op == MIN_ || op == FMAX_ || op == FMIN_; bool has = initial.set() && !initial.none(); V mask = mask_of(where); if (mask.set() && !can_stretch(nd(mask).shape, a.shape)) { if (with_mask(a.shape, mask, V()) != a.shape) raise(E_ValueError, "non-broadcastable operand with shape " + shape_s(a.shape) + " doesn't match the broadcast shape " + shape_s(with_mask(a.shape, mask, V()))); }
    if (noid && !has) { if (!cnt && o.size()) raise(E_ValueError, std::string("zero-size array to reduction operation ") + BNAME[op] + " which has no identity"); if (mask.set()) raise(E_ValueError, std::string("reduction operation '") + BNAME[op] + "' does not have an identity, so to use a where mask one has to specify 'initial'"); }
    if (noid && !has) { if (a.size()) walk(ks, {a.data, o.data}, {a.st, os}, [&](char** p, const int64_t* s, int64_t n) { for (int64_t i = 0; i < n; ++i) { if (t == OB) *(V*)(p[1] + i * s[1]) = *(V*)(p[0] + i * s[0]); else std::memcpy(p[1] + i * s[1], p[0] + i * s[0], a.isz); } }); }
    else { V id = has ? initial : op == MUL_ || op == LAND_ || op == AND_ ? V::Int(op == AND_ ? -1 : 1) : V::Int(0); if (op == AND_ && !has && is_u(t)) id = pos(build(V::Int(0), t).set() ? load(nd(unary(INV_, build(V::Int(0), t), V(), V(), -1)).data, t, a.isz) : id); if (t == B1) id = V::Bool(truth(id)); V z = build(id, t, a.isz); Nd tmp; tmp.dt = t; tmp.isz = a.isz; tmp.data = nd(z).data; tmp.shape = o.shape; tmp.st = Dims(o.shape.size(), 0); assign(o, tmp); }
    std::vector<int> ord(a.nd()); std::iota(ord.begin(), ord.end(), 0); std::stable_sort(ord.begin(), ord.end(), [&](int i, int j) { return std::abs(a.st[i]) > std::abs(a.st[j]); });
    Dims sh, s0, s1, sm; Dims ms = mask.set() ? stretch(nd(mask), a.shape) : Dims(a.nd(), 0); for (int i : ord) { sh.push_back(a.shape[i]); s0.push_back(a.st[i]); s1.push_back(os[i]); sm.push_back(ms[i]); }
    if (mask.set()) { walk(sh, {a.data, o.data, nd(mask).data}, {s0, s1, sm}, [&](char** p, const int64_t* s, int64_t n) { for (int64_t i = 0; i < n; ++i) if (p[2][i * s[2]]) { char* q[] = {p[1] + i * s[1], p[0] + i * s[0], p[1] + i * s[1]}; int64_t z[] = {0, 0, 0}; bin_run(op, t, q, z, 1); } }); return r; }
    if (t == US || t == SS) { walk(sh, {a.data, o.data}, {s0, s1}, [&](char** p, const int64_t* s, int64_t n) { for (int64_t i = 0; i < n; ++i) { char *q = p[0] + i * s[0], *w = p[1] + i * s[1]; V m = load(q, t, a.isz), c = load(w, t, a.isz); if ((op == MAX_ ? gt(m, c) : lt(m, c))) std::memcpy(w, q, a.isz); } }); return r; }
    walk(sh, {a.data, o.data}, {s0, s1}, [&](char** p, const int64_t* s, int64_t n) {
        if (s[1] == 0 && n > 1 && t != OB) by_type(t, [&](auto z) {
            typedef decltype(z) T; T& out = *(T*)p[1]; auto at = [&](int64_t i) { return *(const T*)(p[0] + i * s[0]); };
            if constexpr (FL<T>) { if (op == ADD_) { out = (T)(out + pairwise<T>(p[0], s[0], n)); return; } }
            else if constexpr (!std::is_same_v<T, Bool8>) { if (op == ADD_) { std::make_unsigned_t<T> q = out; if (s[0] == sizeof(T)) { auto x = (const T*)p[0]; for (int64_t i = 0; i < n; ++i) q += x[i]; } else for (int64_t i = 0; i < n; ++i) q += at(i); out = q; return; } }
            if (op == MAX_) { T m = out; for (int64_t i = 0; i < n; ++i) { T x = at(i); if constexpr (FL<T>) { if (!(m >= x) && m == m) m = x; } else if (x > m) m = x; } out = m; return; }
            if (op == MIN_) { T m = out; for (int64_t i = 0; i < n; ++i) { T x = at(i); if constexpr (FL<T>) { if (!(m <= x) && m == m) m = x; } else if (x < m) m = x; } out = m; return; }
            for (int64_t i = 0; i < n; ++i) { char* q[] = {p[1], p[0] + i * s[0], p[1]}; int64_t k[] = {0, 0, 0}; bin_run(op, t, q, k, 1); if (op == LAND_ && !*p[1]) break; if (op == LOR_ && *p[1]) break; }
        });
        else if (s[1] == 0) for (int64_t i = 0; i < n; ++i) { char* q[] = {p[1], p[0] + i * s[0], p[1]}; int64_t k[] = {0, 0, 0}; bin_run(op, t, q, k, 1); }
        else { char* q[] = {p[1], p[0], p[1]}; int64_t k[] = {s[1], s[0], s[1]}; bin_run(op, t, q, k, n); } });
    return r;
}
static V accumulate(int op, const V& x0, int64_t axis, int want) {
    V x = arr(x0); int t = nd(x).dt; if (want >= 0) t = want; else if ((op == ADD_ || op == MUL_) && t < I8) t = I8; else if ((op == ADD_ || op == MUL_) && is_u(t)) t = U8; x = as_type(x, t); Nd& a = nd(x); int k = norm_axis(axis, a.nd());
    V r = convert(x, t); Nd& o = nd(r); if (!o.size()) return r; Dims sh = o.shape; int64_t n = sh[k], st = o.st[k]; sh[k] = 1;
    walk(sh, {o.data}, {o.st}, [&](char** p, const int64_t* s, int64_t m) { for (int64_t j = 0; j < m; ++j) { char* b = p[0] + j * s[0]; char* q[] = {b, b + st, b + st}; int64_t z[] = {st, st, st}; if (t == F8 && op == ADD_) { double c = *(double*)b; for (int64_t i = 1; i < n; ++i) *(double*)(b + i * st) = c += *(double*)(b + i * st); } else for (int64_t i = 1; i < n; ++i) { char* w[] = {b + (i - 1) * st, b + i * st, b + i * st}; int64_t y[] = {0, 0, 0}; bin_run(op, t, w, y, 1); } (void)q; (void)z; } });
    return r;
}
template <class T> static bool less_nan(const T& a, const T& b) { if constexpr (FL<T>) return a < b || (b != b && a == a); else return a < b; }
// f(line pointer, stride, length, output pointer) for every line along an axis
template <class F> static void lines(const Nd& a, int k, const Nd& o, F f) { Dims sh = a.shape; int64_t n = sh[k]; sh[k] = 1; walk(sh, {a.data, o.data}, {a.st, o.st}, [&](char** p, const int64_t* s, int64_t m) { for (int64_t j = 0; j < m; ++j) f(p[0] + j * s[0], a.st[k], n, p[1] + j * s[1]); }); }
template <class F> static void line_sorted(const Nd& a, F f) { by_type(a.dt, f); }
static V argminmax(const V& x, int64_t axis, bool mx) {
    Nd& a = nd(x); int k = norm_axis(axis, a.nd()); if (!a.shape[k]) raise(E_ValueError, std::string("attempt to get ") + (mx ? "argmax" : "argmin") + " of an empty sequence"); Dims s = a.shape; s[k] = 1; V r = make(s, I8);
    if (!is_n(a.dt)) { lines(a, k, nd(r), [&](char* p, int64_t st, int64_t n, char* o) { int64_t b = 0; for (int64_t i = 1; i < n; ++i) { V u = load(p + i * st, a.dt, a.isz), w = load(p + b * st, a.dt, a.isz); if ((mx ? gt(u, w) : lt(u, w))) b = i; } *(int64_t*)o = b; }); return r; }
    by_type(a.dt, [&](auto z) { typedef decltype(z) T; lines(a, k, nd(r), [&](char* p, int64_t st, int64_t n, char* o) { int64_t b = 0; T m = *(T*)p; for (int64_t i = 1; i < n; ++i) { T x = *(T*)(p + i * st); if constexpr (FL<T>) { if (m != m) break; if (mx ? !(x <= m) : !(x >= m)) { m = x; b = i; } } else if (mx ? x > m : x < m) { m = x; b = i; } } *(int64_t*)o = b; }); }); return r;
}
static V sort_(const V& x, int64_t axis, bool arg) {
    Nd& a = nd(x); int k = norm_axis(axis, a.nd()); V r = arg ? make(a.shape, I8) : convert(x, a.dt, a.isz); Nd& o = nd(r); int64_t ost = o.st[k]; if (!a.size()) return r;
    if (!is_n(a.dt)) { lines(a, k, o, [&](char* p, int64_t st, int64_t n, char* q) { std::vector<V> v(n); for (int64_t i = 0; i < n; ++i) v[i] = load(p + i * st, a.dt, a.isz); std::vector<int64_t> ix(n); std::iota(ix.begin(), ix.end(), 0); std::stable_sort(ix.begin(), ix.end(), [&](int64_t i, int64_t j) { return lt(v[i], v[j]); }); for (int64_t i = 0; i < n; ++i) if (arg) *(int64_t*)(q + i * ost) = ix[i]; else store(q + i * ost, a.dt, a.isz, v[ix[i]]); }); return r; }
    by_type(a.dt, [&](auto z) { typedef decltype(z) T; std::vector<T> v(a.shape[k]); std::vector<int64_t> ix(arg ? a.shape[k] : 0); lines(a, k, o, [&](char* p, int64_t st, int64_t n, char* q) {
        for (int64_t i = 0; i < n; ++i) v[i] = *(T*)(p + i * st); if (!arg) { std::sort(v.begin(), v.end(), less_nan<T>); for (int64_t i = 0; i < n; ++i) *(T*)(q + i * ost) = v[i]; return; }
        std::iota(ix.begin(), ix.end(), 0); std::stable_sort(ix.begin(), ix.end(), [&](int64_t i, int64_t j) { return less_nan<T>(v[i], v[j]); }); for (int64_t i = 0; i < n; ++i) *(int64_t*)(q + i * ost) = ix[i]; }); });
    return r;
}
static V search(const V& x, const V& v0, bool right) { int t = promote(nd(x).dt, nd(v0).dt); V h = convert(x, t), v = convert(v0, t); Nd &a = nd(h), &b = nd(v); V r = make(b.shape, I8); auto o = (int64_t*)nd(r).data; by_type(t, [&](auto z) { typedef decltype(z) T; auto p = (T*)a.data; auto q = (T*)b.data; int64_t n = a.size(); for (int64_t i = 0, m = b.size(); i < m; ++i) o[i] = right ? std::upper_bound(p, p + n, q[i], less_nan<T>) - p : std::lower_bound(p, p + n, q[i], less_nan<T>) - p; }); return r; }

// ---- products of matrices ----
template <class T> static void gemm(int64_t n, int64_t m, int64_t k, const T* a, const T* b, T* c) {      // c[n,k] += a[n,m] b[m,k], contiguous
    const int64_t B = 64; for (int64_t jj = 0; jj < m; jj += B * 4) for (int64_t i = 0; i < n; ++i) { T* __restrict o = c + i * k; for (int64_t j = jj, e = std::min(m, jj + B * 4); j < e; ++j) { T x = a[i * m + j]; const T* __restrict q = b + j * k; for (int64_t l = 0; l < k; ++l) o[l] += x * q[l]; } }
}
static V matmul(const V& x0, const V& y0) {
    V x = arr(x0), y = arr(y0); if (!nd(x).nd() || !nd(y).nd()) raise(E_ValueError, "matmul: Input operand " + std::string(nd(x).nd() ? "1" : "0") + " does not have enough dimensions (has 0, gufunc core with signature (n?,k),(k,m?)->(n?,m?) requires 1)");
    int t = promote(nd(x).dt, nd(y).dt); x = contig(nd(x)) && nd(x).dt == t ? x : convert(x, t); y = contig(nd(y)) && nd(y).dt == t ? y : convert(y, t); Dims a = nd(x).shape, b = nd(y).shape; bool v1 = a.size() == 1, v2 = b.size() == 1; if (v1) a.insert(a.begin(), 1); if (v2) b.push_back(1);
    int64_t n = a[a.size() - 2], m = a.back(), k = b.back(); if (m != b[b.size() - 2]) raise(E_ValueError, "matmul: Input operand 1 has a mismatch in its core dimension 0, with gufunc signature (n?,k),(k,m?)->(n?,m?) (size " + std::to_string(b[b.size() - 2]) + " is different from " + std::to_string(m) + ")");
    Nd p, q; p.shape.assign(a.begin(), a.end() - 2); q.shape.assign(b.begin(), b.end() - 2); p.isz = q.isz = nd(x).isz; Dims z = broadcast({&p, &q}); p.st = cstrides(p.shape, (int)(1)); q.st = cstrides(q.shape, 1); Dims rs = z; rs.push_back(n); rs.push_back(k); V r = make(rs, t); Nd& o = nd(r); int64_t cells = count(z), isz = o.isz; Dims ps = stretch(p, z), qs = stretch(q, z);
    for (int64_t c = 0; c < cells; ++c) {
        int64_t i = 0, j = 0, w = c; for (int d = (int)z.size(); d--;) { int64_t at = w % z[d]; w /= z[d]; i += at * ps[d]; j += at * qs[d]; }
        char *pa = nd(x).data + i * n * m * isz, *pb = nd(y).data + j * m * k * isz, *pc = o.data + c * n * k * isz;
        if (t == OB) { for (int64_t u = 0; u < n; ++u) for (int64_t l = 0; l < k; ++l) { V s = V::Int(0); for (int64_t h = 0; h < m; ++h) { V e = mul(((V*)pa)[u * m + h], ((V*)pb)[h * k + l]); s = h ? add(s, e) : e; } ((V*)pc)[u * k + l] = s; } }
        else by_type(t, [&](auto e) { typedef decltype(e) T; if constexpr (std::is_same_v<T, Bool8>) { for (int64_t u = 0; u < n; ++u) for (int64_t l = 0; l < k; ++l) for (int64_t h = 0; h < m; ++h) if (pa[u * m + h] && pb[h * k + l]) { pc[u * k + l] = 1; break; } } else gemm<T>(n, m, k, (T*)pa, (T*)pb, (T*)pc); });
    }
    Dims fs = z; if (!v1) fs.push_back(n); if (!v2) fs.push_back(k); if (fs != rs) { nd(r).shape = fs; nd(r).st = cstrides(fs, o.isz); } return r;
}

// ---- indexing ----
static V reshape(const V& x, Dims s) {
    Nd& a = nd(x); int64_t n = a.size(), k = 1, hole = -1; Dims ask = s; for (size_t i = 0; i < s.size(); ++i) if (s[i] < 0) { if (hole >= 0) raise(E_ValueError, "can only specify one unknown dimension"); hole = (int64_t)i; } else if (k && s[i] && k > INT64_MAX / s[i]) k = INT64_MAX; else k *= s[i];
    for (auto x : s) if (!x) k = 0;
    few_dims(s.size());
    if (hole >= 0) { if (!k || n % k) raise(E_ValueError, "cannot reshape array of size " + std::to_string(n) + " into shape " + shape_s(ask)); s[hole] = n / k; } else if (k != n) raise(E_ValueError, "cannot reshape array of size " + std::to_string(n) + " into shape " + shape_s(ask));
    if (contig(a)) return view_of(x, a.data, s, cstrides(s, a.isz));
    Dims os, ot; for (int i = 0; i < a.nd(); ++i) if (a.shape[i] != 1) { os.push_back(a.shape[i]); ot.push_back(a.st[i]); }       // a view is possible when the strides allow it
    Dims ns(s.size()); size_t oi = 0, ni = 0; bool ok = n > 0;
    while (ok && ni < s.size() && oi < os.size()) { size_t oj = oi + 1, nj = ni + 1; int64_t np = s[ni], op = os[oi]; while (np != op) if (np < op) np *= s[nj++]; else op *= os[oj++]; for (size_t q = oi; q + 1 < oj; ++q) if (ot[q] != os[q + 1] * ot[q + 1]) ok = false; if (!ok) break; ns[nj - 1] = ot[oj - 1]; for (size_t q = nj - 1; q > ni; --q) ns[q - 1] = ns[q] * s[q]; ni = nj; oi = oj; }
    if (ok) { for (; ni < s.size(); ++ni) ns[ni] = a.isz; return view_of(x, a.data, s, ns); }
    V c = convert(x, a.dt, a.isz); nd(c).shape = s; nd(c).st = cstrides(s, a.isz); return c;
}
struct Sel { V view; std::vector<std::pair<int, V>> adv; bool split = false; };       // adv: axis of `view` -> int64 index array
static std::vector<V> nonzero(const V& x) {
    Nd& a = nd(x); int d = a.nd(); V m = a.dt == B1 ? x : a.dt == US || a.dt == SS ? binary(NE_, x, str(""), V(), V(), -1) : unary(LNOT_, unary(LNOT_, x, V(), V(), -1), V(), V(), -1); m = contig(nd(m)) ? m : convert(m, B1); auto p = nd(m).data; int64_t n = nd(m).size(), c = 0; for (int64_t i = 0; i < n; ++i) c += p[i] != 0;
    std::vector<V> r; std::vector<int64_t*> o; for (int k = 0; k < std::max(d, 1); ++k) { r.push_back(make({c}, I8)); o.push_back((int64_t*)nd(r[k]).data); } int64_t j = 0; for (int64_t i = 0; i < n; ++i) if (p[i]) { int64_t w = i; for (int k = d; k--;) { o[k][j] = w % a.shape[k]; w /= a.shape[k]; } ++j; } return r;
}
static Sel select(const V& x, const V& key) {
    Nd& a = nd(x); std::vector<V> ks = key.is(K_TUPLE) ? key.as<TupleObj>()->v : std::vector<V>{key}; int used = 0, dots = 0;
    for (auto& k : ks) {
        if (k.none()) continue; if (k.t == OBJ && k.o == EllipsisV.o) { if (dots++) raise(E_IndexError, "an index can only have a single ellipsis ('...')"); continue; }
        if (k.is(K_LIST) || k.is(K_TUPLE)) { V b = build(k); k = nd(b).size() ? b : convert(b, I8); } else if (k.t == BOOL) k = build(k); else if (int s = scalar_dt(k); s >= 0 && s < OB && !is_f(s)) k = s == B1 ? build(k) : V::Int(integer(k.as<InstObj>()->payload));
        if (Nd* n = sub_nd(k)) { if (n->dt == B1) { used += n->nd(); continue; } if (n->dt == OB || is_f(n->dt) || n->dt == US || n->dt == SS) raise(E_IndexError, "arrays used as indices must be of integer (or boolean) type"); if (!n->nd()) k = V::Int(integer(load(n->data, n->dt, n->isz))); }
        else if (!k.is(K_SLICE) && k.t != INT) { V r; static int ix = intern("__index__"); if (k.is(K_INST) && try_getattr(k, ix, r)) k = V::Int(integer(callv(r))); else raise(E_IndexError, "only integers, slices (`:`), ellipsis (`...`), numpy.newaxis (`None`) and integer or boolean arrays are valid indices"); }
        ++used;
    }
    if (used > a.nd()) raise(E_IndexError, "too many indices for array: array is " + std::to_string(a.nd()) + "-dimensional, but " + std::to_string(used) + " were indexed"); if (!dots) ks.push_back(EllipsisV);
    bool fancy = false; for (auto& k : ks) fancy |= sub_nd(k) != nullptr;
    Dims sh, st; char* p = a.data; int d = 0; Sel r; int state = 0;        // state: 0 before, 1 inside, 2 after the group of index arrays
    auto advanced = [&](const V& ix) { r.adv.push_back({(int)sh.size(), ix}); if (state == 2) r.split = true; state = 1; sh.push_back(a.shape[d]); st.push_back(a.st[d]); ++d; };
    for (auto& k : ks) {
        if (k.none()) { sh.push_back(1); st.push_back(0); if (state == 1) state = 2; continue; }
        if (k.t == OBJ && k.o == EllipsisV.o) { for (int n = a.nd() - used; n > 0; --n) { sh.push_back(a.shape[d]); st.push_back(a.st[d]); ++d; } if (state == 1) state = 2; continue; }
        if (k.is(K_SLICE)) { auto s = k.as<SliceObj>(); int64_t n = a.shape[d], step = s->s.none() ? 1 : integer(plain(s->s)); if (!step) raise(E_ValueError, "slice step cannot be zero"); auto lim = [&](const V& v, int64_t def) { if (v.none()) return def; int64_t i = integer(plain(v)); if (i < 0) i += n; return step > 0 ? std::clamp<int64_t>(i, 0, n) : std::clamp<int64_t>(i, -1, n - 1); }; int64_t b = lim(s->a, step > 0 ? 0 : n - 1), e = lim(s->b, step > 0 ? n : -1); int64_t c = step > 0 ? (e > b ? (e - b - 1) / step + 1 : 0) : (e < b ? (b - e - 1) / -step + 1 : 0); if (c) p += b * a.st[d]; sh.push_back(c); st.push_back(a.st[d] * step); ++d; if (state == 1) state = 2; continue; }
        if (k.t == INT) { int64_t i = k.i, n = a.shape[d]; if (i < -n || i >= n) raise(E_IndexError, "index " + std::to_string(i) + " is out of bounds for axis " + std::to_string(d) + " with size " + std::to_string(n)); if (i < 0) i += n; if (fancy) { V z = make({}, I8); *(int64_t*)nd(z).data = i; advanced(z); } else { p += i * a.st[d]; ++d; } continue; }
        Nd& n = nd(k); if (n.dt == B1) { if (!n.nd()) { r.adv.push_back({-1, k}); V ix = make({*n.data ? 1 : 0}, I8); r.adv.back() = {(int)sh.size(), ix}; sh.push_back(1); st.push_back(0); if (state == 2) r.split = true; state = 1; continue; } for (int q = 0; q < n.nd(); ++q) if (n.shape[q] != a.shape[d + q]) raise(E_IndexError, "boolean index did not match indexed array along axis " + std::to_string(d + q) + "; size of axis is " + std::to_string(a.shape[d + q]) + " but size of corresponding boolean axis is " + std::to_string(n.shape[q])); for (auto& z : nonzero(k)) advanced(z); }
        else { V z = convert(k, I8); auto q = (int64_t*)nd(z).data; int64_t m = a.shape[d]; for (int64_t i = 0, c = nd(z).size(); i < c; ++i) { if (q[i] < -m || q[i] >= m) raise(E_IndexError, "index " + std::to_string(q[i]) + " is out of bounds for axis " + std::to_string(d) + " with size " + std::to_string(m)); if (q[i] < 0) q[i] += m; } advanced(z); }
    }
    r.view = view_of(x, p, sh, st); return r;
}
// Visits the blocks chosen by index arrays: f(source pointer, target pointer). `t` has the shape of the result.
struct Plan { Dims result, rest_sh, rest_st, idx; int at; std::vector<int64_t> off; };
static Plan plan(const Sel& s) {
    Nd& v = nd(s.view); std::vector<const Nd*> in; for (auto& x : s.adv) in.push_back(&nd(x.second)); Plan p;
    try { p.idx = broadcast(in); } catch (PyExc&) { std::string m = "shape mismatch: indexing arrays could not be broadcast together with shapes "; for (auto n : in) m += shape_s(n->shape) + " "; raise(E_IndexError, m); }
    std::vector<bool> adv(v.nd()); for (auto& x : s.adv) adv[x.first] = true; int before = 0; for (int i = 0; i < v.nd(); ++i) if (!adv[i]) { p.rest_sh.push_back(v.shape[i]); p.rest_st.push_back(v.st[i]); if (i < s.adv[0].first) ++before; } p.at = s.split ? 0 : before;
    p.result.assign(p.rest_sh.begin(), p.rest_sh.begin() + p.at); p.result.insert(p.result.end(), p.idx.begin(), p.idx.end()); p.result.insert(p.result.end(), p.rest_sh.begin() + p.at, p.rest_sh.end());
    p.off.assign((size_t)count(p.idx), 0); for (auto& x : s.adv) { Nd& n = nd(x.second); int64_t st = v.st[x.first]; size_t c = 0; Dims one = cstrides(p.idx, 1); (void)one; Dims sn = stretch(n, p.idx); if (p.off.empty()) continue; walk(p.idx, {n.data}, {sn}, [&](char** q, const int64_t* z, int64_t m) { for (int64_t i = 0; i < m; ++i) p.off[c++] += *(int64_t*)(q[0] + i * z[0]) * st; }); }
    return p;
}
static void blocks(const Sel& s, const Plan& p, Nd& t, bool put) {
    Nd& v = nd(s.view); int ni = (int)p.idx.size(); Dims rs(t.st.begin(), t.st.begin() + p.at); rs.insert(rs.end(), t.st.begin() + p.at + ni, t.st.end()); Dims is(t.st.begin() + p.at, t.st.begin() + p.at + ni);
    int64_t cells = (int64_t)p.off.size(); if (p.rest_sh.empty() && t.dt != OB && ni == 1 && t.isz == 8) { for (int64_t c = 0; c < cells; ++c) { int64_t *q = (int64_t*)(v.data + p.off[c]), *w = (int64_t*)(t.data + c * is[0]); if (put) *q = *w; else *w = *q; } return; }
    Dims at(ni, 0); char* w = t.data; Nd x, y; x.dt = y.dt = t.dt; x.isz = y.isz = t.isz; x.shape = y.shape = p.rest_sh; x.st = p.rest_st; y.st = rs;
    for (int64_t c = 0; c < cells; ++c) { x.data = v.data + p.off[c]; y.data = w; if (p.rest_sh.empty() && t.dt != OB) std::memcpy(put ? x.data : y.data, put ? y.data : x.data, t.isz); else if (put) assign(x, y); else assign(y, x); for (int d = ni; d--;) { if (++at[d] < p.idx[d]) { w += is[d]; break; } w -= is[d] * (p.idx[d] - 1); at[d] = 0; } }
}
static V nd_get(const Args& a) {
    const V &x = a[0], &k = a[1]; Nd& n = nd(x);
    if (k.t == INT && n.nd() == 1) { int64_t i = k.i, m = n.shape[0]; if (i < 0) i += m; if (i >= 0 && i < m) return item(n, n.data + i * n.st[0]); }
    if (k.is(K_TUPLE) && (int)k.as<TupleObj>()->v.size() == n.nd()) { auto& t = k.as<TupleObj>()->v; char* p = n.data; size_t d = 0; for (; d < t.size(); ++d) { if (t[d].t != INT) break; int64_t i = t[d].i; if (i < 0) i += n.shape[d]; if (i < 0 || i >= n.shape[d]) break; p += i * n.st[d]; } if (d == t.size() && d) return item(n, p); }
    Sel s = select(x, k); if (s.adv.empty()) { bool dots = k.t == OBJ && k.o == EllipsisV.o; if (k.is(K_TUPLE)) for (auto& e : k.as<TupleObj>()->v) dots |= e.t == OBJ && e.o == EllipsisV.o; return dots ? s.view : unbox(s.view); }
    Plan p = plan(s); V r = make(p.result, n.dt, n.isz); if (nd(r).size()) blocks(s, p, nd(r), false); return r;
}
static V nd_set(const Args& a) {
    const V &x = a[0], &k = a[1]; Nd& n = nd(x); writable(n);
    if (k.t == INT && n.nd() == 1) { int64_t i = k.i, m = n.shape[0]; if (i < 0) i += m; if (i >= 0 && i < m) { store(n.data + i * n.st[0], n.dt, n.isz, a[2]); return V::Nil(); } }
    if (k.is(K_TUPLE) && (int)k.as<TupleObj>()->v.size() == n.nd() && n.dt != OB) { auto& t = k.as<TupleObj>()->v; char* p = n.data; size_t d = 0; for (; d < t.size(); ++d) { if (t[d].t != INT) break; int64_t i = t[d].i; if (i < 0) i += n.shape[d]; if (i < 0 || i >= n.shape[d]) break; p += i * n.st[d]; } if (d == t.size() && d) { store(p, n.dt, n.isz, a[2]); return V::Nil(); } }
    Sel s = select(x, k); if (s.adv.empty()) { if (!nd(s.view).nd() && !sub_nd(a[2])) store(nd(s.view).data, n.dt, n.isz, a[2]); else put_value(s.view, a[2]); return V::Nil(); }
    Plan p = plan(s); V t = make(p.result, n.dt, n.isz); if (!nd(t).size()) return V::Nil();
    try { put_value(t, a[2]); } catch (PyExc& e) { V v = arr(a[2]); if (!can_stretch(nd(v).shape, p.result)) { if (k.is(K_INST) && nd(arr(k)).dt == B1 && nd(v).nd() == 1) raise(E_ValueError, "NumPy boolean array indexing assignment cannot assign " + std::to_string(nd(v).size()) + " input values to the " + std::to_string(p.result[0]) + " output values where the mask is true"); raise(E_ValueError, "shape mismatch: value array of shape " + shape_s(nd(v).shape) + " could not be broadcast to indexing result of shape " + shape_s(p.result)); } throw; }
    blocks(s, p, nd(t), true); return V::Nil();
}
static V tolist(const Nd& n, int d, char* p) { if (d == n.nd()) return load(p, n.dt, n.isz); std::vector<V> r; r.reserve(n.shape[d]); for (int64_t i = 0; i < n.shape[d]; ++i) r.push_back(tolist(n, d + 1, p + i * n.st[d])); return list(std::move(r)); }

// ---- linear systems: LU with partial pivoting on a contiguous copy ----
static int lu(double* a, int64_t n, std::vector<int64_t>& piv) { int sign = 1; piv.resize(n); for (int64_t k = 0; k < n; ++k) { int64_t m = k; for (int64_t i = k + 1; i < n; ++i) if (std::fabs(a[i * n + k]) > std::fabs(a[m * n + k])) m = i; piv[k] = m; if (a[m * n + k] == 0) return 0; if (m != k) { sign = -sign; std::swap_ranges(a + k * n, a + k * n + n, a + m * n); } double d = a[k * n + k]; for (int64_t i = k + 1; i < n; ++i) { double f = a[i * n + k] /= d; if (f != 0) { double* __restrict x = a + i * n; const double* __restrict y = a + k * n; for (int64_t j = k + 1; j < n; ++j) x[j] -= f * y[j]; } } } return sign; }

typedef V (*Fn)(const Args&);
static V meth(const char* n, Fn f) { auto o = new NativeObj(n, f); V v(o); o->meth = true; return v; }
template <int OP, bool SWAP> static V dunder(const Args& a) {
    const V& y = a[1]; if (y.is(K_INST) && !sub_nd(y) && scalar_dt(y) < 0) { static int pr = intern("__array_ufunc__"); V z; if (!y.as<InstObj>()->payload.set() && !try_getattr(y, pr, z)) if (OP == EQ_ || OP == NE_ || OP < AND_) return NotImplemented; }
    if ((OP == EQ_ || OP == NE_) && (y.is(K_STR) || y.is(K_BYTES)) && is_n(nd(a[0]).dt)) { V r = make(nd(a[0]).shape, B1); if (OP == NE_) std::memset(nd(r).data, 1, nd(r).size()); return unbox(r); }
    if (OP == POW_ && !SWAP && y.t == FLOAT && y.f == 0.5 && is_f(nd(a[0]).dt)) { static int hk = intern("_after"); clear_flags(); V r = unary(SQRT_, a[0], V(), V(), -1); V f = read_flags(); if (f.i) callv(getattr(array_cls, hk), f, str("sqrt")); return unbox(r); }
    static int hook = intern("_after"); clear_flags(); V r = SWAP ? binary(OP, y, a[0], V(), V(), -1) : binary(OP, a[0], y, V(), V(), -1); if (!is_cmp(OP) && nd(r).dt != OB) { V f = read_flags(); if (f.i) callv(getattr(array_cls, hook), f, str(BNAME[OP])); } return unbox(r);
}
template <int OP> static V inplace(const Args& a) { static int hook = intern("_after"); clear_flags(); V r = binary(OP, a[0], a[1], a[0], V(), -1); V f = read_flags(); if (f.i && nd(r).dt != OB) callv(getattr(array_cls, hook), f, str(BNAME[OP])); return a[0]; }
// Arithmetic of scalars: results keep their type. The common cases avoid building arrays.
template <int OP, bool SWAP> static V sdunder(const Args& a) {
    const V& y0 = a[1]; int tx = scalar_dt(a[0]), ty = scalar_dt(y0); if (tx < 0) return NotImplemented; if (OP == MUL_ && (is_i(tx) || is_u(tx)) && (y0.is(K_STR) || y0.is(K_BYTES) || y0.is(K_LIST) || y0.is(K_TUPLE))) return mul(y0, a[0].as<InstObj>()->payload); if (sub_nd(y0) && nd(y0).nd()) return NotImplemented; if (!sub_nd(y0) && ty < 0 && !weak(y0) && !(is_n(tx) && !is_cmp(OP) && (y0.none() || y0.is(K_STR))) && !y0.is(K_LIST) && !y0.is(K_TUPLE)) return NotImplemented; const V& px = a[0].as<InstObj>()->payload;
    if (tx == F8 && (ty == F8 || y0.t == FLOAT || y0.t == INT)) { double p = px.f, q = ty == F8 ? y0.as<InstObj>()->payload.f : y0.t == FLOAT ? y0.f : (double)y0.i; if (SWAP) std::swap(p, q); switch (OP) { case ADD_: if (std::isfinite(p + q)) return scalar(F8, V::Flt(p + q)); break; case SUB_: if (std::isfinite(p - q)) return scalar(F8, V::Flt(p - q)); break; case MUL_: if (std::isfinite(p * q)) return scalar(F8, V::Flt(p * q)); break; case DIV_: if (q != 0 && std::isfinite(p / q)) return scalar(F8, V::Flt(p / q)); break; case LT_: return scalar(B1, V::Bool(p < q)); case GT_: return scalar(B1, V::Bool(p > q)); case LE_: return scalar(B1, V::Bool(p <= q)); case GE_: return scalar(B1, V::Bool(p >= q)); case EQ_: return scalar(B1, V::Bool(p == q)); case NE_: return scalar(B1, V::Bool(p != q)); } }
    if (tx == I8 && (ty == I8 || y0.t == INT)) { int64_t p = px.i, q = ty == I8 ? y0.as<InstObj>()->payload.i : y0.i, r; if (SWAP) std::swap(p, q); switch (OP) { case ADD_: if (!__builtin_add_overflow(p, q, &r)) return scalar(I8, V::Int(r)); break; case SUB_: if (!__builtin_sub_overflow(p, q, &r)) return scalar(I8, V::Int(r)); break; case MUL_: if (!__builtin_mul_overflow(p, q, &r)) return scalar(I8, V::Int(r)); break; case LT_: return scalar(B1, V::Bool(p < q)); case GT_: return scalar(B1, V::Bool(p > q)); case LE_: return scalar(B1, V::Bool(p <= q)); case GE_: return scalar(B1, V::Bool(p >= q)); case EQ_: return scalar(B1, V::Bool(p == q)); case NE_: return scalar(B1, V::Bool(p != q)); } }
    static int hook = intern("_after"); clear_flags(); V x = build(a[0], tx); V r = SWAP ? binary(OP, y0, x, V(), V(), -1) : binary(OP, x, y0, V(), V(), -1); if ((OP == ADD_ || OP == SUB_ || OP == MUL_) && !is_f(nd(r).dt) && nd(r).dt != B1 && is_n(nd(r).dt)) {     // did the integers overflow?
        int t = nd(r).dt; V p = y0; if (ty >= 0) p = y0.as<InstObj>()->payload; if ((px.t == INT || px.t == BOOL) && (p.t == INT || p.t == BOOL)) { __int128 u = integer(px), w = integer(p); if (SWAP) std::swap(u, w); __int128 z = OP == ADD_ ? u + w : OP == SUB_ ? u - w : u * w, one = 1; int bits = SIZE[t] * 8; if (is_u(t) ? z < 0 || z >> bits : z < -(one << (bits - 1)) || z >= one << (bits - 1)) flags_ |= 2; }
    }
    V f = read_flags(); if (!is_cmp(OP) && f.i) callv(getattr(array_cls, hook), f, str(std::string("scalar ") + BNAME[OP])); return unbox(r);
}
#include "nd_random.inc"
#include "nd_linalg.inc"
#define DT(i) (a.n > (i) && !a[i].none() ? (int)integer(a[i]) : -1)
V mod_nd() {
    V m = new_module("_nd", {});
    def(m, "setup", FN { array_cls = a[0]; auto s = to_vec(a[1]); for (int i = 0; i < DT_N; ++i) if (!s[i].none()) scalar_cls[i] = s[i]; return V::Nil(); });
    auto method = [&](const char* n, Fn f) { def(m, n, meth(n, f)); };
#define OPS2(X) X(add, ADD_) X(sub, SUB_) X(mul, MUL_) X(truediv, DIV_) X(floordiv, FDIV_) X(mod, MOD_) X(pow, POW_) X(and, AND_) X(or, OR_) X(xor, XOR_) X(lshift, LSH_) X(rshift, RSH_)
#define X(n, op) method("__" #n "__", dunder<op, false>); method("__r" #n "__", dunder<op, true>); method("__i" #n "__", inplace<op>); method("s__" #n "__", sdunder<op, false>); method("s__r" #n "__", sdunder<op, true>);
    OPS2(X)
#undef X
#define X(n, op) method("__" #n "__", dunder<op, false>); method("s__" #n "__", sdunder<op, false>);
    X(eq, EQ_) X(ne, NE_) X(lt, LT_) X(le, LE_) X(gt, GT_) X(ge, GE_)
#undef X
    method("__getitem__", nd_get); method("__setitem__", nd_set); method("__len__", FN { Nd& n = nd(a[0]); if (!n.nd()) raise(E_TypeError, "len() of unsized object"); return V::Int(n.shape[0]); });
    method("tolist", FN { Nd& n = nd(a[0]); return tolist(n, 0, n.data); });
    def(m, "array", FN { return build(a[0], DT(1), a.n > 2 ? (int)integer(a[2]) : 0); });
    def(m, "is_scalar", FN { return V::Bool(scalar_dt(a[0]) >= 0); });
    def(m, "scalar", FN { int t = (int)integer(a[0]); V r = make({}, t, t == US || t == SS ? std::max(t == US ? 4 : 1, text_size(a[1], t)) : 0); store(nd(r).data, t, nd(r).isz, a[1]); return item(nd(r), nd(r).data); });
    def(m, "unbox", FN { return sub_nd(a[0]) ? unbox(a[0]) : a[0]; });
    def(m, "make", FN { return make(dims_of(a[0]), (int)integer(a[1]), (int)integer(a[2])); });
    def(m, "fill", FN { put_value(a[0], a[1]); return a[0]; });
    def(m, "info", FN { Nd& n = nd(a[0]); return tuple({dims_v(n.shape), V::Int(n.dt), V::Int(n.isz), dims_v(n.st), V::Int((contig(n) ? 1 : 0) | (fcontig(n) ? 2 : 0) | (n.write ? 4 : 0) | (n.base.set() ? 0 : 8)), n.base.set() ? n.base : V::Nil()}); });
    def(m, "shape", FN { return dims_v(nd(a[0]).shape); }); def(m, "ndim", FN { return V::Int(nd(a[0]).nd()); }); def(m, "size", FN { return V::Int(nd(a[0]).size()); }); def(m, "code", FN { return V::Int(nd(a[0]).dt); }); def(m, "isz", FN { return V::Int(nd(a[0]).isz); });
    def(m, "writable", FN { nd(a[0]).write = truth(a[1]); return V::Nil(); });
    def(m, "dtype_of", FN { return V::Int(dt_of(a[0])); });
    def(m, "promote", FN { return V::Int(promote((int)integer(a[0]), (int)integer(a[1]))); });
    def(m, "convert", FN { return convert(a[0], (int)integer(a[1]), (int)integer(a[2])); });
    def(m, "reshape", FN { return reshape(a[0], dims_of(a[1])); });
    def(m, "set_shape", FN { V r = reshape(a[0], dims_of(a[1])); if (nd(r).mem.b != nd(a[0]).mem.b) raise(E_AttributeError, "Incompatible shape for in-place modification. Use `.reshape()` to make a copy with the desired shape."); nd(a[0]).shape = nd(r).shape; nd(a[0]).st = nd(r).st; return V::Nil(); });
    def(m, "view", FN {
        Nd& n = nd(a[0]); Dims s = dims_of(a[1]), st = dims_of(a[2]); int64_t at = integer(a[3]);
        if (!inside(n, at, s, st, n.isz)) raise(E_ValueError, "strides is incompatible with shape of requested array and size of buffer");
        return view_of(a[0], n.data + at, s, st); });
    def(m, "retype", FN { Nd& n = nd(a[0]); int t = (int)integer(a[1]), z = (int)integer(a[2]); Dims s = n.shape, st = n.st; if ((t == OB) != (n.dt == OB)) raise(E_TypeError, "Cannot change data-type for array of references."); if (z <= 0) raise(E_ValueError, "itemsize cannot be zero in type"); if (z != n.isz) { if (s.empty() || st.back() != n.isz) raise(E_ValueError, "To change to a dtype of a different size, the last axis must be contiguous"); if (s.back() * n.isz % z) raise(E_ValueError, "When changing to a larger dtype, its size must be a divisor of the total size in bytes of the last axis of the array."); s.back() = s.back() * n.isz / z; st.back() = z; } if (t == B1 && n.dt != B1) { V flat = contig(n) ? a[0] : convert(a[0], n.dt, n.isz); if (odd_bools(nd(flat).data, (size_t)(nd(flat).size() * n.isz))) raise(E_ValueError, "Viper cannot share memory as bool when it has other values than 0 and 1"); } V r = view_of(a[0], n.data, s, st); nd(r).dt = t; nd(r).isz = z; return r; });
    def(m, "broadcast", FN { std::vector<const Nd*> v; auto k = to_vec(a[0]); for (auto& x : k) v.push_back(&nd(x)); return dims_v(broadcast(v)); });
    def(m, "stretch", FN { Dims s = dims_of(a[1]); Nd& n = nd(a[0]); if (!can_stretch(n.shape, s)) raise(E_ValueError, "operands could not be broadcast together with remapped shapes [original->remapped]: " + shape_s(n.shape) + "  and requested shape " + shape_s(s)); V r = view_of(a[0], n.data, s, stretch(n, s)); nd(r).write = false; return r; });
    def(m, "transpose", FN { Nd& n = nd(a[0]); Dims o = dims_of(a[1]), s, t; std::vector<bool> seen(n.nd()); if ((int)o.size() != n.nd()) raise(E_ValueError, "axes don't match array"); for (auto x : o) { int k = norm_axis(x, n.nd()); if (seen[k]) raise(E_ValueError, "repeated axis in transpose"); seen[k] = true; s.push_back(n.shape[k]); t.push_back(n.st[k]); } return view_of(a[0], n.data, s, t); });
    def(m, "bytes", FN { V c = contig(nd(a[0])) ? a[0] : convert(a[0], nd(a[0]).dt, nd(a[0]).isz); return bytes(std::string(nd(c).data, nd(c).size() * nd(c).isz)); });
    def(m, "frombytes", FN { std::string s = data(a[0]); int t = (int)integer(a[1]), z = (int)integer(a[2]); if (t == OB) raise(E_ValueError, "cannot create an OBJECT array from memory buffer"); if (z <= 0) raise(E_ValueError, "itemsize cannot be zero in type"); V r = make({(int64_t)s.size() / z}, t, z); std::memcpy(nd(r).data, s.data(), s.size() / z * z); return r; });
    def(m, "foreign", FN { return foreign(a[0], (int)integer(a[1]), (int)integer(a[2]), integer(a[3]), dims_of(a[4]), a[5], a[6], truth(a[7])); });     // (memoryview or address, type, item size, offset, shape, strides or None, base, writable)
    def(m, "buffer", FN { return buffer(a[0]); }); def(m, "address", FN { return V::Int((int64_t)nd(a[0]).data); });
    def(m, "swap", FN { V r = convert(a[0], nd(a[0]).dt, nd(a[0]).isz); Nd& n = nd(r); int64_t z = n.dt == US ? 4 : n.dt == SS ? 1 : n.isz; if (n.dt == OB) raise(E_TypeError, "byteswap of object arrays is not supported"); for (int64_t i = 0; i < n.size() * n.isz / z; ++i) std::reverse(n.data + i * z, n.data + (i + 1) * z); return r; });
    def(m, "binary", FN { return binary((int)integer(a[0]), a[1], a[2], a[3], a[4], DT(5)); });
    def(m, "unary", FN { return unary((int)integer(a[0]), a[1], a[2], a[3], DT(4)); });
    def(m, "reduce", FN { return reduce((int)integer(a[0]), a[1], a[2], DT(3), truth(a[4]), a[5], a[6]); });
    def(m, "accumulate", FN { return accumulate((int)integer(a[0]), a[1], integer(a[2]), DT(3)); });
    def(m, "clear_flags", FN { clear_flags(); return V::Nil(); }); def(m, "flags", FN { return read_flags(); });
    def(m, "argminmax", FN { return argminmax(a[0], integer(a[1]), truth(a[2])); });
    def(m, "sort", FN { return sort_(a[0], integer(a[1]), truth(a[2])); }); def(m, "search", FN { return search(a[0], a[1], truth(a[2])); });
    def(m, "nonzero", FN { return tuple(nonzero(a[0])); }); def(m, "matmul", FN { return matmul(a[0], a[1]); });
    def(m, "where", FN { V c = as_type(arr(a[0]), B1), x = arr(a[1]), y = arr(a[2]); int t = weak(a[1]) && !weak(a[2]) ? weak_type(a[1], nd(y).dt) : weak(a[2]) && !weak(a[1]) ? weak_type(a[2], nd(x).dt) : promote(nd(x).dt, nd(y).dt); int z = t == US || t == SS ? std::max(str_size(nd(x), t), str_size(nd(y), t)) : 0; x = convert(x, t, z); y = convert(y, t, z); Dims s = broadcast({&nd(c), &nd(x), &nd(y)}); V r = make(s, t, z); Nd& o = nd(r); int k = o.isz; walk(s, {nd(c).data, nd(x).data, nd(y).data, o.data}, {stretch(nd(c), s), stretch(nd(x), s), stretch(nd(y), s), o.st}, [&](char** p, const int64_t* q, int64_t n) { for (int64_t i = 0; i < n; ++i) { char* f = p[0][i * q[0]] ? p[1] + i * q[1] : p[2] + i * q[2]; if (t == OB) *(V*)(p[3] + i * q[3]) = *(V*)f; else std::memcpy(p[3] + i * q[3], f, k); } }); return r; });
    def(m, "arange", FN { int t = (int)integer(a[3]); int64_t n = integer(a[2]); V r = make({n}, t); if (is_f(t)) { double s = number(a[0]), d = number(a[0]) + number(a[1]) - number(a[0]); by_type(t, [&](auto z) { typedef decltype(z) T; auto p = (T*)nd(r).data; for (int64_t i = 0; i < n; ++i) p[i] = (T)(s + (double)i * d); }); } else { int64_t s = integer(a[0]), d = integer(a[1]); by_type(t, [&](auto z) { typedef decltype(z) T; auto p = (T*)nd(r).data; for (int64_t i = 0; i < n; ++i) p[i] = (T)(s + i * d); }); } return r; });
    def(m, "lu", FN { V c = convert(a[0], F8); std::vector<int64_t> pv; int s = lu((double*)nd(c).data, nd(c).shape[0], pv); std::vector<V> p; for (auto x : pv) p.push_back(V::Int(x)); return tuple({c, list(p), V::Int(s)}); });
    def(m, "lu_solve", FN { V x = convert(a[2], F8); auto l = (double*)nd(a[0]).data; auto b = (double*)nd(x).data; int64_t n = nd(a[0]).shape[0], k = nd(x).shape[1]; int64_t i = 0; for (auto& p : to_vec(a[1])) { int64_t q = integer(p); if (q != i) std::swap_ranges(b + i * k, b + i * k + k, b + q * k); ++i; } for (int64_t r = 0; r < n; ++r) for (int64_t j = 0; j < r; ++j) { double f = l[r * n + j]; if (f != 0) for (int64_t c = 0; c < k; ++c) b[r * k + c] -= f * b[j * k + c]; } for (int64_t r = n; r--;) { for (int64_t j = r + 1; j < n; ++j) { double f = l[r * n + j]; if (f != 0) for (int64_t c = 0; c < k; ++c) b[r * k + c] -= f * b[j * k + c]; } for (int64_t c = 0; c < k; ++c) b[r * k + c] /= l[r * n + r]; } return x; });
    def(m, "text", float_text); rng_functions(m); linalg_functions(m);
    return m;
}
}

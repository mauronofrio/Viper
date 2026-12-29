// _array: the methods of array.array. The items are in a bytearray (attribute _b), which memoryviews share.
#include "viper_ext.hpp"
#include <algorithm>
#include <climits>
#include <cmath>
#include <cstring>
namespace vp {
using namespace ext;
#define FN [](const Args& a) -> V
namespace {
struct Array { BytesObj* b; char code; int64_t size; int64_t n() const { return (int64_t)b->s.size() / size; } char* at(int64_t i) const { return &b->s[(size_t)(i * size)]; }
    void resizing() const { if (b->views) raise(E_BufferError, "cannot resize an array that is exporting buffers"); } };
bool is_int(const V& v) { return v.t == INT || v.t == BOOL || v.is(K_BIG); }
int ID_b, ID_code;
Array items(const V& self) {
    static size_t p0 = 0, p1 = 0; auto& at = self.as<InstObj>()->attrs; V *b = at.get(ID_b, p0), *c = at.get(ID_code, p1);
    if (!b || !c) raise(E_TypeError, "array: not initialized"); char code = c->as<StrObj>()->s[0]; return {b->as<BytesObj>(), code, mem_size(code)};
}
[[noreturn]] void limit(const char* name, bool low) { raise(E_OverflowError, std::string(name) + (low ? " is less than minimum" : " is greater than maximum")); }
bool has(const V& v, const char* name) { V f; return try_getattr(type_of(v), intern(name), f); }
void store(char c, char* p, const V& v0) {         // checks one item and writes it
    auto put = [&](auto x) { std::memcpy(p, &x, sizeof x); };
    if (c == 'u' || c == 'w') {
        if (!v0.is(K_STR) || len(v0) != 1) raise(E_TypeError, "array item must be unicode character"); const std::string& s = v0.as<StrObj>()->s;
        unsigned char h = s[0]; uint32_t u = h < 0x80 ? h : h < 0xE0 ? h & 31 : h < 0xF0 ? h & 15 : h & 7; for (size_t i = 1; i < s.size(); ++i) u = u << 6 | (s[i] & 63); if (mem_size(c) == 4) put(u); else { if (u > 0xFFFF) raise(E_TypeError, "array item must be unicode character"); put((uint16_t)u); } return;
    }
    const V& v = unwrapped(v0);
    if (c == 'f' || c == 'd') { double d; if (v.t == FLOAT) d = v.f; else { if (!is_int(v) && !(v0.is(K_INST) && (has(v0, "__float__") || has(v0, "__index__")))) raise(E_TypeError, "must be real number, not " + type_name(v0)); d = number(v0); } if (c == 'd') put(d); else put((float)d); return; }
    if (!is_int(v) && !(v0.is(K_INST) && has(v0, "__index__"))) raise(E_TypeError, "'" + type_name(v0) + "' object cannot be interpreted as an integer");
    const V w = is_int(v) ? v : callm(v0, intern("__index__")); const bool big = w.is(K_BIG), low = big && compare(LT, w, V::Int(0)).i; int64_t x = big ? low ? INT64_MIN : INT64_MAX : integer(w);
    auto small = [&](int64_t lo, int64_t hi, const char* name) { if (x < lo) limit(name, true); if (x > hi) limit(name, false); };
    if (c == 'Q' || (c == 'L' && sizeof(long) == 8)) { if (big ? low : x < 0) raise(E_OverflowError, "can't convert negative int to unsigned"); if (big) { if (!compare(LT, w, binop(LSH, V::Int(1), V::Int(64))).i) raise(E_OverflowError, c == 'Q' ? "int too big to convert" : "Python int too large to convert to C unsigned long"); put((uint64_t)integer(binop(AND, w, V::Int(INT64_MAX))) | 1ull << 63); } else put((uint64_t)x); return; }
    if (c == 'I' || c == 'L') { if (x < 0) raise(E_OverflowError, x < LONG_MIN ? "can't convert negative int to unsigned" : c == 'I' ? "can't convert negative value to unsigned int" : "can't convert negative int to unsigned"); if ((uint64_t)x > ULONG_MAX) raise(E_OverflowError, "Python int too large to convert to C unsigned long"); if (x > UINT_MAX) raise(E_OverflowError, "unsigned int is greater than maximum"); put((uint32_t)x); return; }
    if (big && c == 'q') raise(E_OverflowError, "int too big to convert"); if (c == 'q') { put(x); return; }
    if (big || x < LONG_MIN || x > LONG_MAX) raise(E_OverflowError, "Python int too large to convert to C long");
    switch (c) {
        case 'b': small(SHRT_MIN, SHRT_MAX, "signed short integer"); small(-128, 127, "signed char"); put((int8_t)x); return; case 'B': small(SHRT_MIN, SHRT_MAX, "signed short integer"); small(0, 255, "unsigned byte integer"); put((uint8_t)x); return;
        case 'h': small(SHRT_MIN, SHRT_MAX, "signed short integer"); put((int16_t)x); return; case 'H': small(INT_MIN, INT_MAX, "signed integer"); small(0, USHRT_MAX, "unsigned short"); put((uint16_t)x); return;
        case 'i': small(INT_MIN, INT_MAX, "signed integer"); put((int32_t)x); return; case 'l': put((long)x); return;
    }
}
int64_t place(const Array& t, const V& k, const char* error) { const V w = is_int(k) ? k : callm(k, intern("__index__")); if (w.is(K_BIG)) raise(E_IndexError, "cannot fit 'int' into an index-sized integer"); int64_t i = integer(w); if (i < 0) i += t.n(); if (i < 0 || i >= t.n()) raise(E_IndexError, error); return i; }
bool index_like(const V& k) { return is_int(k) || (k.is(K_INST) && has(k, "__index__")); }
V iter_fn;                                         // the function iter
struct ArrayIter : IterObj {
    V v; int64_t i = 0; explicit ArrayIter(const V& x) : v(x) { tname = "arrayiterator"; }
    bool next(V& out) override { if (!v.set()) return false; Array t = items(v); if (i >= t.n()) { v = V(); return false; } out = mem_value(t.code, t.at(i++)); return true; }
    V reduce() override { const V* f = &iter_fn; return v.set() ? tuple({*f, tuple({v}), V::Int(i)}) : tuple({*f, tuple({tuple({})})}); }
    void seek(const V& s) override { if (v.set()) i = std::max<int64_t>(0, std::min(integer(s), items(v).n())); }
};
V slow_get, slow_set;
int64_t bound(const Args& a, int i, int64_t none) { return a.n > i ? integer(a[i]) : none; }
int64_t edge(const Args& a, int i, int64_t none) {        // the ends of a search: any number will do
    if (a.n <= i) return none; if (!index_like(a[i])) raise(E_TypeError, "slice indices must be integers or have an __index__ method"); const V w = is_int(a[i]) ? a[i] : callm(a[i], intern("__index__")); return w.is(K_BIG) ? compare(LT, w, V::Int(0)).i ? INT64_MIN : INT64_MAX : integer(w);
}
int64_t find(const Array& t, const V& self, const V& x, int64_t from, int64_t to) { for (int64_t i = from; i < to && i < items(self).n(); ++i) if (eq(mem_value(t.code, items(self).at(i)), x)) return i; return -1; }
}
V mod_array() {
    ID_b = intern("_b"); ID_code = intern("_code"); V m = new_module("_array", {}); auto method = [&](const char* n, NF f) { auto x = new NativeObj(n, f); x->meth = true; def(m, n, V(x)); };
    def(m, "difference", FN { Array x = items(a[0]), y = items(a[1]); for (int64_t i = 0; i < items(a[0]).n() && i < items(a[1]).n(); ++i) if (!eq(mem_value(x.code, items(a[0]).at(i)), mem_value(y.code, items(a[1]).at(i)))) return V::Int(i); return V::Int(-1); });      // the first items that are not equal
    def(m, "setup", FN { slow_get = a[0]; slow_set = a[1]; iter_fn = a[2]; return V::Nil(); });
    method("__len__", FN { a.method(0, 0, "__len__"); return V::Int(items(a[0]).n()); });
    method("__getitem__", FN { a.method(1, 1, "__getitem__"); if (!index_like(a[1])) { if (!a[1].is(K_SLICE)) raise(E_TypeError, "array indices must be integers"); return callv(slow_get, a[0], a[1]); } Array t = items(a[0]); return mem_value(t.code, t.at(place(t, a[1], "array index out of range"))); });
    method("__setitem__", FN { a.method(2, 2, "__setitem__"); if (!index_like(a[1])) { if (!a[1].is(K_SLICE)) raise(E_TypeError, "array indices must be integers"); return callv(slow_set, a[0], a[1], a[2]); } char b[8]; Array t = items(a[0]); place(t, a[1], "array assignment index out of range"); store(t.code, b, a[2]); t = items(a[0]); std::memcpy(t.at(place(t, a[1], "array assignment index out of range")), b, (size_t)t.size); return V::Nil(); });
    method("append", FN { a.method(1, 1, "append"); char b[8]; Array t = items(a[0]); store(t.code, b, a[1]); t = items(a[0]); t.resizing(); t.b->s.append(b, (size_t)t.size); return V::Nil(); });
    method("insert", FN { a.method(2, 2, "insert"); int64_t i = integer(a[1]); char b[8]; Array t = items(a[0]); store(t.code, b, a[2]); t = items(a[0]); t.resizing(); int64_t n = t.n(); i = i < 0 ? std::max<int64_t>(0, i + n) : std::min(i, n); t.b->s.insert((size_t)(i * t.size), b, (size_t)t.size); return V::Nil(); });
    method("pop", FN { a.method(0, 1, "pop"); int64_t i = bound(a, 1, -1); Array t = items(a[0]); if (!t.n()) raise(E_IndexError, "pop from empty array"); V k = V::Int(i); i = place(t, k, "pop index out of range"); t.resizing(); V r = mem_value(t.code, t.at(i)); t.b->s.erase((size_t)(i * t.size), (size_t)t.size); return r; });
    method("tolist", FN { a.method(0, 0, "tolist"); Array t = items(a[0]); std::vector<V> r; int64_t n = t.n(); r.reserve((size_t)n); for (int64_t i = 0; i < n; ++i) r.push_back(mem_value(t.code, t.at(i))); return list(std::move(r)); });
    method("tobytes", FN { a.method(0, 0, "tobytes"); return bytes(items(a[0]).b->s); });
    method("reverse", FN { a.method(0, 0, "reverse"); Array t = items(a[0]); for (int64_t i = 0, j = t.n() - 1; i < j; ++i, --j) std::swap_ranges(t.at(i), t.at(i) + t.size, t.at(j)); return V::Nil(); });
    method("byteswap", FN { a.method(0, 0, "byteswap"); Array t = items(a[0]); for (int64_t i = 0; i < t.n(); ++i) std::reverse(t.at(i), t.at(i) + t.size); return V::Nil(); });
    method("count", FN { a.method(1, 1, "count"); int64_t k = 0; for (int64_t i = 0; i < items(a[0]).n(); ++i) { Array t = items(a[0]); k += eq(mem_value(t.code, t.at(i)), a[1]); } return V::Int(k); });
    method("__contains__", FN { a.method(1, 1, "__contains__"); Array t = items(a[0]); return V::Bool(find(t, a[0], a[1], 0, INT64_MAX) >= 0); });
    method("index", FN { a.method(1, 3, "index"); Array t = items(a[0]); int64_t n = t.n(), lo = edge(a, 2, 0), hi = edge(a, 3, INT64_MAX); if (lo < 0) lo = std::max<int64_t>(0, lo + n); if (hi < 0) hi += n; int64_t i = find(t, a[0], a[1], lo, hi); if (i < 0) raise(E_ValueError, "array.index(x): x not in array"); return V::Int(i); });
    method("remove", FN { a.method(1, 1, "remove"); Array t = items(a[0]); int64_t i = find(t, a[0], a[1], 0, INT64_MAX); if (i < 0) raise(E_ValueError, "array.remove(x): x not in array"); t = items(a[0]); t.resizing(); t.b->s.erase((size_t)(i * t.size), (size_t)t.size); return V::Nil(); });
    method("clear", FN { a.method(0, 0, "clear"); Array t = items(a[0]); if (t.n()) t.resizing(); t.b->s.clear(); return V::Nil(); });
    method("__iter__", FN { a.method(0, 0, "__iter__"); return V(new ArrayIter(a[0])); });
    method("__buffer__", FN { Array t = items(a[0]); V* b = a[0].as<InstObj>()->attrs.get(ID_b); auto r = new MemObj(*b, 0, t.n(), t.size, false); r->fmt = t.code; r->size1 = t.size; r->owner = a[0]; return V(r); });
    method("_resizing", FN { items(a[0]).resizing(); return V::Nil(); });
    def(m, "size", FN { return V::Int(mem_size(a[0].as<StrObj>()->s[0])); });
    return m;
}
}

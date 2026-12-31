// Text encodings and memoryview. Charmap tables come from the building Python (see build.py).
#include "gen_charmap.inc"
static const V& mem_snap(const V& v) { auto m = v.as<MemObj>(); m->snap = bytes(m->copy()); return m->snap; }
void BytesObj::in_use() { raise(E_BufferError, "Existing exports of data: object cannot be re-sized"); }
int64_t mem_size(char f) {
    switch (f) { case 'c': case 'b': case 'B': case '?': return 1; case 'h': case 'H': case 'e': return 2; case 'i': case 'I': case 'f': return 4; case 'l': case 'L': return sizeof(long); case 'q': case 'Q': case 'd': case 'n': case 'N': case 'P': return 8; case 'u': return sizeof(wchar_t); case 'w': return 4; default: return 0; }
}
static double half_value(uint16_t h) { int e = h >> 10 & 31, m = h & 1023; double v = e == 31 ? (m ? NAN : INFINITY) : e ? std::ldexp(1024 + m, e - 25) : std::ldexp(m, -24); return h >> 15 ? -v : v; }
static uint16_t half_bits(double d) {               // as PyFloat_Pack2: to the nearest, ties to even
    uint16_t sign = std::signbit(d) ? 0x8000 : 0; if (std::isnan(d)) return sign | 0x7E00; if (std::isinf(d)) return sign | 0x7C00; d = std::fabs(d); if (d == 0) return sign;
    int e; std::frexp(d, &e); e = std::max(e - 1, -14); double m = std::nearbyint(std::ldexp(d, 10 - e)); if (m >= 2048) { m /= 2; ++e; }      // m: 1024 to 2047, or less for the subnormal ones
    if (e > 15) raise(E_ValueError, "memoryview: invalid value for format 'e'"); return sign | (uint16_t)(m < 1024 ? (int)m : ((e + 15) << 10) + ((int)m - 1024));
}
template <class T> static T mem_load(const char* p) { T x; std::memcpy(&x, p, sizeof x); return x; }
static V mem_unsigned(uint64_t u) { return u >> 63 ? binop(ADD, binop(LSH, V::Int((int64_t)(u >> 1)), V::Int(1)), V::Int((int64_t)(u & 1))) : V::Int((int64_t)u); }
V mem_value(char f, const char* p) {
    switch (f) {
        case 'B': return V::Int((unsigned char)*p); case 'b': return V::Int((signed char)*p); case 'c': return bytes(std::string(p, 1)); case '?': return V::Bool(*p != 0);
        case 'h': return V::Int(mem_load<int16_t>(p)); case 'H': return V::Int(mem_load<uint16_t>(p)); case 'i': return V::Int(mem_load<int32_t>(p)); case 'I': return V::Int(mem_load<uint32_t>(p));
        case 'l': return V::Int(mem_load<long>(p)); case 'L': return mem_unsigned(mem_load<unsigned long>(p)); case 'q': case 'n': return V::Int(mem_load<int64_t>(p)); case 'Q': case 'N': case 'P': return mem_unsigned(mem_load<uint64_t>(p));
        case 'e': return V::Flt(half_value(mem_load<uint16_t>(p))); case 'f': return V::Flt(mem_load<float>(p)); case 'd': return V::Flt(mem_load<double>(p)); case 'u': case 'w': { std::string o; put_u8(o, mem_size(f) == 2 ? mem_load<uint16_t>(p) : mem_load<uint32_t>(p)); return str(o); }
    }
    raise(E_NotImplementedError, std::string("memoryview: format ") + f + " not supported");
}
void mem_store(char f, char* p, const V& v0) {
    auto type = [&] { raise(E_TypeError, std::string("memoryview: invalid type for format '") + f + "'"); }; auto range = [&] { raise(E_ValueError, std::string("memoryview: invalid value for format '") + f + "'"); };
    static int ix = intern("__index__"), fl = intern("__float__"); auto put = [&](auto x) { std::memcpy(p, &x, sizeof x); };
    if (f == 'c') { const V& v = uw(v0); if (!v.is(K_BYTES) || v.as<BytesObj>()->mut) type(); if (v.as<BytesObj>()->s.size() != 1) range(); *p = v.as<BytesObj>()->s[0]; return; }
    if (f == '?') { *p = truth(v0); return; }
    if (f == 'e' || f == 'f' || f == 'd') { if (!is_int(v0) && uw(v0).t != FLOAT && !(v0.is(K_INST) && (class_lookup(v0, fl) || class_lookup(v0, ix)))) type(); double d = num(v0); if (f == 'd') put(d); else if (f == 'e') put(half_bits(d)); else put((float)d); return; }
    if (!is_int(v0) && !is_int(uw(v0)) && !(v0.is(K_INST) && class_lookup(v0, ix))) type();
    V v = is_int(v0) ? v0 : is_int(uw(v0)) ? uw(v0) : callm(v0, ix); int64_t size = mem_size(f); bool sign = f == 'n' || (f >= 'a' && f <= 'z'); int64_t x = 0;
    if (v.is(K_BIG)) { if (sign || size < 8 || compare(LT, v, V::Int(0)).i || !compare(LT, v, binop(LSH, V::Int(1), V::Int(64))).i) range(); V low = binop(AND, v, V::Int(INT64_MAX)); put((uint64_t)index_of(low) | 1ull << 63); return; }
    x = index_of(v); if (!sign ? x < 0 || (size < 8 && x >> 8 * size) : size < 8 && (x < -(1ll << (8 * size - 1)) || x >= 1ll << (8 * size - 1))) range(); std::memcpy(p, &x, (size_t)size);
}
static MemObj* mem_open(const V& v) { auto m = v.as<MemObj>(); if (!m->open) raise(E_ValueError, "operation forbidden on released memoryview object"); return m; }
static int64_t mem_len(const V& v) { auto m = mem_open(v); if (!m->flat && m->dims.empty()) raise(E_TypeError, "0-dim memory has no length"); return m->flat ? m->n : m->dims[0]; }
static V mem_list(MemObj* m, size_t dim, int64_t& at) { std::vector<V> r; int64_t k = m->flat ? m->n : m->dims[dim]; r.reserve((size_t)k); for (int64_t i = 0; i < k; ++i) r.push_back(m->flat || dim + 1 == m->dims.size() ? mem_value(m->fmt, m->item(at++)) : mem_list(m, dim + 1, at)); return list(std::move(r)); }
static V mem_values(const V& v) { auto m = mem_open(v); int64_t at = 0; if (!m->flat && m->dims.empty()) return mem_value(m->fmt, m->item(0)); return mem_list(m, 0, at); }
static bool mem_index(const V& k) { static int ix = intern("__index__"); return is_int(k) || is_int(uw(k)) || (k.is(K_INST) && class_lookup(k, ix)); }
static bool mem_tuple(const V& k, bool slices) { if (!k.is(K_TUPLE)) return false; auto& t = T(k); if (slices && t.empty()) return false; for (auto& x : t) if (slices ? !x.is(K_SLICE) : !mem_index(x)) return false; return true; }
static int64_t mem_place(MemObj* m, const V& k, bool set) {     // number of the item that an index or a tuple of indexes names
    if (!k.is(K_TUPLE)) { if (m->dims.empty() && !m->flat) raise(E_TypeError, "invalid indexing of 0-dim memory"); if (!m->flat) raise(E_NotImplementedError, set ? "sub-views are not implemented" : "multi-dimensional sub-views are not implemented"); }
    else if (T(k).empty() && m->flat) raise(E_NotImplementedError, "sub-views are not implemented");
    if (m->flat) { if (k.is(K_TUPLE) && T(k).size() > 1) raise(E_TypeError, "cannot index 1-dimension view with " + std::to_string(T(k).size()) + "-element tuple"); int64_t i = item_of(k.is(K_TUPLE) && T(k).size() == 1 ? T(k)[0] : k); if (i < 0) i += m->n; if (i < 0 || i >= m->n) raise(E_IndexError, "index out of bounds on dimension 1"); return i; }
    auto& t = T(k);
    if (t.size() < m->dims.size()) raise(E_NotImplementedError, "sub-views are not implemented"); if (t.size() > m->dims.size()) raise(E_TypeError, "cannot index " + std::to_string(m->dims.size()) + "-dimension view with " + std::to_string(t.size()) + "-element tuple");
    int64_t at = 0; for (size_t d = 0; d < t.size(); ++d) { int64_t i = item_of(t[d]), n = m->dims[d]; if (i < 0) i += n; if (i < 0 || i >= n) raise(E_IndexError, "index out of bounds on dimension " + std::to_string(d + 1)); at = at * n + i; } return at;
}
static void mem_key(const V& k, bool set) {
    if (mem_index(k) || k.is(K_SLICE) || mem_tuple(k, false)) return; if (!mem_tuple(k, true)) raise(E_TypeError, "memoryview: invalid slice key");
    raise(E_NotImplementedError, set ? "memoryview slice assignments are currently restricted to ndim = 1" : "multi-dimensional slicing is not implemented");
}
static V mem_get(const V& c, const V& k) {
    auto m = mem_open(c); if (!m->flat && m->dims.empty() && k.t == OBJ && (k.is(K_ELLIPSIS) || (k.is(K_TUPLE) && T(k).empty()))) return k.is(K_ELLIPSIS) ? c : mem_value(m->fmt, m->item(0)); mem_key(k, false);
    if (k.is(K_SLICE)) { int64_t a, st, n; V nv(new MemObj(*m, m->off, m->n, m->step, m->ro)); auto nm = nv.as<MemObj>();      // made first: an index of the slice may release the view
        if (!m->flat) { if (m->dims.empty()) raise(E_TypeError, "invalid indexing of 0-dim memory"); slice_idx(k.as<SliceObj>(), m->dims[0], a, st, n); if (st != 1 && n > 1) raise(E_NotImplementedError, "Viper does not implement steps in slices of memoryviews with several dimensions"); int64_t row = m->dims[0] ? m->n / m->dims[0] : 0; nm->off += a * row * m->step; nm->n = n * row; nm->dims[0] = n; return nv; } slice_idx(k.as<SliceObj>(), m->n, a, st, n); nm->off += a * m->step; nm->n = n; nm->step *= st; return nv; }
    return mem_value(m->fmt, m->item(mem_place(m, k, false)));
}
static V mem_new(const Args& a);
static V mem_of(const V& v) {                                    // a view of anything with a buffer, or nothing
    static int bu = intern("__buffer__"); if (v.is(K_MEM)) return v; if (v.is(K_BYTES) || (v.is(K_INST) && (uw(v).is(K_BYTES) || class_lookup(v, bu)))) return mem_new(Args{&v, 1, nullptr}); return V();
}
static void mem_set(const V& c, const V& k, const V& v) {
    auto m = mem_open(c); if (m->ro) raise(E_TypeError, "cannot modify read-only memory"); if (!m->flat && m->dims.empty() && (k.is(K_ELLIPSIS) || (k.is(K_TUPLE) && T(k).empty()))) { char b[8]; mem_store(m->fmt, b, v); std::memcpy(m->item(0), b, (size_t)m->size1); return; } mem_key(k, true);
    if (k.is(K_SLICE)) {
        if (!m->flat) raise(E_NotImplementedError, "memoryview slice assignments are currently restricted to ndim = 1");
        int64_t a, st, n; slice_idx(k.as<SliceObj>(), m->n, a, st, n); V from = mem_of(v); if (!from.set()) raise(E_TypeError, "a bytes-like object is required, not '" + tname(v) + "'"); auto x = mem_open(from);
        if (x->n != n || x->fmt != m->fmt || !x->flat) raise(E_ValueError, "memoryview assignment: lvalue and rvalue have different structures"); std::string s = x->copy(); for (int64_t i = 0; i < n; ++i) std::memcpy(m->item(a + i * st), s.data() + i * m->size1, (size_t)m->size1); return;
    }
    char b[8]; int64_t at = mem_place(m, k, true); mem_store(m->fmt, b, v); std::memcpy(m->item(at), b, (size_t)m->size1);
}
static std::vector<int64_t> mem_shape(MemObj* m) { return m->flat ? std::vector<int64_t>{m->n} : m->dims; }
static bool mem_equal(const V& a, const V& b) {
    auto x = a.as<MemObj>(), y = b.as<MemObj>(); if (x == y) return true; if (!x->open || !y->open) return false; if (mem_shape(x) != mem_shape(y)) return false;
    if (x->fmt == y->fmt && x->fmt != 'e' && x->fmt != 'f' && x->fmt != 'd') return x->copy() == y->copy(); for (int64_t i = 0; i < x->n; ++i) if (!eq(mem_value(x->fmt, x->item(i)), mem_value(y->fmt, y->item(i)))) return false; return true;
}
static V mem_hash(const V& v) { auto m = v.as<MemObj>(); if (m->hashed.set()) return m->hashed; mem_open(v); if (!m->ro) raise(E_ValueError, "cannot hash writable memoryview object"); if (m->fmt != 'B' && m->fmt != 'b' && m->fmt != 'c') raise(E_ValueError, "memoryview: hashing is restricted to formats 'B', 'b' or 'c'"); return m->hashed = mem_snap(v); }
static bool mem_attr(const V& o, int id, V& out) {
    static const std::unordered_map<int, int> N = {{intern("nbytes"), 0}, {intern("itemsize"), 1}, {intern("ndim"), 2}, {intern("format"), 3}, {intern("readonly"), 4}, {intern("obj"), 5}, {intern("shape"), 6}, {intern("strides"), 7}, {intern("contiguous"), 8}, {intern("c_contiguous"), 8}, {intern("f_contiguous"), 9}, {intern("suboffsets"), 10}};
    auto i = N.find(id); if (i == N.end()) return false; auto m = mem_open(o); std::vector<V> t; auto shape = mem_shape(m);
    switch (i->second) {
        case 0: out = V::Int(m->n * m->size1); break; case 1: out = V::Int(m->size1); break; case 2: out = V::Int((int64_t)shape.size()); break; case 3: out = str((m->native ? "@" : "") + std::string(1, m->fmt)); break;
        case 4: out = V::Bool(m->ro); break; case 5: out = m->owner.set() ? m->owner : m->base; break; case 6: for (auto x : shape) t.push_back(V::Int(x)); out = tuple(std::move(t)); break;
        case 7: { int64_t s = m->step; t.resize(shape.size()); for (size_t d = shape.size(); d-- > 0; s *= shape[d]) t[d] = V::Int(s); out = tuple(std::move(t)); break; }
        case 8: out = V::Bool(m->step == m->size1 || m->n < 2); break; case 9: { int big = 0; for (auto x : shape) big += x != 1; out = V::Bool((m->step == m->size1 || m->n < 2) && (big < 2 || !m->n)); break; } default: out = tuple({});
    }
    return true;
}
static V mem_new(const Args& a0) {
    static int bu = intern("__buffer__"); int64_t all = a0.n + (a0.kw ? (int64_t)a0.kw->v.size() : 0); if (all > 1) raise(E_TypeError, std::string("memoryview() takes at most 1 ") + (a0.n ? "" : "keyword ") + "argument (" + std::to_string(all) + " given)"); V b = a0.n == 0 && a0.named() ? a0.kwget("object") : V(); if (!b.set()) { if (!a0.n) raise(E_TypeError, "memoryview() missing required argument 'object' (pos 1)"); a0.need(1, 1, "memoryview"); b = a0[0]; }
    const V given = b; if (b.is(K_INST)) { if (const V* f = class_lookup(b, bu)) { V r = call_unbound(*f, b, V::Int(0)); if (!r.is(K_MEM)) raise(E_TypeError, "__buffer__ returned non-memoryview object"); return r; } b = uw(b); }
    if (b.is(K_MEM)) { auto m = mem_open(b); return V(new MemObj(*m, m->off, m->n, m->step, m->ro)); } if (!b.is(K_BYTES)) raise(E_TypeError, "memoryview: a bytes-like object is required, not '" + tname(given) + "'");
    auto r = new MemObj(b, 0, len(b), 1, !b.as<BytesObj>()->mut); if (given.o != b.o) r->owner = given; return V(r);
}
static V mem_cast(const Args& a) {
    V fm = a.opt(1, "format"); if (!fm.set()) raise(E_TypeError, "cast() missing required argument 'format' (pos 1)"); if (!uw(fm).is(K_STR)) raise(E_TypeError, "cast() argument 'format' must be str, not " + tname_none(fm)); auto m = mem_open(a[0]); V shape = a.opt(2, "shape"); if (shape.set() && !shape.is(K_LIST) && !shape.is(K_TUPLE)) raise(E_TypeError, "shape must be a list or a tuple");
    if (m->n > 1 && m->step != m->size1) raise(E_TypeError, "memoryview: casts are restricted to C-contiguous views"); if (shape.set() && !m->flat && !(m->dims.size() == 1)) raise(E_TypeError, "memoryview: cast must be 1D -> ND or ND -> 1D"); if (!m->flat) for (auto x : m->dims) if (!x) raise(E_TypeError, "memoryview: cannot cast view with zeros in shape or strides");
    std::string f = S(uw(fm)); bool at = f.size() == 2 && f[0] == '@'; if (at) f = f.substr(1); int64_t size = f.size() == 1 && f != "u" && f != "w" ? mem_size(f[0]) : 0; if (!size) raise(E_ValueError, "memoryview: destination format must be a native single character format prefixed with an optional '@'");
    auto bytewise = [](char c) { return c == 'B' || c == 'b' || c == 'c'; }; if (!bytewise(m->fmt) && !bytewise(f[0])) raise(E_TypeError, "memoryview: cannot cast between two non-byte formats"); int64_t total = m->n * m->size1; if (total % size) raise(E_TypeError, "memoryview: length is not a multiple of itemsize");
    auto r = new MemObj(*m, m->off, total / size, size, m->ro); V out(r); r->fmt = f[0]; r->size1 = size; r->native = at; r->flat = true; r->dims.clear();
    if (shape.set()) {
        auto t = to_vec(shape); if (t.size() > 64) raise(E_ValueError, "memoryview: number of dimensions must not exceed 64"); int64_t all = size; for (auto& x : t) { if (!is_int(x)) raise(E_TypeError, "memoryview.cast(): elements of shape must be integers"); int64_t k = index_of(x); if (k <= 0) raise(E_ValueError, "memoryview.cast(): elements of shape must be integers > 0"); if (__builtin_mul_overflow(all, k, &all)) raise(E_ValueError, "memoryview.cast(): product(shape) > SSIZE_MAX"); r->dims.push_back(k); }
        if (all != total) raise(E_TypeError, "memoryview: product(shape) * itemsize != buffer size"); if (r->dims.size() == 1) r->dims.clear(); else r->flat = false;
    }
    return out;
}
static void init_mem() {
    reg(K_MEM, "tobytes", FN { args_kw(a, 0, 1, "tobytes", {"order"}); a[0].is(K_MEM); V o = a.opt(1, "order"); if (o.set() && !o.none()) { if (!uw(o).is(K_STR)) raise(E_TypeError, "tobytes() argument 'order' must be str or None, not " + tname(o)); std::string s = S(uw(o)); if (s != "C" && s != "F" && s != "A") raise(E_ValueError, "order must be 'C', 'F' or 'A'"); auto m = mem_open(a[0]); if (s == "F" && !m->flat && m->dims.size() > 1) { std::string t = m->copy(), r; auto& d = m->dims; std::vector<int64_t> at(d.size()); for (int64_t i = 0; i < m->n; ++i) { int64_t p = 0; for (size_t k = 0; k < d.size(); ++k) p = p * d[k] + at[k]; r.append(t, p * m->size1, m->size1); for (size_t k = 0; k < d.size() && ++at[k] == d[k]; ++k) at[k] = 0; } return bytes(r); } } return bytes(mem_open(a[0])->copy()); });
    reg(K_MEM, "tolist", FN { args_none(a, "tolist"); return mem_values(a[0]); });
    reg(K_MEM, "hex", FN { args_kw(a, 0, 2, "hex", {"sep", "bytes_per_sep"}); static int id = intern("hex"); V f = getattr(mem_snap(a[0]), id); return call(f, Args{a.a + 1, a.n - 1, a.kw}); });
    reg(K_MEM, "release", FN { args_none(a, "release"); a[0].as<MemObj>()->release(); return V::Nil(); }); reg(K_MEM, "__enter__", FN { args_none(a, "__enter__"); mem_open(a[0]); return a[0]; }); reg(K_MEM, "__exit__", FN { a[0].as<MemObj>()->release(); return V::Nil(); });
    reg(K_MEM, "toreadonly", FN { args_none(a, "toreadonly"); auto m = mem_open(a[0]); return V(new MemObj(*m, m->off, m->n, m->step, true)); });
    reg(K_MEM, "cast", FN { args_kw(a, 0, 2, "cast", {"format", "shape"}); return mem_cast(a); });
}

// ---------- codecs ----------
[[noreturn]] static void bad_text(const V& cls, const std::string& enc, const V& obj, int64_t a, int64_t b, const std::string& why) { throw_exc(mkexc(cls, {str(enc), obj, V::Int(a), V::Int(b), str(why)})); }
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
    int64_t n = s.size(), run = d.at; bool half = d.er == "surrogatepass"; auto upto = [&](int64_t p) { d.out.append(s, run, p - run); };      // run: where what is right and not yet in d.out begins
    for (int64_t p = d.at; p < n;) {
        for (uint64_t w; p + 8 <= n; p += 8) { std::memcpy(&w, s.data() + p, 8); if (w &= 0x8080808080808080ull) { p += __builtin_ctzll(w) / 8; break; } } if (p >= n) break;
        unsigned char c = s[p]; if (c < 0x80) { ++p; continue; }
        int k = c >= 0xF0 && c < 0xF5 ? 3 : c >= 0xE0 && c < 0xF0 ? 2 : c >= 0xC2 && c < 0xE0 ? 1 : 0; if (!k) { upto(p); run = p + 1; d.fail(p, p + 1, "invalid start byte"); ++p; continue; }
        unsigned lo = c == 0xE0 ? 0xA0 : c == 0xF0 ? 0x90 : 0x80, hi = c == 0xED ? 0x9F : c == 0xF4 ? 0x8F : 0xBF; if (c == 0xED && half) hi = 0xBF;
        int i = 1; for (; i <= k && p + i < n; ++i) { unsigned char x = s[p + i]; if (x < lo || x > hi) break; lo = 0x80; hi = 0xBF; }
        if (i > k) p += k + 1; else { upto(p); run = p + i; d.fail(p, p + i, p + i >= n ? "unexpected end of data" : "invalid continuation byte"); p += i; }
    }
    upto(n);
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
    static const std::unordered_map<std::string, std::string> M = {{"unicodeescape", "unicode-escape"}, {"rawunicodeescape", "raw-unicode-escape"}, {"utf8", "utf-8"}, {"u8", "utf-8"}, {"utf", "utf-8"}, {"cp65001", "utf-8"}, {"ascii", "ascii"}, {"usascii", "ascii"}, {"us", "ascii"}, {"646", "ascii"}, {"ansix3.41968", "ascii"}, {"iso646us", "ascii"}, {"latin1", "latin-1"}, {"latin", "latin-1"}, {"l1", "latin-1"}, {"iso88591", "latin-1"}, {"88591", "latin-1"}, {"8859", "latin-1"}, {"cp819", "latin-1"}, {"utf8sig", "utf-8-sig"},
        {"utf16", "utf-16"}, {"u16", "utf-16"}, {"utf16le", "utf-16-le"}, {"utf16be", "utf-16-be"}, {"unicodelittleunmarked", "utf-16-le"}, {"unicodebigunmarked", "utf-16-be"}, {"utf32", "utf-32"}, {"u32", "utf-32"}, {"utf32le", "utf-32-le"}, {"utf32be", "utf-32-be"}};
    auto i = M.find(k); return i == M.end() ? "" : i->second;
}
static V codec_text;                               // _codecs._text: the encodings that a program registers
static const Hook* find_hook(const std::string& key) {
    auto i = hooks().find(key); if (i != hooks().end()) return &i->second;
    if (codec_text.set()) return nullptr; auto j = compiled().find("encodings." + key); if (j == compiled().end() || j->second.package) return nullptr;     // translated standard codec: idna, punycode
    if (auto p = compiled().find("encodings"); p != compiled().end()) p->second.get();      // the package first, so that it gets the name of the module
    V info = callm(j->second.get(), intern("getregentry")); return &(hooks()[key] = Hook{getattr(info, intern("encode")), getattr(info, intern("decode")), to_str(getattr(info, intern("name")))});
}
static V searched(const std::string& enc, const V& v, const std::string& er, bool back) {
    if (!codec_text.set()) raise(E_LookupError, "unknown encoding: " + enc); return callv(codec_text, str(enc), v, str(er), V::Bool(back));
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
        else if (e == 'N') { size_t z = q < n && s[q] == '{' ? s.find('}', q) : std::string::npos; if (z == std::string::npos || (int64_t)z == q + 1) { d.fail(p, z == std::string::npos ? (q < n && s[q] == '{' ? n : q) : z, "malformed \\N character escape"); q = z == std::string::npos ? (q < n && s[q] == '{' ? n : q) : z; } else {
            V m = V::Nil(), ch; if (V* u = modules().as<DictObj>()->get(str("unicodedata"))) m = *u; if (!m.is(K_MODULE)) raise(E_NotImplementedError, "decoding \\N{...} escapes is only supported by Viper in a program that imports unicodedata");
            try { ch = callm(m, intern("lookup"), str(s.substr(q + 1, z - q - 1))); } catch (PyExc& e) { if (!exc_match(e.v, E_KeyError)) throw; } q = z + 1; if (ch.set()) d.out += S(ch); else d.fail(p, q, "unknown Unicode character name"); } }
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
    else return searched(enc, b, er, true);
    return str(d.out);
    } catch (Resume& r) { d.at = r.at; }
}
// A host name that idna leaves as it is: ASCII, with labels of 1-63 letters (the last may be empty).
static bool plain_host(const std::string& s) {
    size_t from = 0; if (s.empty()) return false;
    for (size_t i = 0; i <= s.size(); ++i) { if (i < s.size() && s[i] != '.') continue; if (i - from > 63 || (i == from && i < s.size())) return false; from = i + 1; } return true;
}
static V codec_encode(const V& v, const std::string& enc, const std::string& er) {
    static bool idna = false;          // the codec has worked once: the first name goes through it, and loads encodings.idna
    const bool host = enc == "idna" && er == "strict" && v.is(K_STR) && v.as<StrObj>()->ascii() && plain_host(v.as<StrObj>()->s); if (host && idna) return bytes(v.as<StrObj>()->s);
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
    else if (auto h = find_hook(k)) { V e = h->enc, r = getitem(callv(e, v, str(er)), V::Int(0)); idna |= host; return r; }
    else { V r = searched(enc, v, er, false); idna |= host; return r; }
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
static const std::string& str_arg(const V& x, const char* fn, int i);
static std::string enc_arg(const Args& a, int i) { V e = a.opt(i, "encoding"); return !e.set() || e.none() ? "utf-8" : S(uw(e)); }
static std::string err_arg(const Args& a, int i) { V e = a.opt(i, "errors"); return !e.set() || e.none() ? "strict" : S(e); }
static std::string enc_canon(const std::string& e) {                   // as codecs.lookup(e).name; "" if unknown
    std::string k = enc_key(e), n = enc_native(k); if (n == "latin-1") return "iso8859-1"; if (!n.empty()) return n; if (auto m = charmap(k)) return m->name; auto h = find_hook(k); return h ? h->name : "";
}

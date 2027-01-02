// Operators, comparison, indexing, text formatting.
static ClassObj* super_kind(ClassObj* start, const V& self);
static std::string to_bytes(const V& v, const char* what = "bytes");
static bool not_index(const V& k) { static int ix = intern("__index__"); return !is_int(uw(k)) && !(k.is(K_INST) && class_lookup(k, ix)); }
static const char* OPSYM[] = {"+", "-", "*", "/", "//", "%", "** or pow()", "<<", ">>", "&", "|", "^", "@"};
static const char* OPN[] = {"add", "sub", "mul", "truediv", "floordiv", "mod", "pow", "lshift", "rshift", "and", "or", "xor", "matmul"};
static Big ipow(Big b, uint64_t e) { Big r = big_i(1); while (e) { if (e & 1) r = bmul(r, b); e >>= 1; if (e) b = bmul(b, b); } return r; }
static Big bshl(const Big& a, int64_t n) { Big r; r.neg = a.neg; r.d.assign(n / 32, 0); uint64_t c = 0; for (auto x : a.d) { c |= (uint64_t)x << (n % 32); r.d.push_back((uint32_t)c); c >>= 32; } if (c) r.d.push_back((uint32_t)c); trim(r); return r; }
static Big bbit(Op op, const Big& a, const Big& b) {
    if (op == AND && ((!a.neg && a.d.size() <= b.d.size()) || (!b.neg && b.d.size() <= a.d.size()))) {     // no longer than the shorter non-negative one
        const Big &p = !a.neg && a.d.size() <= b.d.size() ? a : b, &q = &p == &a ? b : a; Big r; r.d.resize(p.d.size()); uint64_t c = 1;
        for (size_t i = 0; i < p.d.size(); ++i) { uint32_t w = q.d[i]; if (q.neg) { c += (uint32_t)~w; w = (uint32_t)c; c >>= 32; } r.d[i] = p.d[i] & w; } trim(r); return r;
    }
    size_t n = std::max(a.d.size(), b.d.size()) + 1;
    auto tc = [n](const Big& x) { std::vector<uint32_t> r = x.d; r.resize(n); if (x.neg) { uint64_t c = 1; for (auto& w : r) { c += (uint32_t)~w; w = (uint32_t)c; c >>= 32; } } return r; };
    auto x = tc(a), y = tc(b); for (size_t i = 0; i < n; ++i) x[i] = op == AND ? x[i] & y[i] : op == OR ? x[i] | y[i] : x[i] ^ y[i];
    Big r; r.neg = x.back() >> 31; if (r.neg) { uint64_t c = 1; for (auto& w : x) { c += (uint32_t)~w; w = (uint32_t)c; c >>= 32; } } r.d = x; trim(r); return r;
}
static V cplx_op(Op op, const V& a, const V& b); static std::string cplx_repr(const V& v); static double cplx_abs(const V& v); static V cplx_neg(const V& v); static bool cplx_eq(const V& a, const V& b);      // rt_complex.inc
static std::string cplx_text(const V& v, char ty, int prec, bool alt, char sep, char sign, bool coerce);
struct DequeObj : Obj {
    std::vector<V> b; size_t h = 0, n = 0; int64_t maxlen = -1; uint64_t state = 0;      // the size of b is a power of two; state changes with every change of size
    DequeObj() : Obj(K_DEQUE) { gc_track(this); }
    void gc_visit(const Visitor& g) override { g(b); }
    void gc_clear() override { clear(); }
    V& at(size_t i) { return b[(h + i) & (b.size() - 1)]; }
    void grow() { if (n < b.size()) return; std::vector<V> c(b.empty() ? 8 : b.size() * 2); for (size_t i = 0; i < n; ++i) c[i] = std::move(at(i)); b.swap(c); h = 0; }
    void push(const V& v) { V x = v; ++state; if (!maxlen) return; if ((int64_t)n == maxlen) popleft(); grow(); ++n; at(n - 1) = std::move(x); }
    void pushleft(const V& v) { V x = v; ++state; if (!maxlen) return; if ((int64_t)n == maxlen) pop(); grow(); h = (h - 1) & (b.size() - 1); ++n; at(0) = std::move(x); }
    V pop() { V r = std::move(at(n - 1)); at(n - 1) = V(); --n; ++state; return r; }
    V popleft() { V r = std::move(at(0)); at(0) = V(); h = (h + 1) & (b.size() - 1); --n; ++state; return r; }
    std::vector<V> all() { std::vector<V> r; r.reserve(n); for (size_t i = 0; i < n; ++i) r.push_back(at(i)); return r; }
    void clear() { std::vector<V> c; b.swap(c); h = n = 0; ++state; }
    void set(const std::vector<V>& v) { clear(); for (auto& x : v) push(x); }
};
static int64_t len_deque(const V& v); static V deque_get(const V& v, const V& k); static void deque_set(const V& v, const V& k, const V& x); static void deque_del(const V& v, const V& k); static V deque_repeat(const V& v, int64_t k);      // rt_deque.inc
static V deque_copy(const V& v, const std::vector<V>& items); static V deque_add(const V& a, const V& b); static V deque_cmp(Cmp op, const V& a, const V& b); static std::string deque_repr(const V& v, const std::string& name, bool again); static void deque_extend(const V& self, const V& it, bool left);
static double pyfmod(double a, double b) { double r = std::fmod(a, b); if (r != 0) { if ((r < 0) != (b < 0)) r += b; } else r = std::copysign(0.0, b); return r; }
static V mkexc(const V& cls, std::vector<V> args);
[[noreturn]] static void too_far() {
#ifdef _WIN32
    throw PyExc(mkexc(E_OverflowError, {V::Int(34), str("Result too large")}));
#else
    throw PyExc(mkexc(E_OverflowError, {V::Int(34), str("Numerical result out of range")}));
#endif
}
static V num_op(Op op, const V& a, const V& b) {
    if (a.t == FLOAT || b.t == FLOAT) {
        double x = num(a), y = num(b);
        switch (op) {
            case ADD: return V::Flt(x + y); case SUB: return V::Flt(x - y); case MUL: return V::Flt(x * y);
            case DIV: if (y == 0) raise(E_ZeroDivisionError, "float division by zero"); return V::Flt(x / y);
            case MOD: if (y == 0) raise(E_ZeroDivisionError, "float modulo by zero"); return V::Flt(pyfmod(x, y));
            case FDIV: { if (y == 0) raise(E_ZeroDivisionError, "float floor division by zero"); double m = std::fmod(x, y), d = (x - m) / y; if (m != 0 && (m < 0) != (y < 0)) d -= 1; if (d != 0) { double f = std::floor(d); if (d - f > 0.5) f += 1; return V::Flt(f); } return V::Flt(std::copysign(0.0, x / y)); }
            case POW: if (x == 0 && y < 0 && std::isfinite(y)) raise(E_ZeroDivisionError, "0.0 cannot be raised to a negative power"); if (x < 0 && std::isfinite(x) && y != std::floor(y) && std::isfinite(y)) return cplx_op(POW, complex_(x, 0), V::Flt(y)); { double r = cm::pow(x, y); if (std::isinf(r) && std::isfinite(x) && std::isfinite(y)) too_far(); return V::Flt(r); }
            default: return V();
        }
    }
    bool sm = !a.is(K_BIG) && !b.is(K_BIG); int64_t x = sm ? small(a) : 0, y = sm ? small(b) : 0, r;
    if (a.t == BOOL && b.t == BOOL) { if (op == AND) return V::Bool(x & y); if (op == OR) return V::Bool(x | y); if (op == XOR) return V::Bool(x ^ y); }
    switch (op) {
        case ADD: if (sm && !__builtin_add_overflow(x, y, &r)) return V::Int(r); return from_big(badd(to_big(a), to_big(b)));
        case SUB: if (sm && !__builtin_sub_overflow(x, y, &r)) return V::Int(r); return from_big(badd(to_big(a), bneg(to_big(b))));
        case MUL: if (sm && !__builtin_mul_overflow(x, y, &r)) return V::Int(r); return from_big(bmul(to_big(a), to_big(b)));
        case DIV: {
            if (!truth(b)) raise(E_ZeroDivisionError, "division by zero");
            if (sm && std::llabs(x) < (1ll << 53) && std::llabs(y) < (1ll << 53)) return V::Flt((double)x / (double)y);
            Big A = to_big(a), B = to_big(b); if (A.d.empty()) return V::Flt(num_neg(b) ? -0.0 : 0.0);
            bool ng = A.neg != B.neg; A.neg = B.neg = false; int64_t sh = 66 - ((int64_t)bbits(A) - (int64_t)bbits(B));   // correctly rounded quotient
            if (sh > 0) A = bshl(A, sh); else B = bshl(B, -sh);
            Big q, m; bdivmod(A, B, q, m); if (!m.d.empty()) q.d[0] |= 1;
            double d = std::ldexp(bdbl(q), (int)-sh); if (std::isinf(d)) raise(E_OverflowError, "integer division result too large for a float"); return V::Flt(ng ? -d : d);
        }
        case FDIV: case MOD: {
            if (!truth(b)) raise(E_ZeroDivisionError, op == MOD ? "integer modulo by zero" : "integer division or modulo by zero");
            if (sm && !(x == INT64_MIN && y == -1)) { int64_t q = x / y, m = x % y; if (m && (m < 0) != (y < 0)) { --q; m += y; } return V::Int(op == MOD ? m : q); }
            Big q, m; bdivmod(to_big(a), to_big(b), q, m); return from_big(op == MOD ? m : q);
        }
        case POW: {
            if (num_neg(b)) { if (!truth(a)) raise(E_ZeroDivisionError, "0.0 cannot be raised to a negative power"); return V::Flt(cm::pow(num(a), num(b))); }
            if (b.is(K_BIG)) { if (sm || a.is(K_BIG)) raise(E_MemoryError); if (small(a) == 1 || small(a) == 0) return V::Int(small(a)); if (small(a) == -1) return V::Int(to_big(b).d[0] & 1 ? -1 : 1); raise(E_MemoryError); }
            return from_big(ipow(to_big(a), (uint64_t)small(b)));
        }
        case LSH: if (num_neg(b)) raise(E_ValueError, "negative shift count"); if (sm && y < 62 && x > -(1ll << (62 - y)) && x < (1ll << (62 - y))) return V::Int(x * (1ll << y)); if (!truth(a)) return V::Int(0); return from_big(bshl(to_big(a), index_of(b)));
        case RSH: { if (num_neg(b)) raise(E_ValueError, "negative shift count"); if (sm) return V::Int(x >> std::min<int64_t>(y, 63)); int64_t n = clamp_of(b); auto o = a.as<BigObj>(); auto& d = o->d; size_t w = (size_t)n / 32; int k = (int)(n % 32); if (!a.is(K_BIG) || w >= d.size()) return V::Int(num_neg(a) ? -1 : 0);
            Big q; q.neg = o->neg; bool lost = false; if (o->neg) { for (size_t i = 0; i < w; ++i) lost |= d[i] != 0; lost |= k && (d[w] << (32 - k)) != 0; }
            q.d.resize(d.size() - w); for (size_t i = w; i < d.size(); ++i) q.d[i - w] = (uint32_t)((i + 1 < d.size() ? (uint64_t)d[i + 1] << 32 | d[i] : d[i]) >> k); trim(q); if (lost) { q.neg = true; q = q.d.empty() ? big_i(-1) : badd(q, big_i(-1)); } return from_big(q); }
        case AND: case OR: case XOR: if (sm) return V::Int(op == AND ? x & y : op == OR ? x | y : x ^ y); return from_big(bbit(op, to_big(a), to_big(b)));
        default: return V();
    }
}
// V can be moved as plain bytes: taking out and putting in without one assignment per element.
// Moves n values to a lower place. The memmove of Windows is several times slower when the two areas overlap.
#ifndef __clang__
__attribute__((optimize("no-tree-loop-distribute-patterns")))
#endif
static void slide_(V* to, const V* from, size_t n) { struct Raw { uint64_t a, b; }; for (size_t i = 0; i < n; ++i) { Raw r; std::memcpy(&r, (const void*)(from + i), 16); std::memcpy((void*)(to + i), &r, 16); } }
#if defined(__x86_64__)
__attribute__((target("avx"))) static size_t slide_avx(V* to, const V* from, size_t n) {
    size_t i = 0; auto d = reinterpret_cast<float*>(to); auto s = reinterpret_cast<const float*>(from);
    for (; i + 8 <= n; i += 8, d += 32, s += 32) { __m256 a = _mm256_loadu_ps(s), b = _mm256_loadu_ps(s + 8), c = _mm256_loadu_ps(s + 16), e = _mm256_loadu_ps(s + 24); _mm256_storeu_ps(d, a); _mm256_storeu_ps(d + 8, b); _mm256_storeu_ps(d + 16, c); _mm256_storeu_ps(d + 24, e); }
    return i;
}
static void slide(V* to, const V* from, size_t n) { static const bool avx = __builtin_cpu_supports("avx"); size_t i = avx && n >= 16 ? slide_avx(to, from, n) : 0; slide_(to + i, from + i, n - i); }
#else
static void slide(V* to, const V* from, size_t n) { slide_(to, from, n); }
#endif
static V cut1(std::vector<V>& l, size_t i) { V old = std::move(l[i]); size_t n = l.size(); slide(&l[i], l.data() + i + 1, n - i - 1); new ((void*)&l[n - 1]) V(); l.pop_back(); return old; }
static std::vector<V> cut(std::vector<V>& l, size_t a, size_t k) { std::vector<V> gone(std::make_move_iterator(l.begin() + a), std::make_move_iterator(l.begin() + a + k)); size_t n = l.size(); slide(l.data() + a, l.data() + a + k, n - a - k); for (size_t i = n - k; i < n; ++i) new ((void*)&l[i]) V(); l.resize(n - k); return gone; }
static void put_in(std::vector<V>& l, size_t i, const V& x0) { V x = x0; l.emplace_back(); size_t n = l.size(); std::memmove((void*)(l.data() + i + 1), (void*)(l.data() + i), (n - 1 - i) * sizeof(V)); new ((void*)&l[i]) V(std::move(x)); }
static V repeat(const V& s, int64_t n) {
    if (n < 0) n = 0; int64_t whole; if (__builtin_mul_overflow(len(s), n, &whole) || whole > INT64_MAX / 32) raise(E_MemoryError); if (n == 1 && (s.is(K_STR) || s.is(K_TUPLE) || (s.is(K_BYTES) && !s.as<BytesObj>()->mut))) return s;
    if (s.is(K_STR) || s.is(K_BYTES)) { const std::string& x = s.is(K_STR) ? S(s) : s.as<BytesObj>()->s; std::string r; r.reserve(x.size() * n); for (int64_t i = 0; i < n; ++i) r += x; return s.is(K_STR) ? str(r) : bytes_like(s, r); }
    std::span<V> v = s.is(K_LIST) ? std::span<V>(L(s)) : std::span<V>(T(s).data(), T(s).size()); std::vector<V> r; r.reserve(v.size() * n); for (int64_t i = 0; i < n; ++i) r.insert(r.end(), v.begin(), v.end());
    return s.is(K_LIST) ? list(std::move(r)) : tuple(std::move(r));
}
static bool is_seqk(const V& v) { Kind k = v.kind(); return k == K_STR || k == K_BYTES || k == K_LIST || k == K_TUPLE; }
static V pct_bytes(const V& f, const V& args);
static bool set_like(Op op, const V& v) { return (op == OR || op == AND || op == SUB || op == XOR) && v.is(K_VIEW) && v.as<ViewObj>()->what != 1; }      // keys() or items(), with an operator of sets
static V builtin_op(Op op, const V& a, const V& b) {
    if (is_num(a) && is_num(b)) return num_op(op, a, b);
    if (a.is(K_CPLX) || b.is(K_CPLX)) { V r = cplx_op(op, a, b); if (r.set()) return r; }
    if (a.is(K_DEQUE) && op == ADD) return deque_add(a, b); if (op == MUL && a.is(K_DEQUE) && is_int(b)) return deque_repeat(a, index_of(b)); if (op == MUL && b.is(K_DEQUE) && is_int(a)) return deque_repeat(b, index_of(a));
    if (op == ADD && a.kind() == b.kind()) {
        if (a.is(K_STR)) { std::string r; r.reserve(S(a).size() + S(b).size()); r += S(a); r += S(b); return str(std::move(r)); }
        if (a.is(K_LIST)) { std::vector<V> r; r.reserve(L(a).size() + L(b).size()); r = L(a); r.insert(r.end(), L(b).begin(), L(b).end()); return list(std::move(r)); }
        if (a.is(K_TUPLE)) { auto &x = T(a), &y = T(b); auto r = TupleObj::make(x.size() + y.size()); std::copy(y.begin(), y.end(), std::copy(x.begin(), x.end(), r->v.begin())); return V(r); }
        if (a.is(K_BYTES)) return bytes_like(a, a.as<BytesObj>()->s + b.as<BytesObj>()->s);
    }
    if (op == MUL) {
        static int ix = intern("__index__"); auto times = [](const V& n) { return is_int(n) || (n.is(K_INST) && class_lookup(n, ix)); };
        if (is_seqk(a) && times(b)) { V n = as_int(b); return repeat(a, index_of(n)); } if (is_seqk(b) && times(a)) { V n = as_int(a); return repeat(b, index_of(n)); }
    }
    if (op == MOD && a.is(K_STR)) return pct_format(S(a), b);
    if (op == MOD && a.is(K_BYTES)) return pct_bytes(a, b);
    if (op == OR && a.is(K_DICT) && b.is(K_DICT)) { V r = dict(); merge_dict(r, a); merge_dict(r, b); return r; }
    if ((op == OR || op == AND || op == SUB || op == XOR)) {
        if (op == AND && a.is(K_VIEW) && a.as<ViewObj>()->what != 1 && !(b.is(K_SET) && len(b) > len(a)) && (b.is(K_SET) || (b.is(K_VIEW) && b.as<ViewObj>()->what != 1))) {
            const V *p = &a, *q = &b; if (b.is(K_VIEW) && len(b) > len(a)) std::swap(p, q); V r = set_(false); ForIter it(*q); V e; while (it.next(e)) if (contains(*p, e)) r.as<SetObj>()->add(e); return r;
        }
        V x = a, y = b; auto keys = [&](const V& v) { return set_like(op, v); };
        if (op == AND) if (bool l = keys(a); l != keys(b) && !(l ? b : a).is(K_SET)) { V r = set_(false); ForIter it(l ? b : a); V e; while (it.next(e)) if (contains(l ? a : b, e)) r.as<SetObj>()->add(e); return r; }
        if (keys(a) && !b.is(K_SET) && !keys(b)) y = mkset(iter(b), false); else if (keys(b) && !a.is(K_SET) && !keys(a)) x = mkset(iter(a), false);     // the other side: anything iterable
        if (keys(x)) x = mkset(x, false); if (keys(y)) { y = mkset(y, false); if (x.is(K_SET) && x.as<SetObj>()->frozen) x = mkset(x, false); }
        if (x.is(K_SET) && y.is(K_SET)) return set_op(op, x, y);
    }
    return V();
}
[[noreturn]] static void bad_op(Op op, const V& a, const V& b, bool inplace) {
    if (op == ADD && a.is(K_STR)) raise(E_TypeError, "can only concatenate str (not \"" + tname(b) + "\") to str");
    if (op == ADD && a.is(K_LIST)) raise(E_TypeError, "can only concatenate list (not \"" + tname(b) + "\") to list");
    if (op == ADD && a.is(K_TUPLE)) raise(E_TypeError, "can only concatenate tuple (not \"" + tname(b) + "\") to tuple");
    if (op == MUL && (is_seqk(a) || is_seqk(b))) raise(E_TypeError, "can't multiply sequence by non-int of type '" + tname(is_seqk(a) ? b : a) + "'");
    std::string s = OPSYM[op]; if (inplace) s = op == POW ? "**=" : s + "=";
    raise(E_TypeError, "unsupported operand type(s) for " + s + ": '" + tname(a) + "' and '" + tname(b) + "'");
}
[[noreturn]] static void none_called() { raise(E_TypeError, "'NoneType' object is not callable"); }
static bool dunder2(const V& a, int id, const V& b, V& out) {
    const V* f = class_lookup(a, id); if (!f) return false; if (f->none()) none_called();
    out = call_unbound(*f, a, b); return !(out.is(K_NOTIMPL));
}
static bool try_union(const V& a, const V& b, V& out); V generic_alias(const V& origin, const V& args);
static bool subscriptable(ClassObj* c);
static V try_binop(Op op, const V& a, const V& b) {
    if (op == OR && a.t != INT && b.t != INT) { V u; if (try_union(a, b, u)) return u; }      // X | Y as a type
    static int ids[13], rids[13]; static bool init = false;
    if (!init) { for (int i = 0; i < 13; ++i) { ids[i] = intern(std::string("__") + OPN[i] + "__"); rids[i] = intern(std::string("__r") + OPN[i] + "__"); } init = true; }
    bool ia = has_class(a), ib = has_class(b); V r;
    if (ia || ib) {
        if (set_like(op, a)) return builtin_op(op, a, b);
        bool rfirst = ia && ib && a.is(K_INST) && b.is(K_INST) && a.as<InstObj>()->c() != b.as<InstObj>()->c() && b.as<InstObj>()->c()->subof(a.as<InstObj>()->c());
        if (rfirst) { const V *p = class_lookup(b, rids[op]), *q = class_lookup(a, rids[op]); rfirst = p && (!q || p == q ? !q : !is_same(*p, *q)); }      // only when the subclass has its own version
        if (rfirst && dunder2(b, rids[op], a, r)) return r;
        if (ia && dunder2(a, ids[op], b, r)) return r;
        if (!rfirst && ib && dunder2(b, rids[op], a, r)) return r;
        if (op == MOD && uw(a).is(K_BYTES)) return pct_bytes(uw(a), uw(b).is(K_TUPLE) ? uw(b) : b);
        if (op == MOD && uw(a).is(K_STR)) return pct_format(S(a), uw(b).is(K_TUPLE) ? uw(b) : b);
        if (set_like(op, b)) return builtin_op(op, uw(a), b);
        const V &x = uw(a), &y = uw(b); if (&x != &a || &y != &b) { r = builtin_op(op, x, y); return ia && x.is(K_DEQUE) && r.set() ? deque_copy(a, r.as<DequeObj>()->all()) : r; }
        return op == MUL ? builtin_op(op, a, b) : V();
    }
    return builtin_op(op, a, b);
}
V binop(Op op, const V& a, const V& b) {
    if ((a.t == INT || a.t == FLOAT) && (b.t == INT || b.t == FLOAT)) { V r = num_op(op, a, b); if (r.set()) return r; }
    else if (op == ADD && a.is(K_STR) && b.is(K_STR)) return builtin_op(op, a, b);
    else if (op == MOD && (a.is(K_STR) || a.is(K_BYTES)) && uw(b).kind() != a.kind()) return builtin_op(op, a, uw(b).is(K_TUPLE) ? uw(b) : b);      // formatting comes before the other side's __rmod__
    if (op == ADD && b.is(K_MEM) && a.is(K_BYTES)) return binop(op, a, uw(b)); V r = try_binop(op, a, b); if (r.set()) return r;
    static int bu = intern("__buffer__"); if (op == ADD && a.is(K_BYTES) && b.is(K_INST) && class_lookup(b, bu)) return binop(op, a, uw(call_unbound(*class_lookup(b, bu), b, V::Int(0))));
    bad_op(op, a, b, false); return r; }
void iop(Op op, V& a, const V& b) {
    if ((a.t == INT || a.t == FLOAT) && (b.t == INT || b.t == FLOAT)) { a = binop(op, a, b); return; }
    if (a.t == OBJ) {
        if (op == ADD && a.is(K_STR) && b.is(K_STR)) {
            if (a.o->rc == 1) { a.as<StrObj>()->append(*b.as<StrObj>()); return; }
            a = str(S(a) + S(b)); return;
        }
        if (has_class(a)) { static int ids[13]; if (!ids[0]) for (int i = 0; i < 13; ++i) ids[i] = intern(std::string("__i") + OPN[i] + "__"); V r; if (dunder2(a, ids[op], b, r)) { a = r; return; } }
        const V& x = uw(a); const V& y = uw(b);
        if (x.is(K_DEQUE) && op == ADD) { deque_extend(x, b, false); return; }
        if (x.is(K_DEQUE) && op == MUL && is_int(y)) { V r = deque_repeat(x, index_of(y)); x.as<DequeObj>()->set(r.as<DequeObj>()->all()); return; }
        if (x.is(K_LIST) && op == ADD) { auto v = to_vec(b); L(x).insert(L(x).end(), v.begin(), v.end()); return; }
        if (static int bu = intern("__buffer__"); op == ADD && y.is(K_INST) && x.is(K_BYTES) && x.as<BytesObj>()->mut && class_lookup(y, bu)) { iop(op, a, uw(call_unbound(*class_lookup(y, bu), y, V::Int(0)))); return; }
        if (x.is(K_BYTES) && x.as<BytesObj>()->mut && op == ADD && y.is(K_BYTES)) { if (!y.as<BytesObj>()->s.empty()) x.as<BytesObj>()->resizing(); x.as<BytesObj>()->s.append(y.as<BytesObj>()->s); return; }
        if (x.is(K_BYTES) && x.as<BytesObj>()->mut && ((op == ADD && y.is(K_BYTES)) || (op == MUL && is_int(y)))) { V r = binop(op, x, y); x.as<BytesObj>()->resizing(); x.as<BytesObj>()->s = r.as<BytesObj>()->s; return; }
        if (x.is(K_LIST) && op == MUL && is_int(y)) { V r = repeat(x, index_of(y)); L(x).swap(L(r)); return; }
        if (x.is(K_DICT) && op == OR) { merge_dict(x, b); return; }
        if (x.is(K_SET) && !x.as<SetObj>()->frozen && (y.is(K_SET) || y.is(K_VIEW))) {
            if (op == OR) { set_update(x, y); return; }
            if (op == SUB && y.is(K_SET) && y.o != x.o) { V p = x, q = y; EACH_ENTRY(e, q.as<SetObj>()) p.as<SetObj>()->erase(e.k); return; }
            if (op == AND || op == SUB || op == XOR) { V r = set_op(op, x, y); auto s = x.as<SetObj>(); auto n = r.as<SetObj>(); s->tab.swap(n->tab); s->used = n->used; s->fill = n->fill; return; }
        }
    }
    V r = try_binop(op, a, b); if (!r.set()) bad_op(op, a, b, true); a = r;
}
V neg(const V& a) { if (a.is(K_CPLX)) return cplx_neg(a); if (a.t == INT && a.i != INT64_MIN) return V::Int(-a.i); if (a.t == FLOAT) return V::Flt(-a.f); if (is_int(a)) return from_big(bneg(to_big(a))); V r; if (user_dunder(a, "__neg__", r)) return r; if (&uw(a) != &a) return neg(uw(a)); raise(E_TypeError, "bad operand type for unary -: '" + tname(a) + "'"); }
V pos(const V& a) { if (a.is(K_CPLX)) return a; if (a.t == BOOL) return V::Int(a.b); if (is_num(a)) return a; V r; if (user_dunder(a, "__pos__", r)) return r; if (&uw(a) != &a) return pos(uw(a)); raise(E_TypeError, "bad operand type for unary +: '" + tname(a) + "'"); }
static bool warn_(const char* cat, const std::string& text);
V invert(const V& a) { if (a.t == BOOL) warn_("DeprecationWarning", "Bitwise inversion '~' on bool is deprecated and will be removed in Python 3.16. This returns the bitwise inversion of the underlying int object and is usually not what you expect from negating a bool. Use the 'not' operator for boolean negation or ~int(x) if you really want the bitwise inversion of the underlying int."); if (a.t == INT || a.t == BOOL) return V::Int(~small(a)); if (is_int(a)) return from_big(badd(bneg(to_big(a)), big_i(-1))); V r; if (user_dunder(a, "__invert__", r)) return r; if (&uw(a) != &a) return invert(uw(a)); raise(E_TypeError, "bad operand type for unary ~: '" + tname(a) + "'"); }

static bool cmp_ok(Cmp op, int c) { switch (op) { case LT: return c < 0; case LE: return c <= 0; case EQ: return c == 0; case NE: return c != 0; case GT: return c > 0; default: return c >= 0; } }
template <class C> static V seq_cmp(Cmp op, const C& a, const C& b) {
    if ((op == EQ || op == NE) && a.size() != b.size()) return V::Bool(op == NE);
    size_t i = 0; while (i < a.size() && i < b.size()) { V x = a[i], y = b[i]; if (!(is_same(x, y) || eq(x, y))) break; ++i; }
    if (i >= a.size() || i >= b.size()) return V::Bool(cmp_ok(op, a.size() < b.size() ? -1 : a.size() > b.size()));
    if (op == EQ) return V::Bool(false);
    if (op == NE) return V::Bool(true);
    return compare(op, a[i], b[i]);
}
static bool subset(const SetObj* a, const SetObj* b) { if (a->used > b->used) return false; EACH_ENTRY(e, a) if (b->find(e.k, e.h) < 0) return false; return true; }
// How deep values are inside each other, for what walks them without calling functions of the program. As much as CPython allows.
struct Nested { static int depth; explicit Nested(const char* what) { if (++depth > 3000) { --depth; raise(E_RecursionError, std::string("maximum recursion depth exceeded") + what); } } ~Nested() { --depth; } Nested(const Nested&) = delete; }; int Nested::depth = 0;
static int descriptor(const NativeObj* f); static bool slot_method(const V& v);     // rt_obj.inc
// The modules that are part of the interpreter in CPython; those that are extensions there, as on other systems, have a file.
static const std::unordered_set<std::string>& builtin_modules() {
    static const auto* N = new std::unordered_set<std::string>{
        "_abc", "_ast", "_bisect", "_blake2", "_codecs", "_codecs_cn", "_codecs_hk", "_codecs_iso2022", "_codecs_jp", "_codecs_kr", "_codecs_tw", "_collections", "_contextvars",
        "_csv", "_datetime", "_functools", "_heapq", "_imp", "_interpchannels", "_interpqueues", "_interpreters", "_io", "_json", "_locale", "_lsprof", "_md5", "_multibytecodec",
        "_opcode", "_operator", "_pickle", "_posixsubprocess", "_random", "_sha1", "_sha2", "_sha3", "_signal", "_sre", "_stat", "_statistics", "_string", "_struct", "_symtable",
        "_sysconfig", "_thread", "_tokenize", "_tracemalloc", "_typing", "_warnings", "_weakref", "_winapi", "array", "atexit", "binascii", "builtins", "cmath", "errno",
        "faulthandler", "gc", "itertools", "marshal", "math", "mmap", "msvcrt", "nt", "posix", "sys", "time", "winreg", "xxsubtype", "zlib"};
    return *N;
}
static bool same_fn(const V& a, const V& b) { return eq(a, b) || (a.is(K_NATIVE) && b.is(K_NATIVE) && a.as<NativeObj>()->fn == b.as<NativeObj>()->fn && !std::strcmp(a.as<NativeObj>()->name, b.as<NativeObj>()->name)); }     // C functions made at each look up
static V builtin_cmp(Cmp op, const V& a, const V& b) {
    if (is_num(a) && is_num(b)) { bool nan; int c = num_cmp(a, b, nan); if (nan) return V::Bool(op == NE); return V::Bool(cmp_ok(op, c)); }
    Kind ka = a.kind(), kb = b.kind();
    if ((ka == K_CPLX || kb == K_CPLX) && (op == EQ || op == NE) && (ka == kb || is_num(a) || is_num(b))) return V::Bool(cplx_eq(a, b) == (op == EQ));
    if (ka == kb) switch (ka) {
        case K_STR: { int c = S(a).compare(S(b)); return V::Bool(cmp_ok(op, c)); }
        case K_BYTES: return V::Bool(cmp_ok(op, a.as<BytesObj>()->s.compare(b.as<BytesObj>()->s)));
        case K_LIST: { Nested n(" in comparison"); return seq_cmp(op, L(a), L(b)); } case K_SLICE: { auto t = [](const V& v) { auto s = v.as<SliceObj>(); auto f = [](const V& x) { return x.set() ? x : V::Nil(); }; return std::vector<V>{f(s->a), f(s->b), f(s->s)}; }; return seq_cmp(op, t(a), t(b)); }
        case K_TUPLE: { Nested n(" in comparison"); return seq_cmp(op, T(a), T(b)); } case K_DEQUE: { Nested n(" in comparison"); return deque_cmp(op, a, b); }
        case K_DICT: if (op == EQ || op == NE) { Nested n(" in comparison"); auto x = a.as<DictObj>(), y = b.as<DictObj>(); bool e = x->live == y->live; if (e) for (size_t i = 0; i < x->es.size() && e; ++i) if (DictObj::E p = x->es[i]; p.k.set()) { int64_t j = y->find(p.k, p.h()); if (j < 0) { e = false; break; } V w = y->es[j].v; e = is_same(p.v, w) || eq(p.v, w); } return V::Bool(e == (op == EQ)); } break;
        case K_RANGE: if (op == EQ || op == NE) { auto x = a.as<RangeObj>(), y = b.as<RangeObj>(); bool e = x->n == y->n && (!x->n || (x->a == y->a && (x->n == 1 || x->s == y->s))); if (x->big() || y->big()) e = eq(r_len(x), r_len(y)) && (!x->n || (eq(r_start(x), r_start(y)) && (x->n == 1 || eq(r_step(x), r_step(y))))); return V::Bool(e == (op == EQ)); } break;
        case K_MEMBER: if (op == EQ || op == NE) return V::Bool((a.as<MemberObj>()->cls.o == b.as<MemberObj>()->cls.o && a.as<MemberObj>()->id == b.as<MemberObj>()->id) == (op == EQ)); break;      // vars(c) makes a new one each time
        case K_BOUND: if (op == EQ || op == NE) return V::Bool((is_same(a.as<BoundObj>()->self, b.as<BoundObj>()->self) && same_fn(a.as<BoundObj>()->fn, b.as<BoundObj>()->fn)) == (op == EQ)); break;
        default: break;
    }
    if ((ka == K_SET || ka == K_VIEW) && (kb == K_SET || kb == K_VIEW) && !(ka == K_VIEW && a.as<ViewObj>()->what == 1) && !(kb == K_VIEW && b.as<ViewObj>()->what == 1)) {
        if (ka == K_VIEW || kb == K_VIEW) {            // as CPython: sizes first, then one lookup for each element of one side
            int64_t p = len(a), q = len(b); auto in = [](const V& x, const V& y) { ForIter it(x); V e; while (it.next(e)) if (!contains(y, e)) return false; return true; };
            switch (op) { case EQ: return V::Bool(p == q && in(a, b)); case NE: return V::Bool(!(p == q && in(a, b))); case LE: return V::Bool(p <= q && in(a, b)); case LT: return V::Bool(p < q && in(a, b)); case GE: return V::Bool(p >= q && in(b, a)); case GT: return V::Bool(p > q && in(b, a)); }
        }
        V x = ka == K_SET ? a : mkset(a, false), y = kb == K_SET ? b : mkset(b, false); auto p = x.as<SetObj>(), q = y.as<SetObj>();
        switch (op) { case EQ: return V::Bool(p->used == q->used && subset(p, q)); case NE: return V::Bool(!(p->used == q->used && subset(p, q))); case LE: return V::Bool(subset(p, q)); case LT: return V::Bool(p->used < q->used && subset(p, q)); case GE: return V::Bool(subset(q, p)); case GT: return V::Bool(q->used < p->used && subset(q, p)); }
    }
    return V();
}
static bool own_ne(const V& v) { static int id = intern("__ne__"); return class_lookup(v, id) != nullptr; }      // else != is the opposite of its __eq__
V compare(Cmp op, const V& a, const V& b) {
    static const char* N[] = {"__lt__", "__le__", "__eq__", "__ne__", "__gt__", "__ge__"}; static int ids[6]; static bool init = false;
    if (!init) { for (int i = 0; i < 6; ++i) ids[i] = intern(N[i]); init = true; }
    static const Cmp SW[] = {GT, GE, EQ, NE, LT, LE};
    if (a.is(K_MEM) || b.is(K_MEM)) {
        for (int k = 0; k < 2; ++k) if (const V& o = k ? b : a; o.is(K_INST) && !mem_of(o).set()) { V r; const V& m = k ? a : b; int id = ids[k ? SW[op] : op]; if (dunder2(o, id, m, r)) return r; if (op == NE && !own_ne(o) && dunder2(o, ids[EQ], m, r)) return V::Bool(!truth(r)); }
        if (op != EQ && op != NE) raise(E_TypeError, "'" + std::string(op == LT ? "<" : op == LE ? "<=" : op == GT ? ">" : ">=") + "' not supported between instances of '" + tname(a) + "' and '" + tname(b) + "'");
        V x = mem_of(a), y = mem_of(b); return V::Bool((x.set() && y.set() ? mem_equal(x, y) : false) == (op == EQ));
    }
    bool ia = has_class(a), ib = has_class(b);
    if (ia || ib) {
        V r;
        bool rfirst = a.is(K_INST) && b.is(K_INST) && a.as<InstObj>()->c() != b.as<InstObj>()->c() && b.as<InstObj>()->c()->subof(a.as<InstObj>()->c());
        if (rfirst) { if (dunder2(b, ids[SW[op]], a, r)) return r; if (op == NE && !own_ne(b) && dunder2(b, ids[EQ], a, r)) return V::Bool(!truth(r)); }
        if (ia) { if (dunder2(a, ids[op], b, r)) return r; if (op == NE && !own_ne(a) && dunder2(a, ids[EQ], b, r)) return V::Bool(!truth(r)); }
        if (ib && !rfirst) { if (dunder2(b, ids[SW[op]], a, r)) return r; if (op == NE && !own_ne(b) && dunder2(b, ids[EQ], a, r)) return V::Bool(!truth(r)); }
        const V &x = uw(a), &y = uw(b); if (&x != &a || &y != &b) { r = builtin_cmp(op, x, y); if (r.set()) return r; }
    } else { V r = builtin_cmp(op, a, b); if (r.set()) return r; }
    if (op == EQ) return V::Bool(is_same(a, b));
    if (op == NE) return V::Bool(!is_same(a, b));
    static const char* SY[] = {"<", "<=", "==", "!=", ">", ">="};
    raise(E_TypeError, std::string("'") + SY[op] + "' not supported between instances of '" + tname(a) + "' and '" + tname(b) + "'");
}
bool truth_slow(const V& v) {
    if (v.t == FLOAT) return v.f != 0;
    switch (v.kind()) {
        case K_CPLX: return !cplx_eq(v, V::Int(0)); case K_STR: return !S(v).empty(); case K_BYTES: return !v.as<BytesObj>()->s.empty(); case K_LIST: return !L(v).empty(); case K_TUPLE: return !T(v).empty();
        case K_DICT: return v.as<DictObj>()->live != 0; case K_SET: return v.as<SetObj>()->used != 0; case K_RANGE: return v.as<RangeObj>()->n != 0; case K_VIEW: return len(v) != 0;
        case K_MEM: return mem_len(v) != 0; case K_DEQUE: return len_deque(v) != 0;
        case K_INST: { V r; if (user_dunder(v, "__bool__", r)) { if (r.t != BOOL) raise(E_TypeError, "__bool__ should return bool, returned " + tname(r)); return r.b; } static int ln = intern("__len__"); if (class_lookup(v, ln)) return len(v) != 0; const V& p = uw(v); return &p == &v ? true : truth(p); }
        case K_CLASS: if (v.as<ClassObj>()->meta.set()) { V r; if (user_dunder(v, "__bool__", r)) { if (r.t != BOOL) raise(E_TypeError, "__bool__ should return bool, returned " + tname(r)); return r.b; } static int ln = intern("__len__"); if (class_lookup(v, ln)) return len(v) != 0; } return true;
        case K_NOTIMPL: warn_("DeprecationWarning", "NotImplemented should not be used in a boolean context"); return true;
        default: return v.t != UNDEF;
    }
}
int64_t len(const V& v) {
    switch (v.kind()) {
        case K_STR: return v.as<StrObj>()->len; case K_BYTES: return (int64_t)v.as<BytesObj>()->s.size(); case K_LIST: return (int64_t)L(v).size(); case K_TUPLE: return (int64_t)T(v).size();
        case K_DICT: return v.as<DictObj>()->live; case K_SET: return v.as<SetObj>()->used; case K_RANGE: if (v.as<RangeObj>()->n < 0) too_large(); return v.as<RangeObj>()->n; case K_VIEW: return v.as<ViewObj>()->d.as<DictObj>()->live;
        case K_MEM: return mem_len(v); case K_DEQUE: return len_deque(v);
        case K_INST: case K_CLASS: { V r; if (user_dunder(v, "__len__", r)) { const V k = as_int(r); if (k.t == INT ? k.i < 0 : num_neg(k)) raise(E_ValueError, "__len__() should return >= 0"); if (k.t != INT) raise(E_OverflowError, "cannot fit 'int' into an index-sized integer"); return k.i; } const V& p = uw(v); if (&p != &v && p.t == OBJ) return len(p); break; }
        default: break;
    }
    raise(E_TypeError, "object of type '" + tname(v) + "' has no len()");
}
static void slice_idx(const SliceObj* s, int64_t n, int64_t& a, int64_t& st, int64_t& cnt, int64_t* end = nullptr) {
    const char* m = "slice indices must be integers or None or have an __index__ method";
    st = s->s.none() ? 1 : clamp_of(s->s, m); if (!st) raise(E_ValueError, "slice step cannot be zero"); if (st == INT64_MIN) ++st;
    auto fix = [&](const V& v, int64_t def) { if (v.none()) return def; int64_t i = clamp_of(v, m); if (i < 0) { i = i < -n ? -1 : i + n; if (i < 0) return st < 0 ? (int64_t)-1 : (int64_t)0; return i; } return i >= n ? (st < 0 ? n - 1 : n) : i; };
    a = fix(s->a, st < 0 ? n - 1 : 0); int64_t b = fix(s->b, st < 0 ? -1 : n); if (end) *end = b;
    cnt = st > 0 ? (a < b ? (b - a - 1) / st + 1 : 0) : (b < a ? (a - b - 1) / (-st) + 1 : 0);
}
// For what can change size: the ends may be objects whose __index__() does it, so they become numbers first.
template <class C> static void slice_of(const SliceObj* s, const C& l, int64_t& a, int64_t& st, int64_t& n) {
    V t; if (s->a.is(K_INST) || s->b.is(K_INST) || s->s.is(K_INST)) { auto f = [](const V& v) { return v.none() ? v : V::Int(clamp_of(v, "slice indices must be integers or None or have an __index__ method")); }; t = slice(f(s->a), f(s->b), f(s->s)); s = t.as<SliceObj>(); }
    slice_idx(s, (int64_t)l.size(), a, st, n);
}
template <class C> static C pick(const C& v, int64_t a, int64_t st, int64_t n) { C r; if (st == 1) { if (n > 0) r.assign(v.begin() + a, v.begin() + a + n); return r; } for (int64_t i = 0; i < n; ++i) r.push_back(v[a + i * st]); return r; }
static V range_cut(const RangeObj* r, const SliceObj* s) {              // r[s] when the length does not fit 64 bits
    V n = r->N, z = V::Int(0), st = s->s.none() ? V::Int(1) : as_int(s->s); if (!truth(st)) raise(E_ValueError, "slice step cannot be zero"); bool up = gt(st, z);
    V lo = up ? z : V::Int(-1), hi = up ? n : sub(n, V::Int(1)); auto fix = [&](const V& v, const V& def) { if (v.none()) return def; V i = as_int(v); if (lt(i, z)) i = add(i, n); return lt(i, lo) ? lo : gt(i, hi) ? hi : i; };
    V a = fix(s->a, up ? lo : hi), b = fix(s->b, up ? hi : lo); return range_v(r_at(r, a), r_at(r, b), mul(r->C, st));
}
V getitem_slow(const V& c, const V& k0) {
    if (k0.t == INT && c.is(K_TUPLE)) { auto& v = c.as<TupleObj>()->v; const int64_t n = (int64_t)v.size(), i = k0.i < 0 ? k0.i + n : k0.i; if (i >= 0 && i < n) return v[i]; }
    if (k0.is(K_STR) && c.is(K_DICT)) if (V* x = c.as<DictObj>()->get(k0)) return *x;
    if (c.is(K_INST)) {
        static int gid = intern("__getitem__"), mid = intern("__missing__"); const V* f = class_lookup(c, gid); if (f) return call_unbound(*f, c, k0);
        const V& p = uw(c); if (&p != &c) { if (p.is(K_DICT)) { V* x = p.as<DictObj>()->get(k0); if (x) return *x; f = class_lookup(c, mid); if (f) return call_unbound(*f, c, k0); raise_key(k0); } return getitem_slow(p, k0); }
        raise(E_TypeError, "'" + tname(c) + "' object is not subscriptable");
    }
    if (c.is(K_CLASS)) { static int gid = intern("__getitem__"), cid = intern("__class_getitem__"); const V* f = class_lookup(c, gid); if (f) return call_unbound(*f, c, k0); V m; if (const V* g = c.as<ClassObj>()->lookup(cid); g && g->none()) raise(E_TypeError, "type '" + c.as<ClassObj>()->name + "' is not subscriptable"); if (c.as<ClassObj>()->lookup(cid) || (c.as<ClassObj>()->meta.set() && class_lookup(c, cid))) return try_getattr(c, cid, m) ? callv(m, k0) : V(); if (subscriptable(c.as<ClassObj>())) return generic_alias(c, k0); raise(E_TypeError, "type '" + (c.as<ClassObj>()->tp_name ? c.as<ClassObj>()->tp_name : c.as<ClassObj>()->name) + "' is not subscriptable"); }  // list[int]
    if (c.is(K_DICT)) { V* x = c.as<DictObj>()->get(k0); if (!x) raise_key(k0); return *x; }
    if (c.is(K_MEM)) return mem_get(c, k0); if (c.is(K_DEQUE)) return deque_get(c, k0);
    const V& k = uw(k0);
    if (k.is(K_SLICE) && (is_seqk(c) || c.is(K_RANGE))) {
        if (c.is(K_RANGE) && c.as<RangeObj>()->n < 0) return range_cut(c.as<RangeObj>(), k.as<SliceObj>());
        int64_t a, st, n, b; if (c.is(K_LIST)) slice_of(k.as<SliceObj>(), L(c), a, st, n); else if (c.is(K_BYTES)) slice_of(k.as<SliceObj>(), c.as<BytesObj>()->s, a, st, n); else slice_idx(k.as<SliceObj>(), len(c), a, st, n, &b);
        switch (c.kind()) {
            case K_LIST: return list(pick(L(c), a, st, n)); case K_TUPLE: { auto r = TupleObj::make((size_t)std::max<int64_t>(n, 0)); for (int64_t i = 0; i < n; ++i) r->v[i] = T(c)[a + i * st]; return V(r); } case K_BYTES: return bytes_like(c, pick(c.as<BytesObj>()->s, a, st, n));
            case K_RANGE: { auto r = c.as<RangeObj>(); return range_v(r_at(r, V::Int(a)), r_at(r, V::Int(b)), mul(r_step(r), V::Int(st))); }
            default: { auto s = c.as<StrObj>(); if (st == 1) return str(substr_u(s, a, a + n)); if (s->ascii()) return str(pick(s->s, a, st, n)); auto u = cps(s->s); std::string o; for (int64_t i = 0; i < n; ++i) put_u8(o, u[a + i * st]); return str(o); }
        }
    }
    if (is_seqk(c) || c.is(K_RANGE)) {
        auto tn = [&] { return c.is(K_STR) ? std::string("string") : c.is(K_RANGE) ? std::string("range object") : tname(c); };
        if (not_index(k)) raise(E_TypeError, (c.is(K_STR) ? "string indices must be integers, not '" + tname(k) + "'" : c.is(K_BYTES) ? std::string(c.as<BytesObj>()->mut ? "bytearray" : "byte") + " indices must be integers or slices, not " + tname(k) : tname(c) + " indices must be integers or slices, not " + tname(k)));
        if (c.is(K_RANGE) && c.as<RangeObj>()->n < 0) { V x = as_int(k), N = c.as<RangeObj>()->N; if (lt(x, V::Int(0))) x = add(x, N); if (lt(x, V::Int(0)) || ge(x, N)) raise(E_IndexError, "range object index out of range"); return r_at(c.as<RangeObj>(), x); }
        if (c.is(K_RANGE) && as_int(k).is(K_BIG)) raise(E_IndexError, "range object index out of range");
        int64_t i = item_of(k), n = len(c); if (i < 0) i += n; if (i < 0 || i >= n) raise(E_IndexError, c.is(K_BYTES) && !c.as<BytesObj>()->mut ? "index out of range" : tn() + " index out of range");
        switch (c.kind()) {
            case K_LIST: return L(c)[i]; case K_TUPLE: return T(c)[i]; case K_BYTES: return V::Int((unsigned char)c.as<BytesObj>()->s[i]); case K_RANGE: return r_at(c.as<RangeObj>(), V::Int(i));
            default: { auto s = c.as<StrObj>(); if (s->ascii()) return chr_v((unsigned char)s->s[i]); size_t p = s->off(i); return chr_v(get_u8(s->s, p)); }
        }
    }
    raise(E_TypeError, "'" + tname(c) + "' object is not subscriptable");
}
void setitem_slow(const V& c, const V& k0, const V& v) {
    if (has_class(c)) { static int id = intern("__setitem__"); const V* f = class_lookup(c, id); if (f) { V a[] = {c, k0, v}; call(*f, Args{a, 3, nullptr}); return; } const V& p = uw(c); if (&p != &c) { setitem_slow(p, k0, v); return; } }
    if (c.is(K_DICT)) { c.as<DictObj>()->put(k0, v); return; }
    const V& k = uw(k0);
    if (c.is(K_LIST)) {
        auto& l = L(c);
        if (k.is(K_SLICE)) {
            int64_t a, st, n; slice_of(k.as<SliceObj>(), l, a, st, n); std::vector<V> src; try { src = to_vec(v); } catch (PyExc& e) { if (not_iterable(e, v)) raise(E_TypeError, "must assign iterable to extended slice"); throw; } slice_of(k.as<SliceObj>(), l, a, st, n);
            if (st == 1) { std::vector<V> old(l.begin() + a, l.begin() + a + n); l.erase(l.begin() + a, l.begin() + a + n); l.insert(l.begin() + a, src.begin(), src.end()); return; }
            if ((int64_t)src.size() != n) raise(E_ValueError, "attempt to assign sequence of size " + std::to_string(src.size()) + " to extended slice of size " + std::to_string(n));
            for (int64_t i = 0; i < n; ++i) l[a + i * st] = src[i];
            return;
        }
        if (not_index(k)) raise(E_TypeError, "list indices must be integers or slices, not " + tname(k));
        int64_t i = item_of(k), n = (int64_t)l.size(); if (i < 0) i += n; if (i < 0 || i >= n) raise(E_IndexError, "list assignment index out of range"); V old = std::move(l[i]); l[i] = v; return;
    }
    if (c.is(K_MEM)) return mem_set(c, k, v); if (c.is(K_DEQUE)) return deque_set(c, k, v);
    if (c.is(K_BYTES) && c.as<BytesObj>()->mut && k.is(K_SLICE)) {
        static int ix = intern("__index__"), in = intern("__int__"), fl = intern("__float__"); const V& u = uw(v); std::string x; auto o = c.as<BytesObj>(); int64_t a, st, n;
        if (u.is(K_BYTES)) x = u.as<BytesObj>()->s; else { if (is_num(u) || u.is(K_CPLX) || u.is(K_STR) || (v.is(K_INST) && (class_lookup(v, ix) || class_lookup(v, in) || class_lookup(v, fl)))) raise(E_TypeError, "can assign only bytes, buffers, or iterables of ints in range(0, 256)"); x = to_bytes(v, "byte"); }
        slice_of(k.as<SliceObj>(), o->s, a, st, n);
        if (st == 1) { if ((int64_t)x.size() != n) o->resizing(); o->s.replace(a, n, x); return; }
        if (x.empty()) return delitem(c, k);          // as CPython does: nothing in place of some items removes them
        if ((int64_t)x.size() != n) raise(E_ValueError, "attempt to assign bytes of size " + std::to_string(x.size()) + " to extended slice of size " + std::to_string(n));
        for (int64_t i = 0; i < n; ++i) o->s[a + i * st] = x[i]; return;
    }
    if (c.is(K_BYTES) && c.as<BytesObj>()->mut) { auto& s = c.as<BytesObj>()->s; if (not_index(k)) raise(E_TypeError, "bytearray indices must be integers or slices, not " + tname(k)); int64_t i = item_of(k); char x = byte_of(v); int64_t n = (int64_t)s.size(); if (i < 0) i += n; if (i < 0 || i >= n) raise(E_IndexError, "bytearray index out of range"); s[i] = x; return; }
    raise(E_TypeError, "'" + tname(c) + "' object does not support item assignment");
}
static void index_type(const V& c, const V& k0) { if (not_index(k0)) raise(E_TypeError, tname(c) + " indices must be integers or slices, not " + tname(k0)); }
void delitem(const V& c, const V& k0) {
    if (c.is(K_MEM)) raise(E_TypeError, c.as<MemObj>()->ro ? "cannot modify read-only memory" : "cannot delete memory");
    if (c.is(K_BYTES) && c.as<BytesObj>()->mut) {
        auto& s = c.as<BytesObj>()->s;
        if (k0.is(K_SLICE)) { int64_t a, st, n; slice_of(k0.as<SliceObj>(), s, a, st, n); if (n <= 0) return; c.as<BytesObj>()->resizing(); if (st < 0) { a += (n - 1) * st; st = -st; } if (st == 1) { s.erase(a, n); return; } size_t w = a; for (int64_t i = a, j = 0; i < (int64_t)s.size(); ++i) if (j < n && i == a + j * st) ++j; else s[w++] = s[i]; s.resize(w); return; }
        index_type(c, k0); int64_t i = item_of(k0), n = (int64_t)s.size(); if (i < 0) i += n; if (i < 0 || i >= n) raise(E_IndexError, "bytearray index out of range"); c.as<BytesObj>()->resizing(); s.erase(i, 1); return;
    }
    if (has_class(c)) { static int id = intern("__delitem__"); const V* f = class_lookup(c, id); if (f) { call_unbound(*f, c, k0); return; } const V& p = uw(c); if (&p != &c) { delitem(p, k0); return; } }
    if (c.is(K_DICT)) { if (!c.as<DictObj>()->erase(k0)) raise_key(k0); return; }
    if (c.is(K_DEQUE)) return deque_del(c, k0);
    if (c.is(K_LIST)) {
        auto& l = L(c);
        if (k0.is(K_SLICE)) { int64_t a, st, n; slice_of(k0.as<SliceObj>(), l, a, st, n); if (n <= 0) return; if (st < 0) { a += (n - 1) * st; st = -st; } if (st == 1) { auto gone = cut(l, a, n); return; } std::vector<V> keep, gone; int64_t nx = a, j = 0; for (int64_t i = 0; i < (int64_t)l.size(); ++i) if (j < n && i == nx) { gone.push_back(l[i]); nx += st; ++j; } else keep.push_back(l[i]); l.swap(keep); return; }
        index_type(c, k0); int64_t i = item_of(k0), n = (int64_t)l.size(); if (i < 0) i += n; if (i < 0 || i >= n) raise(E_IndexError, "list assignment index out of range"); V old = cut1(l, i); return;
    }
    V ix; raise(E_TypeError, "'" + tname(c) + "' object " + (is_num(c) || c.none() || !(is_int(uw(k0)) || user_dunder(k0, "__index__", ix)) ? "does not" : "doesn't") + " support item deletion");
}
bool contains(const V& c, const V& x) {
    if (c.is(K_MEM)) return contains(mem_values(c), x);
    switch (c.kind()) {
        case K_STR: if (!uw(x).is(K_STR)) raise(E_TypeError, "'in <string>' requires string as left operand, not " + tname(x)); return find_in(S(c), S(uw(x))) != std::string::npos;
        case K_BYTES: { const V& y = uw(x); if (y.is(K_BYTES)) return find_in(c.as<BytesObj>()->s, y.as<BytesObj>()->s) != std::string::npos; static int ix = intern("__index__"); if (!is_int(y) && !(x.is(K_INST) && class_lookup(x, ix))) raise(E_TypeError, "a bytes-like object is required, not '" + tname(x) + "'"); V bn; try { bn = as_int(x); } catch (PyExc&) { raise(E_TypeError, "a bytes-like object is required, not '" + tname(x) + "'"); } char b = byte_of(bn); return c.as<BytesObj>()->s.find(b) != std::string::npos; }
        case K_LIST: { for (size_t i = 0; i < L(c).size(); ++i) { V y = L(c)[i]; if (is_same(y, x) || eq(y, x)) return true; } return false; }
        case K_TUPLE: for (auto& y : T(c)) if (is_same(y, x) || eq(y, x)) return true; return false;
        case K_DICT: return c.as<DictObj>()->get(x) != nullptr; case K_SET: return c.as<SetObj>()->has(x);
        case K_RANGE: if (is_int(x)) {
            auto r = c.as<RangeObj>(); if (r->big()) { V d = sub(pos(x), r->A); if (truth(binop(MOD, d, r->C))) return false; d = fdiv(d, r->C); return ge(d, V::Int(0)) && lt(d, r->N); }
            if (x.is(K_BIG)) return false; __int128 d = (__int128)small(x) - r->a; return d % r->s == 0 && d / r->s >= 0 && d / r->s < r->n; } break;
        case K_VIEW: if (c.as<ViewObj>()->what == 0) return contains(c.as<ViewObj>()->d, x); if (c.as<ViewObj>()->what == 2) { const V& p = uw(x); if (!p.is(K_TUPLE) || T(p).size() != 2) return false; V k = T(p)[0], w = T(p)[1]; V* f = c.as<ViewObj>()->d.as<DictObj>()->get(k); if (!f) return false; V g = *f; return is_same(g, w) || eq(g, w); } break;
        case K_INST: case K_CLASS: { static int id = intern("__contains__"), iid = intern("__iter__"); const V* f = class_lookup(c, id); if (f && f->none()) raise(E_TypeError, "'" + tname(c) + "' object is not a container"); if (f) return truth(call_unbound(*f, c, x)); const V& p = uw(c); if (&p != &c && (p.is(K_STR) || p.is(K_BYTES) || p.is(K_LIST) || p.is(K_TUPLE) || p.is(K_DICT) || p.is(K_SET) || !class_lookup(c, iid))) return contains(p, x); break; }
        default: break;
    }
    V each; try { each = iter(c); } catch (PyExc& e) { if (!exc_match(e.v, E_TypeError)) throw; }
    if (!each.set()) raise(E_TypeError, "argument of type '" + tname(c) + "' is not iterable");
    ForIter it(each); V y; while (it.next(y)) if (is_same(y, x) || eq(y, x)) return true; return false;
}

// ---------- str / repr / format ----------
// What belongs to a thread. `own` is that of the thread that has the global lock: on Windows a thread_local variable costs a hundred instructions each time.
struct Bare { Obj* o; int id; };
struct Own { V *context, *loop; Bare bare; struct ReprGuard* shown; }; static Own own{}; static thread_local Own own_away{};      // own_away: while it does not have the lock
struct ReprGuard { Obj* o; ReprGuard* up; bool again = false; static inline ReprGuard*& top = own.shown; explicit ReprGuard(Obj* x) : o(x), up(top) { for (auto g = up; g && !again; g = g->up) again = g->o == x; top = this; } ~ReprGuard() { top = up; } };      // what this thread is showing
template <class C> static std::string join_repr(const C& v) { std::string s; for (size_t i = 0; i < v.size(); ++i) { if (i) s += ", "; V k = v[i]; s += repr(k); } return s; }
static std::string addr(const V& v) {
    char b[18] = {'0', 'x'}; uint64_t p = (uintptr_t)v.o; const bool win = sizeof(long) == 4; int n = 16; if (!win) for (n = 1; n < 16 && p >> 4 * n; ++n) {}
    for (int i = n; i--; p >>= 4) b[2 + i] = (win ? "0123456789ABCDEF" : "0123456789abcdef")[p & 15]; return std::string(b, 2 + n);
}      // as printf("%p") of the system
static std::string file_repr(const V& f);
static std::string class_text(ClassObj* c, const char* before = "<class '", const char* after = "'>") {
    std::string s = before; if (!((c->builtin && !c->module.set()) || (c->module.is(K_STR) && c->module.as<StrObj>()->s == "builtins"))) { if (c->module.is(K_STR)) s += c->module.as<StrObj>()->s; else s += c->module.set() ? to_str(c->module) : main_name; s += '.'; }
    s += c->qual.empty() ? c->name : c->qual; s += after; return s;
}
static std::string object_text(ClassObj* c, const V& v) { std::string s = class_text(c, "<", " object at "); s += addr(v); s += '>'; return s; }      // object.__repr__()
static bool is_getset(const V& m);
[[noreturn]] static void not_translated(const V& m, const std::string& what);
std::string repr(const V& v) {
    switch (v.t) { case NONE: return "None"; case BOOL: return v.b ? "True" : "False"; case INT: return std::to_string(v.i); case FLOAT: return float_repr(v.f); case UNDEF: return "<undef>"; default: break; }
    ReprGuard g(v.o); Kind k = v.kind(); Nested deeper(" while getting the repr of an object");
    switch (k) {
        case K_FILE: return file_repr(v);
        case K_DEQUE: return deque_repr(v, "deque", g.again); case K_STR: return str_repr(S(v)); case K_BIG: return int_str(v); case K_CPLX: return cplx_repr(v);
        case K_BYTES: return v.as<BytesObj>()->mut ? "bytearray(" + bytes_repr(v.as<BytesObj>()->s) + ")" : bytes_repr(v.as<BytesObj>()->s);
        case K_LIST: return g.again ? "[...]" : "[" + join_repr(L(v)) + "]"; case K_TUPLE: return g.again ? "(...)" : "(" + join_repr(T(v)) + (T(v).size() == 1 ? ",)" : ")");
        case K_DICT: { if (g.again) return "{...}"; std::string s = "{"; bool first = true; auto d = v.as<DictObj>(); for (size_t i = 0; i < d->es.size(); ++i) if (DictObj::E e = d->es[i]; e.k.set()) { if (!first) s += ", "; first = false; s += repr(e.k) + ": " + repr(e.v); } return s + "}"; }
        case K_SET: { auto o = v.as<SetObj>(); if (g.again) return o->frozen ? "frozenset(...)" : "set(...)"; if (!o->used) return o->frozen ? "frozenset()" : "set()"; std::string s; EACH_ENTRY(e, o) { if (!s.empty()) s += ", "; s += repr(e.k); } return o->frozen ? "frozenset({" + s + "})" : "{" + s + "}"; }
        case K_RANGE: { auto r = v.as<RangeObj>(); V st = r_step(r); return "range(" + repr(r_start(r)) + ", " + repr(r_stop(r)) + (st.t == INT && st.i == 1 ? "" : ", " + repr(st)) + ")"; }
        case K_SLICE: { auto s = v.as<SliceObj>(); return "slice(" + repr(s->a) + ", " + repr(s->b) + ", " + repr(s->s) + ")"; }
        case K_FUNC: { V q; if (v.as<FuncObj>()->nobind) return "<built-in function " + std::string(v.as<FuncObj>()->fi->name) + ">"; static int id = intern("__qualname__"); V* p = v.as<FuncObj>()->own.get(id); return "<function " + (p ? to_str(*p) : std::string(v.as<FuncObj>()->fi->qual)) + " at " + addr(v) + ">"; }
        case K_NATIVE: if (int d = descriptor(v.as<NativeObj>())) return std::string(d == 2 ? "<slot wrapper '" : "<method '") + v.as<NativeObj>()->name + "' of '" + static_cast<ClassObj*>(v.as<NativeObj>()->owner)->name + "' objects>"; return std::string("<built-in function ") + v.as<NativeObj>()->name + ">";
        case K_MEM: return (v.as<MemObj>()->open ? "<memory at " : "<released memory at ") + addr(v) + ">";
        case K_MEMBER: return (is_getset(v) ? "<attribute '" : "<member '") + name_str(v.as<MemberObj>()->id) + "' of '" + v.as<MemberObj>()->cls.as<ClassObj>()->name + "' objects>";
        case K_BOUND: { auto b = v.as<BoundObj>(); if (slot_method(v)) return "<method-wrapper '" + std::string(b->fn.as<NativeObj>()->name) + "' of " + tname(b->self) + " object at " + addr(b->self) + ">"; if (b->c_method()) return "<built-in method " + std::string(b->fn.as<NativeObj>()->name) + " of " + tname(b->self) + " object at " + addr(b->self) + ">"; static int id = intern("__qualname__"); V q; return "<bound method " + (try_getattr(b->fn, id, q) ? to_str(q) : std::string("?")) + " of " + repr(b->self) + ">"; }
        case K_SUPER: { auto s = v.as<SuperObj>(); std::string n; if (!s->self.none()) { auto c = super_kind(s->cls.as<ClassObj>(), s->self); n = c ? c->name : tname(s->self); } return "<super: <class '" + s->cls.as<ClassObj>()->name + "'>, " + (s->self.none() ? "NULL>" : "<" + n + " object>>"); }
        case K_CLASS: { V r; if (user_dunder(v, "__repr__", r)) return to_str(r); return class_text(v.as<ClassObj>()); }
        case K_NOTIMPL: return "NotImplemented"; case K_ELLIPSIS: return "Ellipsis"; case K_MODULE: { if (v.as<ModuleObj>()->absent) not_translated(v, ""); static int fi = intern("__file__"); V f; std::string s = "<module '" + v.as<ModuleObj>()->name + "'"; if (try_getattr(v, fi, f) && f.is(K_STR)) return s + " from " + repr(f) + ">"; const auto& n = v.as<ModuleObj>()->name; return s + (builtin_modules().count(n) ? " (built-in)>" : ">"); }
        case K_VIEW: { static const char* N[] = {"dict_keys([", "dict_values([", "dict_items(["}; return g.again ? "..." : (v.as<ViewObj>()->od ? "o" : "") + std::string(N[v.as<ViewObj>()->what]) + join_repr(to_vec(v)) + "])"; }
        case K_INST: {
            V r; if (user_dunder(v, "__repr__", r)) { if (!uw(r).is(K_STR)) raise(E_TypeError, "__repr__ returned non-string (type " + tname(r) + ")"); return S(uw(r)); }
            auto c = v.as<InstObj>()->c(); const V& p = v.as<InstObj>()->payload;
            if (c->is_exc) return c->name + "(" + join_repr(T(p)) + ")";
            if (p.is(K_DEQUE)) return deque_repr(p, c->name, g.again); if (p.is(K_BYTES) && p.as<BytesObj>()->mut) return c->name + repr(p).substr(9); if (p.is(K_SET) && g.again) return c->name + "(...)"; if (p.set()) return p.is(K_SET) ? c->name + "(" + (p.as<SetObj>()->used ? repr(copy_set(p, false)) : "") + ")" : repr(p);
            if (c->native == K_MODULE) {
                static int nm = intern("__name__"), fi = intern("__file__"), lo = intern("__loader__"); V n, f; std::string s = "<module " + (try_getattr(v, nm, n) ? repr(n) : std::string("'?'"));
                return s + (try_getattr(v, fi, f) ? " from " + repr(f) : try_getattr(v, lo, f) && !f.none() ? " (" + repr(f) + ")" : std::string()) + ">";
            }
            return object_text(c, v);
        }
        case K_ITER: { if (std::string s = v.as<IterObj>()->show(); !s.empty()) return s; static int id = intern("__qualname__"); V q; if (v.o->kind == K_ITER && try_getattr(v, id, q) && q.is(K_STR)) return "<" + tname(v) + " object " + to_str(q) + " at " + addr(v) + ">"; return "<" + tname(v) + " object at " + addr(v) + ">"; }
        default: return "<" + tname(v) + " object at " + addr(v) + ">";
    }
}
static std::string exc_str(const V& v);
static bool not_iterable(const PyExc& e, const V& v) { return exc_match(e.v, E_TypeError) && exc_str(e.v) == "'" + tname(v) + "' object is not iterable"; }      // the value itself, not something its iterator does
std::string to_str(const V& v) {
    if (v.is(K_STR)) return S(v);
    if (v.is(K_CLASS)) { V r; if (user_dunder(v, "__str__", r)) { if (!uw(r).is(K_STR)) raise(E_TypeError, "__str__ returned non-string (type " + tname(r) + ")"); return S(uw(r)); } }      // of the metaclass
    if (v.is(K_INST)) {
        V r; if (user_dunder(v, "__str__", r)) { if (!uw(r).is(K_STR)) raise(E_TypeError, "__str__ returned non-string (type " + tname(r) + ")"); return S(uw(r)); }
        auto o = v.as<InstObj>(); if (o->c()->is_exc) return exc_str(v); if (o->payload.is(K_STR) || (o->payload.is(K_BYTES) && !o->payload.as<BytesObj>()->mut)) return to_str(o->payload);      // these have their own __str__
        static int rid = intern("__repr__"); if (o->payload.set() && !class_lookup(v, rid)) return o->payload.is(K_SET) || o->payload.is(K_DEQUE) || (o->payload.is(K_BYTES) && o->payload.as<BytesObj>()->mut) ? repr(v) : to_str(o->payload);
    }
    return repr(v);
}
struct NumLocale { std::string point = ".", sep, every; bool plain() const { return point == "." && (sep.empty() || every.empty()); } };
static const NumLocale& num_locale();                // rt_lib.inc: how the program's locale writes numbers
static std::string grouped(const std::string& d, const NumLocale& l) {      // every: the sizes of the groups from the right, the last one goes on
    if (l.sep.empty() || l.every.empty()) return d;
    std::vector<std::string> v; size_t e = d.size(), g = 0; while (e) { int n = (unsigned char)l.every[g]; if (n >= CHAR_MAX || !n || (size_t)n >= e) break; v.push_back(d.substr(e - n, n)); e -= n; if (g + 1 < l.every.size()) ++g; }
    std::string o = d.substr(0, e); for (size_t i = v.size(); i--;) o += l.sep + v[i]; return o;
}
static std::string localized(const std::string& s, const NumLocale& l, int64_t width) {     // digits with maybe a point; zeros in front up to width
    size_t e = s.find_first_not_of("0123456789"); std::string ip = s.substr(0, e), rest = e == std::string::npos ? "" : s.substr(e), t; if (ip.empty()) return s; if (rest[0] == '.') rest = l.point + rest.substr(1);
    for (;;) { t = grouped(ip, l) + rest; if ((int64_t)u8len(t) >= width) return t; ip = "0" + ip; }
}
static void group(std::string& digits, char sep, int every) { for (int64_t i = (int64_t)digits.size() - every; i > 0; i -= every) digits.insert(i, 1, sep); }
static std::string fmt_float(double d, char ty, int prec, bool alt) {
    if (!std::isfinite(d)) { bool up = ty >= 'A' && ty <= 'Z'; return std::isnan(d) ? up ? "NAN" : "nan" : up ? "INF" : "inf"; }
    if (!alt && ty == 'f' && prec <= 60) { char b[400]; auto r = std::to_chars(b, b + 400, d, std::chars_format::fixed, prec); if (r.ec == std::errc()) return std::string(b, r.ptr); }
    char f[16]; std::snprintf(f, 16, alt ? "%%#.*%c" : "%%.*%c", ty); int n = std::snprintf(nullptr, 0, f, prec, d); std::string s(n + 1, 0); std::snprintf(&s[0], n + 1, f, prec, d); s.resize(n); return s;
}
static size_t room(int64_t n) { if (n > INT64_MAX / 32) raise(E_MemoryError); return (size_t)n; }
// d with p decimals, without exponent: the usual price. Only for numbers that need no other care.
static bool plain_fixed(std::string& o, double d, int p) { if (!(std::fabs(d) < 1e15) || p > 9) return false; char t[40]; auto r = std::to_chars(t, t + 40, d, std::chars_format::fixed, p); if (r.ec != std::errc()) return false; o.append(t, r.ptr - t); return true; }
std::string format(const V& v0, const std::string& spec) {
    if (v0.t == FLOAT && spec.size() == 3 && spec[0] == '.' && spec[2] == 'f' && spec[1] >= '0' && spec[1] <= '9') { std::string o; if (plain_fixed(o, v0.f, spec[1] - '0')) return o; }
    if (has_class(v0)) { static int id = intern("__format__"); const V* f = class_lookup(v0, id); if (f) { V r = call_unbound(*f, v0, str(spec)); if (!uw(r).is(K_STR)) raise(E_TypeError, "__format__ must return a str, not " + tname(r)); return S(uw(r)); } }
    if (spec.empty()) return to_str(v0);
    const V& v = uw(v0); static int sid = intern("__str__"); bool as_str = v0.is(K_INST) && (&v == &v0);
    if (as_str) { (void)sid; raise(E_TypeError, "unsupported format string passed to " + tname(v0) + ".__format__"); }
    if (!is_num(v) && !v.is(K_STR) && !v.is(K_CPLX)) raise(E_TypeError, "unsupported format string passed to " + tname(v0) + ".__format__");
    auto u = cps(spec); size_t p = 0; uint32_t fill = ' '; char al = 0, sign = '-', sep = 0, ty = 0; bool alt = false, zero = false, filled = false, coerce = false, signs = false; int64_t width = 0; int prec = -1;
    auto isal = [](uint32_t c) { return c == '<' || c == '>' || c == '^' || c == '='; };
    if (u.size() > 1 && isal(u[1])) { fill = u[0]; filled = true; al = (char)u[1]; p = 2; } else if (!u.empty() && isal(u[0])) { al = (char)u[0]; p = 1; }
    if (p < u.size() && (u[p] == '+' || u[p] == '-' || u[p] == ' ')) { sign = (char)u[p++]; signs = true; }
    if (p < u.size() && u[p] == 'z') { coerce = true; ++p; }
    if (p < u.size() && u[p] == '#') { alt = true; ++p; }
    if (!filled && p < u.size() && u[p] == '0') { zero = true; ++p; }
    auto digit = [&](auto& n, int64_t most) { if (n > (most - 9) / 10) raise(E_ValueError, "Too many decimal digits in format string"); n = n * 10 + (int)(u[p++] - '0'); };
    while (p < u.size() && u[p] >= '0' && u[p] <= '9') digit(width, INT64_MAX);
    if (p < u.size() && (u[p] == ',' || u[p] == '_')) { sep = (char)u[p++]; if (p < u.size() && (u[p] == ',' || u[p] == '_')) { if (u[p] != (uint32_t)sep) raise(E_ValueError, "Cannot specify both ',' and '_'."); raise(E_ValueError, std::string("Cannot specify '") + sep + "' with '" + sep + "'."); } }
    if (p < u.size() && u[p] == '.') { ++p; prec = 0; if (p >= u.size() || u[p] < '0' || u[p] > '9') raise(E_ValueError, "Format specifier missing precision"); while (p < u.size() && u[p] >= '0' && u[p] <= '9') digit(prec, INT32_MAX); }
    if (p < u.size()) ty = (char)u[p++];
    if (p < u.size()) raise(E_ValueError, "Invalid format specifier '" + spec + "' for object of type '" + tname(v0) + "'");
    if (v.is(K_CPLX)) { if (zero) raise(E_ValueError, "Zero padding is not allowed in complex format specifier"); if (al == '=') raise(E_ValueError, "'=' alignment flag is not allowed in complex format specifier"); }
    if (sep) { char k = ty ? ty : v.is(K_STR) ? 's' : 'd'; if (!std::strchr("deEfFgG%", k) && !(sep == '_' && std::strchr("boxX", k))) raise(E_ValueError, std::string("Cannot specify '") + sep + "' with '" + k + "'."); }
    if (zero) { fill = '0'; if (!al) al = is_num(v) ? '=' : '<'; }
    auto unk = [&]() { raise(E_ValueError, std::string("Unknown format code '") + ty + "' for object of type '" + tname(v0) + "'"); };
    std::string sg, body, pre;
    if (is_num(v)) {
        bool isf = v.t == FLOAT || (ty && std::strchr("eEfFgG%", ty)); if (ty == 's') unk();
        if (!isf) {
            if (ty && !std::strchr("bcdnoxX", ty)) unk();
            if (prec >= 0) raise(E_ValueError, "Precision not allowed in integer format specifier"); if (coerce) raise(E_ValueError, "Negative zero coercion (z) not allowed in integer format specifier");
            if (ty == 'c') {
                if (signs) raise(E_ValueError, "Sign not allowed with integer format specifier 'c'"); if (alt) raise(E_ValueError, "Alternate form (#) not allowed with integer format specifier 'c'");
                if (v.is(K_BIG) || small(v) != (long)small(v)) raise(E_OverflowError, "Python int too large to convert to C long"); if (small(v) < 0 || small(v) > 0x10FFFF) raise(E_OverflowError, "%c arg not in range(0x110000)");
            }
            if (v.t == BOOL && !ty) body = std::to_string((int)v.b);
            else if (ty == 'c') put_u8(body, (uint32_t)index_of(v));
            else { int base = ty == 'b' ? 2 : ty == 'o' ? 8 : ty == 'x' || ty == 'X' ? 16 : 10; body = int_str(v, base); if (body[0] == '-') { sg = "-"; body.erase(0, 1); } if (alt && base != 10) pre = base == 2 ? "0b" : base == 8 ? "0o" : "0x"; if (ty == 'X') { for (auto& c : body) c = (char)std::toupper(c); if (alt) pre = "0X"; } if (sep) group(body, sep, base == 10 ? 3 : 4); }
        } else {
            if (ty && !std::strchr("eEfFgGn%", ty)) unk();
            double d = num(v); if (std::signbit(d) && !std::isnan(d)) { sg = "-"; d = -d; }
            if (!ty && prec < 0) body = float_repr(d);
            else if (!ty) { if (!prec) prec = 1; body = fmt_float(d, 'g', prec, alt); if (body.find_first_of(".en") == std::string::npos) { if (std::isfinite(d) && (int)body.size() >= prec) { body = fmt_float(d, 'e', prec - 1, alt); size_t e = body.find('e'), q = e; if (body.find('.') != std::string::npos && !alt) { while (body[q - 1] == '0') --q; if (body[q - 1] == '.') --q; body.erase(q, e - q); } } else body += ".0"; } }
            else if (ty == '%') body = fmt_float(d * 100, 'f', prec < 0 ? 6 : prec, alt) + "%";
            else body = fmt_float(d, ty == 'n' ? 'g' : ty, prec < 0 ? 6 : prec, alt);
            if (coerce && sg == "-" && body.substr(0, body.find_first_of("eE")).find_first_of("123456789in") == std::string::npos) sg.clear();
            if (sep && std::isfinite(d)) { size_t e = body.find_first_not_of("0123456789"); std::string ip = body.substr(0, e), rest = e == std::string::npos ? "" : body.substr(e); group(ip, sep, 3); body = ip + rest; }
        }
        if (sg.empty() && sign != '-') sg = std::string(1, sign);
        if (!al) al = '>';
        if (ty == 'n' && !num_locale().plain()) body = localized(body, num_locale(), al == '=' && fill == '0' ? width - (int64_t)sg.size() : 0);
        int64_t tot = (int64_t)sg.size() + (int64_t)pre.size() + u8len(body);
        if (al == '=') {
            bool hex = ty == 'x' || ty == 'X'; int every = hex || ty == 'b' || ty == 'o' ? 4 : 3;
            if (sep && fill == '0' && width > tot && (!isf || std::isfinite(num(v)))) { size_t e = body.find_first_not_of(hex ? "0123456789abcdefABCDEF_" : "0123456789_,"); std::string ip = body.substr(0, e), rest = e == std::string::npos ? "" : body.substr(e); ip.erase(std::remove(ip.begin(), ip.end(), sep), ip.end()); for (;;) { std::string t = ip; group(t, sep, every); if ((int64_t)(t.size() + rest.size() + sg.size() + pre.size()) >= width) { ip = t; break; } ip = "0" + ip; } return sg + pre + ip + rest; }
            std::string pad; if (width > tot) pad.reserve(room(width - tot)); for (int64_t i = tot; i < width; ++i) put_u8(pad, fill); return sg + pre + pad + body;
        }
        body = sg + pre + body;
    } else if (v.is(K_CPLX)) { body = cplx_text(v, ty, prec, alt, sep, sign, coerce); if (!al) al = '>';
    } else {
        if (!v.is(K_STR)) raise(E_TypeError, "unsupported format string passed to " + tname(v0) + ".__format__");
        if (ty && ty != 's') unk(); if (signs) raise(E_ValueError, sign == ' ' ? "Space not allowed in string format specifier" : "Sign not allowed in string format specifier"); if (coerce) raise(E_ValueError, "Negative zero coercion (z) not allowed in string format specifier"); if (alt) raise(E_ValueError, "Alternate form (#) not allowed in string format specifier");
        if (al == '=') raise(E_ValueError, "'=' alignment not allowed in string format specifier");
        body = prec >= 0 ? substr_u(v.as<StrObj>(), 0, std::min<int64_t>(prec, v.as<StrObj>()->len)) : S(v); if (!al) al = '<';
    }
    int64_t pad = width - u8len(body); if (pad <= 0) return body;
    int64_t l = al == '<' ? 0 : al == '>' ? pad : pad / 2; std::string o; o.reserve(room(pad) + body.size()); for (int64_t i = 0; i < l; ++i) put_u8(o, fill); o += body; for (int64_t i = l; i < pad; ++i) put_u8(o, fill); return o;
}
V repr_v(const V& v) {
    if (v.is(K_INST)) { ReprGuard g(v.o); Nested deeper(" while getting the repr of an object"); V r; static int id = intern("__repr__"); if (user_dunder_id(v, id, r)) { if (!uw(r).is(K_STR)) raise(E_TypeError, "__repr__ returned non-string (type " + tname(r) + ")"); return r; } }
    return str(repr(v));
}
V str_v(const V& v) {
    if (v.is(K_STR)) return v;
    if (v.is(K_INST)) {
        Nested deeper(" while getting the str of an object"); V r; static int id = intern("__str__"), rid = intern("__repr__"); if (user_dunder_id(v, id, r)) { if (!uw(r).is(K_STR)) raise(E_TypeError, "__str__ returned non-string (type " + tname(r) + ")"); return r; }
        auto o = v.as<InstObj>(); if (!o->c()->is_exc && !o->payload.is(K_STR) && !o->payload.is(K_BYTES) && class_lookup(v, rid)) return repr_v(v);
    }
    return str(to_str(v));
}
V format_v(const V& v, const std::string& spec) {
    if (has_class(v)) { static int id = intern("__format__"); if (const V* f = class_lookup(v, id)) { V r = call_unbound(*f, v, str(spec)); if (!uw(r).is(K_STR)) raise(E_TypeError, "__format__ must return a str, not " + tname(r)); return r; } }
    return spec.empty() ? str_v(v) : str(format(v, spec));
}
V format_v(const V& v) { return format_v(v, std::string()); }
V text_from(const V* v, size_t n) { std::string s; for (size_t i = 0; i < n; ++i) if (v[i].is(K_STR)) s += S(v[i]); else s += format(v[i], std::string()); return str(std::move(s)); }
V fstr(std::initializer_list<V> parts) { std::string s; for (auto& p : parts) s += S(p); return str(std::move(s)); }
static V pct_format(const std::string& f, const V& args, bool by) {
    if (f == "%s" && !by) { if (!args.is(K_TUPLE)) { if (args.is(K_INST) && !uw(args).is(K_DICT)) return str_v(args); } else if (T(args).size() == 1) return str_v(T(args)[0]); }
    if (!by && (args.is(K_TUPLE) || args.is(K_STR) || args.t == INT)) {      // nothing but %s, %d, %3s, %02d, strings and numbers: no code of the program runs
        const V* v = args.is(K_TUPLE) ? T(args).data() : &args; const size_t n = args.is(K_TUPLE) ? T(args).size() : 1; size_t k = 0; while (k < n && (v[k].t == INT || v[k].is(K_STR))) ++k; const bool simple = k == n; const char *p = f.data(), *z = p + f.size(); std::string o; k = 0; if (simple) o.reserve(f.size() + 16 * n);
        while (simple) {
            auto q = (const char*)std::memchr(p, '%', (size_t)(z - p)); if (!q) { o.append(p, (size_t)(z - p)); if (k == n) return str(o.capacity() > o.size() + 15 ? std::string(o) : std::move(o)); break; } o.append(p, (size_t)(q - p)); if (q + 1 == z) break; p = q + 2;
            if (q[1] == '%') { o += '%'; continue; } if (k == n) break; const bool zero = q[1] == '0'; ++q; if (zero) ++q; int w = 0; if (q < z && *q > '0' && *q <= '9') w = *q++ - '0'; else if (zero) break; if (q == z) break; p = q + 1;      // one figure of width at most
            if (v[k].t == INT && (*q == 'd' || *q == 's')) { if (zero && (*q == 's' || v[k].i < 0)) break; char t[24]; const size_t m = (size_t)(std::to_chars(t, t + 24, v[k++].i).ptr - t); if ((size_t)w > m) o.append((size_t)w - m, zero ? '0' : ' '); o.append(t, m); }
            else if (*q == 's' && !zero) { auto x = v[k++].as<StrObj>(); if (w > x->len) o.append((size_t)(w - x->len), ' '); o += x->s; } else break;
        }
    }
    std::string o; size_t ai = 0; auto next = [&]() -> V { if (args.is(K_TUPLE)) { if (ai >= T(args).size()) raise(E_TypeError, "not enough arguments for format string"); return T(args)[ai++]; } if (ai++) raise(E_TypeError, "not enough arguments for format string"); return args; };
    static int gi = intern("__getitem__"); const V& ua = uw(args); bool map = !args.is(K_TUPLE) && (ua.is(K_DICT) || ua.is(K_LIST) || ua.is(K_RANGE) || args.is(K_MEM) || (ua.is(K_BYTES) && !by) || (args.is(K_INST) && class_lookup(args, gi)));
    auto star = [&]() { V n = next(); if (!is_int(uw(n))) raise(E_TypeError, "* wants int"); return index_of(n); };
    bool mapped = false;
    for (size_t i = 0; i < f.size(); ++i) {
        if (f[i] != '%') { o += f[i]; continue; }
        if (++i >= f.size()) raise(E_ValueError, "incomplete format");
        if (f[i] == '%') { o += '%'; continue; }
        V v; if (f[i] == '(') { size_t e = i; int open = 0; for (; e < f.size(); ++e) if (f[e] == '(') ++open; else if (f[e] == ')' && !--open) break; if (!map) raise(E_TypeError, "format requires a mapping"); if (e >= f.size()) raise(E_ValueError, "incomplete format key"); v = getitem(args, str(f.substr(i + 1, e - i - 1))); i = e + 1; mapped = true; }
        bool left = false, zero = false, plus = false, sp = false, alt = false; for (; i < f.size(); ++i) { if (f[i] == '-') left = true; else if (f[i] == '0') zero = true; else if (f[i] == '+') plus = true; else if (f[i] == ' ') sp = true; else if (f[i] == '#') alt = true; else break; }
        int64_t w = 0; int pr = -1; if (f[i] == '*') { w = star(); ++i; } else while (std::isdigit((unsigned char)f[i])) { if (w > INT64_MAX / 11) raise(E_ValueError, "width too big"); w = w * 10 + (f[i++] - '0'); } if (w < 0) { left = true; w = w == INT64_MIN ? INT64_MAX : -w; }
        if (f[i] == '.') { ++i; pr = 0; if (f[i] == '*') { pr = (int)star(); ++i; } else while (std::isdigit((unsigned char)f[i])) { if (pr > INT32_MAX / 11) raise(E_ValueError, "precision too big"); pr = pr * 10 + (f[i++] - '0'); } if (pr < 0) pr = 0; }
        while (i < f.size() && std::strchr("hlL", f[i])) ++i; if (i >= f.size()) raise(E_ValueError, "incomplete format"); if (!v.set()) v = next(); char c = f[i]; std::string b;
        if (!std::strchr("diouxXeEfFgGcrsa", c)) { size_t p = i; uint32_t u = get_u8(f, p); char t[80]; std::snprintf(t, 80, "' (0x%x) at index %lld", u, (long long)u8len(f.substr(0, i))); raise(E_ValueError, "unsupported format character '" + (u >= 32 && u < 127 ? std::string(1, c) : "?") + t); }
        if (v.t == INT && (c == 'd' || c == 's' || c == 'i') && !w && pr < 0 && !plus && !sp && !alt) { o += std::to_string(v.i); continue; }
        if (v.t == FLOAT && c == 'f' && !w && !zero && !plus && !sp && !alt && plain_fixed(o, v.f, pr < 0 ? 6 : pr)) continue;
        if (c == 's' || c == 'r' || c == 'a') { b = c == 's' ? to_str(v) : c == 'r' ? repr(v) : S(callv(bi("ascii"), v)); if (pr >= 0) b = b.substr(0, u8off(b, pr)); zero = false; }
        else if (c == 'c') { const V& u = uw(v); static int ix = intern("__index__"); if (u.is(K_STR) ? u8len(S(u)) != 1 : !is_int(u) && !(v.is(K_INST) && class_lookup(v, ix))) raise(E_TypeError, "%c requires int or char"); if (u.is(K_STR)) b = S(u); else { int64_t n = u.is(K_BIG) ? -1 : index_of(v); if (n < 0 || n > 0x10FFFF) raise(E_OverflowError, "%c arg not in range(0x110000)"); b = S(chr_v((uint32_t)n)); } }
        else {
            if (v.is(K_INST) && !is_num(uw(v))) {         // a number of the program
                static int ix = intern("__index__"), in = intern("__int__"), fl = intern("__float__"); bool real = std::strchr("eEfFgG", c), hex = std::strchr("xXo", c);
                if (hex ? class_lookup(v, ix) != nullptr : real ? class_lookup(v, fl) || class_lookup(v, ix) : class_lookup(v, ix) || class_lookup(v, in) || class_lookup(v, fl)) v = hex ? as_int(v) : callv(bi(real ? "float" : "int"), v);
            }
            if (!is_num(uw(v)) && std::strchr("eEfFgG", c)) raise(E_TypeError, "must be real number, not " + tname(v));
            if (!is_num(uw(v))) raise(E_TypeError, std::string("%") + c + (std::strchr("xXo", c) ? " format: an integer is required, not " : " format: a real number is required, not ") + tname(v));
            if (std::strchr("xXo", c) && uw(v).t == FLOAT) raise(E_TypeError, std::string("%") + c + " format: an integer is required, not " + tname(v));
            v = uw(v); std::string sp2 = plus ? "+" : sp ? " " : ""; if (alt) sp2 += "#";
            if (c == 'd' || c == 'i' || c == 'u') b = format(v.t == FLOAT ? int_from_double(v.f) : v, sp2 + "d"); else if (std::strchr("xXo", c)) b = format(v, sp2 + c); else b = format(v, sp2 + (pr >= 0 ? "." + std::to_string(pr) : "") + c);
        }
        if (pr > 0 && std::strchr("diouxX", c)) { size_t at = b.find_first_not_of("+- "); if (alt && std::strchr("oxX", c)) at += 2; if ((size_t)pr > b.size() - at) b.insert(at, pr - (b.size() - at), '0'); }
        int64_t pad = w - u8len(b); if (pad > INT64_MAX / 32) raise(E_MemoryError); if (pad > 0) { if (left) b += std::string(pad, ' '); else if (zero) b.insert((b[0] == '-' || b[0] == '+' || b[0] == ' ' ? 1 : 0) + (alt && std::strchr("oxX", c) ? 2 : 0), pad, '0'); else b.insert(0, pad, ' '); }
        o += b;
    }
    if (!mapped && !map && ai < (args.is(K_TUPLE) ? T(args).size() : 1)) raise(E_TypeError, by ? "not all arguments converted during bytes formatting" : "not all arguments converted during string formatting");
    return str(o);
}
// bytes % args: formatted as text where every character is one byte
static std::string latin(const std::string& s) { std::string o; for (unsigned char c : s) put_u8(o, c); return o; }
static size_t past(const std::string& t, size_t i, bool& mapped) {      // the (key) of a conversion
    if (i >= t.size() || t[i] != '(') return i; mapped = true; int open = 0; for (; i < t.size(); ++i) if (t[i] == '(') ++open; else if (t[i] == ')' && !--open) return i + 1; return i;
}
static V pct_bytes(const V& f, const V& args) {
    const std::string& t = f.as<BytesObj>()->s; std::string conv; bool mapped = false;       // conversion letters, one per argument
    for (size_t i = 0; i < t.size(); ++i) if (t[i] == '%') { ++i; i = past(t, i, mapped); while (i < t.size() && std::strchr("-+ #0123456789.*", t[i])) { if (t[i] == '*') conv += '*'; ++i; } if (i < t.size() && t[i] != '%') conv += t[i]; }
    auto arg = [&](const V& v, char c) -> V {
        if (c == 'c' && uw(v).is(K_BYTES)) { if (len(v) != 1) raise(E_TypeError, "%c requires an integer in range(256) or a single byte"); return str(latin(uw(v).as<BytesObj>()->s)); }
        if (c == 'c') { static int ix = intern("__index__"); if (!is_int(uw(v)) && !(v.is(K_INST) && class_lookup(v, ix))) raise(E_TypeError, "%c requires an integer in range(256) or a single byte"); V n = as_int(v); if (n.t != INT || n.i < 0 || n.i > 255) raise(E_OverflowError, "%c arg not in range(256)"); return n; }
        if (c == 'a' || c == 'r') { static int id = intern("ascii"); (void)id; return callv(bi("ascii"), v); }
        if (c != 's' && c != 'b') return v;
        if (uw(v).is(K_BYTES)) return str(latin(uw(v).as<BytesObj>()->s));
        V r; if (user_dunder(v, "__bytes__", r)) return str(latin(uw(r).as<BytesObj>()->s));
        raise(E_TypeError, "%b requires a bytes-like object, or an object that implements __bytes__, not '" + tname(v) + "'");
    };
    V given = args;
    if (mapped && args.is(K_DICT)) { given = dict(); size_t k = 0; for (auto& e : args.as<DictObj>()->es) if (e.k.set()) { given.as<DictObj>()->put(e.k.is(K_BYTES) ? str(latin(e.k.as<BytesObj>()->s)) : e.k, uw(e.v).is(K_BYTES) ? arg(e.v, 's') : e.v); ++k; } }
    else if (args.is(K_TUPLE)) { std::vector<V> v = T(args); for (size_t i = 0; i < v.size() && i < conv.size(); ++i) v[i] = arg(v[i], conv[i]); given = tuple(v); }
    else if (!conv.empty()) given = tuple({arg(args, conv[0])});
    std::string text = latin(t); for (size_t i = 0; i < text.size(); ++i) if (text[i] == '%') { ++i; bool m = false; i = past(text, i, m); while (i < text.size() && std::strchr("-+ #0123456789.*", text[i])) ++i; if (i < text.size() && (text[i] == 'b' || text[i] == 'a' || text[i] == 'r')) text[i] = 's'; }
    std::string out; for (uint32_t c : cps(S(uw(pct_format(text, given, true))))) out += (char)c;
    return bytes_like(f, out);
}
struct AutoNumber { int state = 0; int64_t n = 0; };       // state: 1 the fields have no numbers, 2 they have
[[noreturn]] static void bad_format(const char* m) { raise(E_ValueError, m); }
static int64_t field_number(const std::string& s, size_t a, size_t b) {      // -1: not a number
    int64_t n = 0; if (a >= b) return -1; for (; a < b; ++a) { int d = s[a] - '0'; if (d < 0 || d > 9) return -1; if (n > (INT64_MAX - d) / 10) bad_format("Too many decimal digits in format string"); n = n * 10 + d; } return n;
}
static V field_value(const std::string& f, size_t st, size_t end, const Args& a, AutoNumber& num, const V* map) {
    size_t i = st; while (i < end && f[i] != '.' && f[i] != '[') ++i; int64_t n = field_number(f, st, i); bool empty = st == i; V v;
    if (empty || n >= 0) {
        if (!num.state) num.state = empty ? 1 : 2;
        if (num.state != (empty ? 1 : 2)) bad_format(empty ? "cannot switch from manual field specification to automatic field numbering" : "cannot switch from automatic field numbering to manual field specification");
        if (empty) n = num.n++;
        if (map) bad_format("Format string contains positional fields"); if (n + 1 >= a.n) raise(E_IndexError, "Replacement index " + std::to_string(n) + " out of range for positional args tuple"); v = a[(int)n + 1];
    } else { std::string head = f.substr(st, i - st); if (map) v = getitem(*map, str(head)); else { v = a.kwget(head.c_str()); if (!v.set()) raise_key(str(head)); } }
    while (i < end) {
        bool dot = f[i] == '.'; if (!dot && f[i] != '[') bad_format("Only '.' or '[' may follow ']' in format field specifier"); size_t q = ++i;
        while (i < end && (dot ? f[i] != '.' && f[i] != '[' : f[i] != ']')) ++i; if (!dot && i >= end) bad_format("Missing ']' in format string");
        int64_t k = dot ? -1 : field_number(f, q, i); if (q == i) bad_format("Empty attribute in format string"); std::string name = f.substr(q, i - q); if (!dot) ++i;
        v = dot ? getattr(v, intern(name)) : getitem(v, k >= 0 ? V::Int(k) : str(name));
    }
    return v;
}
static std::string str_format(const std::string& f, const Args& a, AutoNumber& num, const V* map = nullptr, int depth = 2) {      // a[0] is the template; map: of format_map
    if (!depth) bad_format("Max string recursion exceeded"); std::string o; const size_t n = f.size();
    for (size_t i = 0; i < n;) {
        size_t st = i; while (i < n && f[i] != '{' && f[i] != '}') ++i; o.append(f, st, i - st); if (i >= n) break;
        char c = f[i++]; if (i < n && f[i] == c) { o += c; ++i; continue; }
        if (c == '}') bad_format("Single '}' encountered in format string"); if (i >= n) bad_format("Single '{' encountered in format string");
        st = i; for (c = 0; i < n;) { c = f[i++]; if (c == '{') bad_format("unexpected '{' in field name"); if (c == '[') { while (i < n && f[i] != ']') ++i; continue; } if (c == '}' || c == ':' || c == '!') break; }
        if (c != '}' && c != ':' && c != '!') bad_format("expected '}' before end of string"); size_t end = i - 1; uint32_t conv = 0; bool nested = false; std::string spec;
        if (c == '!') { if (i >= n) bad_format("end of string while looking for conversion specifier"); conv = get_u8(f, i); if (i < n && (c = f[i++]) != '}' && c != ':') bad_format("expected ':' after conversion specifier"); }
        if (c != '}') {
            size_t from = i; int count = 1; for (; i < n; ++i) { if (f[i] == '{') { nested = true; ++count; } else if (f[i] == '}' && !--count) break; }
            if (i >= n) bad_format("unmatched '{' in format spec"); spec = f.substr(from, i++ - from);
        }
        V v = field_value(f, st, end, a, num, map);
        if (conv == 'r') v = str(repr(v)); else if (conv == 's') v = str(to_str(v)); else if (conv == 'a') v = callv(bi("ascii"), v);
        else if (conv) { char t[12]; std::snprintf(t, 12, conv > 32 && conv < 127 ? "%c" : "\\x%x", conv); raise(E_ValueError, std::string("Unknown conversion specifier ") + t); }
        if (nested) spec = str_format(spec, a, num, map, depth - 1); o += format(v, spec);
    }
    return o;
}

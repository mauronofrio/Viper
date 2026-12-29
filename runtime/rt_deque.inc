// collections.deque: a ring buffer.
static int64_t len_deque(const V& v) { return (int64_t)v.as<DequeObj>()->n; }
static DequeObj* DQ(const V& v) { return uw(v).as<DequeObj>(); }
static V deque_like(const V& v, const std::vector<V>& items) { auto d = new DequeObj; V r(d); d->maxlen = DQ(v)->maxlen; d->set(items); return r; }
static V deque_copy(const V& v, const std::vector<V>& items) {           // of the same class
    if (!v.is(K_INST)) return deque_like(v, items); int64_t m = DQ(v)->maxlen; return m < 0 ? callv(type_of(v), list(items)) : callv(type_of(v), list(items), V::Int(m));
}
static void deque_init(DequeObj* d, const Args& a) {
    if (a.n > 2) raise(E_TypeError, "deque() takes at most 2 arguments (" + std::to_string(a.n) + " given)"); V it = a.opt(0, "iterable"), m = a.opt(1, "maxlen"); int64_t k = -1;
    if (m.set() && !m.none()) { if (!is_int(m)) raise(E_TypeError, "an integer is required"); k = index_of(m); if (k < 0) raise(E_ValueError, "maxlen must be non-negative"); }
    d->clear(); d->maxlen = k; if (it.set()) { if (it.is(K_LIST) || it.is(K_TUPLE)) d->set(to_vec(it)); else { ForIter f(it); V x; while (f.next(x)) d->push(x); } }
}
struct DequeIter : IterObj {
    V v; uint64_t st; size_t i = 0; bool rev;
    DequeIter(const V& d, bool r) : v(d), st(d.as<DequeObj>()->state), rev(r) { tname = r ? "_collections._deque_reverse_iterator" : "_collections._deque_iterator"; gc_track(this); } void gc_visit(const Visitor& g) override { g(v); }
    bool next(V& o) override { auto d = v.as<DequeObj>(); if (d->state != st) raise(E_RuntimeError, "deque mutated during iteration"); if (i >= d->n) return false; o = d->at(rev ? d->n - 1 - i : i); ++i; return true; }
    V hint() override { auto d = v.as<DequeObj>(); return V::Int(d->n > i ? (int64_t)(d->n - i) : 0); }
    V reduce() override { if (rev) return V(); DequeIter c(v, false); c.rc = 1; c.i = i; c.st = st; return again("iter", {list(rest_of(&c))}); }
};
static V deque_iter(const V& v, bool rev) { return V(new DequeIter(v, rev)); }
static int64_t deque_index(const V& v, const V& k, const char* msg = "deque index out of range", bool method = false) {
    if (!method && !is_int(k) && !has_class(k)) raise(E_TypeError, "sequence index must be integer, not '" + tname(k) + "'"); if (method && as_int(k).is(K_BIG)) raise(E_OverflowError, "cannot fit 'int' into an index-sized integer"); int64_t i = item_of(k), n = len_deque(v); if (i < 0) i += n; if (i < 0 || i >= n) raise(E_IndexError, msg); return i;
}
static V deque_get(const V& v, const V& k) { return v.as<DequeObj>()->at(deque_index(v, k)); }
static void deque_set(const V& v, const V& k, const V& x) { v.as<DequeObj>()->at(deque_index(v, k)) = x; }
static void deque_del(const V& v, const V& k) { auto d = v.as<DequeObj>(); int64_t i = deque_index(v, k); V old = d->at(i); for (size_t j = i; j + 1 < d->n; ++j) d->at(j) = std::move(d->at(j + 1)); d->pop(); }
static void deque_rotate(DequeObj* d, int64_t k) { int64_t n = (int64_t)d->n; if (n < 2) return; k %= n; if (k < 0) k += n; if (k * 2 > n) k -= n; for (; k > 0; --k) { V x = d->pop(); d->grow(); d->h = (d->h - 1) & (d->b.size() - 1); ++d->n; d->at(0) = x; } for (; k < 0; ++k) { V x = d->popleft(); d->grow(); ++d->n; d->at(d->n - 1) = x; } }
static V deque_repeat(const V& v, int64_t k) { std::vector<V> s = v.as<DequeObj>()->all(), r; int64_t m = v.as<DequeObj>()->maxlen, n = (int64_t)s.size(); if (k < 0 || !n) k = 0; if (m >= 0 && k * n > m) k = std::min(k, m / n + 2); if (k > (int64_t)1 << 40 || (k && n > ((int64_t)1 << 40) / k)) raise(E_MemoryError); r.reserve(k * n); for (; k > 0; --k) r.insert(r.end(), s.begin(), s.end()); return deque_like(v, r); }
static V deque_add(const V& a, const V& b) { if (!b.is(K_DEQUE)) raise(E_TypeError, "can only concatenate deque (not \"" + tname(b) + "\") to deque"); auto v = a.as<DequeObj>()->all(), w = b.as<DequeObj>()->all(); v.insert(v.end(), w.begin(), w.end()); return deque_like(a, v); }
static V deque_cmp(Cmp op, const V& a, const V& b) { return seq_cmp(op, a.as<DequeObj>()->all(), b.as<DequeObj>()->all()); }
static std::string deque_repr(const V& v, const std::string& name, bool again) { if (again) return "[...]"; auto d = v.as<DequeObj>(); return name + "([" + join_repr(d->all()) + "]" + (d->maxlen < 0 ? "" : ", maxlen=" + std::to_string(d->maxlen)) + ")"; }
static bool deque_attr(const V& o, int id, V& out) { static int m = intern("maxlen"); if (id != m) return false; auto d = o.as<DequeObj>(); out = d->maxlen < 0 ? V::Nil() : V::Int(d->maxlen); return true; }
static void deque_extend(const V& self, const V& it, bool left) { V me = self; auto d = me.as<DequeObj>(); if (uw(it).o == me.o && uw(it).t == OBJ) { for (auto& x : d->all()) left ? d->pushleft(x) : d->push(x); return; } ForIter f(it); V x; while (f.next(x)) left ? d->pushleft(x) : d->push(x); }

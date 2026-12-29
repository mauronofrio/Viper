// _iter: the iterators of itertools, with the reading order of CPython's.
#include "viper_ext.hpp"
#include <deque>
namespace vp {
using namespace ext;
#define FN [](const Args& a) -> V
namespace {
struct It : IterObj {                              // done: nothing more to say, and what it was reading is let go
    V src, f, x; std::vector<V> pool; bool done = false; explicit It(const char* n) { tname = n; gc_track(this); }
    void gc_visit(const Visitor& g) override { g(src); g(f); g(x); g(pool); }
    bool end() { done = true; src = V(); std::vector<V> old; old.swap(pool); return false; }
    bool pull(V& o) { V s = src; return iter_next(s, o); }
};
// The value of a parameter by place or name; must: it has no default.
V param(const Args& a, int i, const char* name, const char* fn, bool must = false) { V v = a.opt(i, name); if (!v.set() && must) raise(E_TypeError, std::string(fn) + "() missing required argument '" + name + "' (pos " + std::to_string(i + 1) + ")"); return v; }
void known(const Args& a, int most, const char* fn, std::initializer_list<const char*> names) {
    if (a.n > most) raise(E_TypeError, std::string(fn) + "() takes at most " + std::to_string(most) + " arguments (" + std::to_string(a.n) + " given)");
    if (a.kw) for (auto& k : a.kw->v) { bool ok = false; for (auto n : names) ok |= name_str(k.first) == n; if (!ok) raise(E_TypeError, std::string(fn) + "() got an unexpected keyword argument '" + name_str(k.first) + "'"); }
}
// As PyArg_UnpackTuple complains.
void places(const Args& a, int lo, int hi, const char* fn) { a.nokw(fn); if (a.n >= lo && a.n <= hi) return; int k = a.n < lo ? lo : hi; raise(E_TypeError, std::string(fn) + " expected " + (lo == hi ? "" : a.n < lo ? "at least " : "at most ") + std::to_string(k) + " argument" + (k == 1 ? "" : "s") + ", got " + std::to_string(a.n)); }
bool number_(const V& v) { static int f = intern("__float__"), c = intern("__complex__"), i = intern("__index__"); V o; const V& u = unwrapped(v); return u.t == INT || u.t == FLOAT || u.t == BOOL || u.is(K_BIG) || u.is(K_CPLX) || (v.is(K_INST) && (try_getattr(v, f, o) || try_getattr(v, c, o) || try_getattr(v, i, o))); }
struct Count : It { V step; Count(const V& s, const V& d) : It("itertools.count"), step(d) { x = s; } void gc_visit(const Visitor& g) override { It::gc_visit(g); g(step); }
    bool next(V& o) override { V n = x; x = add(n, step); o = n; return true; }
    std::string show() override { V n = x; return "count(" + repr(n) + (step.t == INT && step.i == 1 ? "" : ", " + repr(step)) + ")"; } };
struct Repeat : It { int64_t left; Repeat(const V& v, int64_t n) : It("itertools.repeat"), left(n) { x = v; }
    bool next(V& o) override { if (!left) return false; if (left > 0) --left; o = x; return true; }
    V hint() override { if (left < 0) raise(E_TypeError, "len() of unsized object"); return V::Int(left); }
    std::string show() override { return "repeat(" + repr(x) + (left < 0 ? "" : ", " + std::to_string(left)) + ")"; } };
struct Cycle : It { size_t i = 0; Cycle(const V& s) : It("itertools.cycle") { src = s; }
    bool next(V& o) override { if (src.set()) { if (pull(o)) { pool.push_back(o); return true; } src = V(); } if (pool.empty()) return false; o = pool[i]; i = (i + 1) % pool.size(); return true; } };
struct Accumulate : It { bool first; Accumulate(const V& s, const V& g, const V& init) : It("itertools.accumulate"), first(init.set()) { src = s; f = g; x = init; }
    bool next(V& o) override { if (first) { first = false; o = x; return true; } V v; if (!pull(v)) return false; if (!x.set()) x = v; else { V t = x; x = f.set() ? callv(f, t, v) : add(t, v); } o = x; return true; } };
struct Slice : It { int64_t at = 0, want, stop, step; Slice(const V& s, int64_t a, int64_t b, int64_t c) : It("itertools.islice"), want(a), stop(b), step(c) { src = s; }
    bool next(V& o) override {
        if (done) return false; V t; while (at < want) { if (!pull(t)) return end(); ++at; } if (stop >= 0 && at >= stop) return end(); if (!pull(o)) return end(); ++at;
        int64_t n; if (__builtin_add_overflow(want, step, &n) || (stop >= 0 && n > stop)) n = stop >= 0 ? stop : INT64_MAX; want = n; return true;
    } };
struct Take : It { Take(const V& g, const V& s) : It("itertools.takewhile") { f = g; src = s; } bool next(V& o) override { if (done) return false; V v; if (!pull(v)) return false; if (!truth(callv(f, v))) { done = true; return false; } o = v; return true; } };
struct Drop : It { bool started = false; Drop(const V& g, const V& s) : It("itertools.dropwhile") { f = g; src = s; } bool next(V& o) override { V v; for (;;) { if (!pull(v)) return false; if (started || !truth(callv(f, v))) { started = true; o = v; return true; } } } };
struct Refuse : It { Refuse(const V& g, const V& s) : It("itertools.filterfalse") { f = g; src = s; } bool next(V& o) override { V v; while (pull(v)) if (!truth(f.none() ? v : callv(f, v))) { o = v; return true; } return false; } };
struct Compress : It { Compress(const V& d, const V& s) : It("itertools.compress") { src = d; x = s; } bool next(V& o) override { V v, s, t = x; while (pull(v) && iter_next(t, s)) if (truth(s)) { o = v; return true; } return false; } };
struct Star : It { Star(const V& g, const V& s) : It("itertools.starmap") { f = g; src = s; } bool next(V& o) override { V v; if (!pull(v)) return false; auto t = to_vec(v); o = call(f, Args{t.data(), (int)t.size(), nullptr}); return true; } };
struct Pairs : It { Pairs(const V& s) : It("itertools.pairwise") { src = s; }
    bool next(V& o) override { if (done) return false; try { if (!x.set()) { V v; if (!pull(v)) return end(); x = v; } V v, old = x; if (!pull(v)) { x = V(); return end(); } x = v; o = tuple({old, v}); return true; } catch (PyExc&) { x = V(); end(); throw; } } };
struct Batch : It { size_t n; bool strict; Batch(const V& s, int64_t k, bool t) : It("itertools.batched"), n((size_t)k), strict(t) { src = s; }
    bool next(V& o) override { if (done) return false; std::vector<V> r; V v; while (r.size() < n && pull(v)) r.push_back(v); if (r.empty()) return end(); if (r.size() < n && strict) { end(); raise(E_ValueError, "batched(): incomplete batch"); } o = tuple(std::move(r)); return true; } };
struct Longest : It { size_t active; Longest(std::vector<V> s, const V& fill) : It("itertools.zip_longest"), active(s.size()) { pool = std::move(s); x = fill; }
    bool next(V& o) override { if (!active) return false; std::vector<V> r; r.reserve(pool.size()); for (size_t i = 0; i < pool.size(); ++i) { V s = pool[i], v; if (!s.set()) { r.push_back(x); continue; } bool got; try { got = iter_next(s, v); } catch (PyExc&) { active = 0; throw; } if (!got) { if (!--active) return false; pool[i] = V(); v = x; } r.push_back(v); } o = tuple(std::move(r)); return true; } };
struct Product : It { std::vector<std::vector<V>> from; std::vector<size_t> at; bool first = true; Product() : It("itertools.product") {} void gc_visit(const Visitor& g) override { It::gc_visit(g); for (auto& v : from) g(v); }
    bool next(V& o) override {
        if (done) return false; if (first) { first = false; at.assign(from.size(), 0); for (auto& p : from) { if (p.empty()) return end(); pool.push_back(p[0]); } }
        else { size_t i = from.size(); for (;;) { if (!i) return end(); --i; if (++at[i] < from[i].size()) { pool[i] = from[i][at[i]]; break; } at[i] = 0; pool[i] = from[i][0]; } } o = tuple(pool); return true;
    } };
struct Choose : It {                               // kind: 0 permutations, 1 combinations, 2 with replacement
    int kind; size_t r; std::vector<size_t> idx, left; bool first = true;
    Choose(const char* n, int k, std::vector<V> p, size_t r_) : It(n), kind(k), r(r_) { pool = std::move(p); size_t m = pool.size(); done = kind == 2 ? !m && r : r > m; if (done) return; if (kind == 0) { for (size_t i = 0; i < m; ++i) idx.push_back(i); for (size_t i = 0; i < r; ++i) left.push_back(m - i); } else for (size_t i = 0; i < r; ++i) idx.push_back(kind == 1 ? i : 0); }
    bool step() {
        size_t m = pool.size(), i = r;
        if (kind == 0) { while (i--) { if (!--left[i]) { size_t t = idx[i]; for (size_t j = i; j + 1 < m; ++j) idx[j] = idx[j + 1]; idx[m - 1] = t; left[i] = m - i; } else { std::swap(idx[i], idx[m - left[i]]); return true; } } return false; }
        if (kind == 1) { while (i--) if (idx[i] != i + m - r) { ++idx[i]; for (size_t j = i + 1; j < r; ++j) idx[j] = idx[j - 1] + 1; return true; } return false; }
        while (i--) if (idx[i] != m - 1) { size_t t = idx[i] + 1; for (size_t j = i; j < r; ++j) idx[j] = t; return true; } return false;
    }
    bool next(V& o) override { if (done) return false; if (first) first = false; else if (!step()) return end(); std::vector<V> t; t.reserve(r); for (size_t i = 0; i < r; ++i) t.push_back(pool[idx[i]]); o = tuple(std::move(t)); return true; }
};
struct Group : It {                                // x: the value read and not given yet
    V key, target; const Obj* cur = nullptr; Group(const V& s, const V& g) : It("itertools.groupby") { src = s; f = g; } void gc_visit(const Visitor& g) override { It::gc_visit(g); g(key); g(target); }
    bool read() { V v; if (!pull(v)) return false; V k = f.set() ? callv(f, v) : v; x = v; key = k; return true; }
    bool next(V& o) override;
};
struct Member : It { Member(const V& parent, const V& k) : It("itertools._grouper") { src = parent; f = k; }
    bool next(V& o) override { V keep = src; auto g = keep.as<Group>(); if (g->cur != this) return false; if (!g->x.set() && !g->read()) return false; V a = f, b = g->key; if (!is_(a, b) && !eq(a, b)) return false; o = std::move(g->x); g->x = V(); return true; } };
bool Group::next(V& o) {
    V self(this); cur = nullptr; for (;;) { if (key.set()) { if (!target.set()) break; V a = target, b = key; if (!is_(a, b) && !eq(a, b)) break; } if (!read()) return false; }
    target = key; auto m = new Member(self, key); V r(m); cur = m; o = tuple({key, r}); return true;
}
struct Shared : Obj {                              // what the copies of a tee have not all read yet
    V it; std::deque<V> buf; int64_t base = 0; std::vector<int64_t*> readers; bool busy = false; Shared() : Obj(K_ELLIPSIS) { gc_track(this); } void gc_visit(const Visitor& g) override { g(it); for (auto& v : buf) g(v); }
    void trim() { int64_t m = INT64_MAX; for (auto p : readers) m = std::min(m, *p); while (!buf.empty() && base < m) { V old = std::move(buf.front()); buf.pop_front(); ++base; } }
};
struct Tee : It { int64_t at; Tee(const V& s, int64_t i) : It("itertools._tee"), at(i) { src = s; s.as<Shared>()->readers.push_back(&at); }
    ~Tee() override { if (!src.set()) return; auto s = src.as<Shared>(); auto& r = s->readers; for (size_t i = 0; i < r.size(); ++i) if (r[i] == &at) { r.erase(r.begin() + (std::ptrdiff_t)i); break; } s->trim(); }
    bool next(V& o) override {
        V keep = src; auto s = keep.as<Shared>(); if (at - s->base >= (int64_t)s->buf.size()) { if (s->busy) raise(E_RuntimeError, "cannot re-enter the tee iterator"); struct Busy { bool& b; explicit Busy(bool& x) : b(x) { b = true; } ~Busy() { b = false; } } busy(s->busy); V v, it = s->it; if (!iter_next(it, v)) return false; s->buf.push_back(v); }
        o = s->buf[(size_t)(at - s->base)]; bool last = at == s->base; ++at; if (last) s->trim(); return true;
    } };
int64_t bound(const V& v, const char* msg, bool at_least_one = false) {
    static int ix = intern("__index__"); V o; if (v.t != INT && v.t != BOOL && !(v.is(K_INST) && try_getattr(v, ix, o))) raise(E_ValueError, msg); int64_t n = integer(v); if (n < (at_least_one ? 1 : 0)) raise(E_ValueError, msg); return n;
}
int64_t chosen(const V& r, const char* what = "r must be non-negative") { int64_t n = integer(r); if (n < 0) raise(E_ValueError, what); return n; }
#define TYPE(n, ...) def(m, n, iter_type("itertools." n, __VA_ARGS__))
V choose(const Args& a, const char* full, const char* name, int kind) {
    known(a, 2, name, {"iterable", "r"}); V s = param(a, 0, "iterable", name, true), r = param(a, 1, "r", name, kind > 0); std::vector<V> p = to_vec(s); if (kind == 0 && r.set() && !r.none() && unwrapped(r).t != INT && unwrapped(r).t != BOOL && !unwrapped(r).is(K_BIG)) raise(E_TypeError, "Expected int as r");
    size_t k = !r.set() || (kind == 0 && r.none()) ? p.size() : (size_t)chosen(r); return V(new Choose(full, kind, std::move(p), k));
}
}
V mod_iter() {
    V m = new_module("_iter", {});
    TYPE("count", FN { known(a, 2, "count", {"start", "step"}); V s = param(a, 0, "start", ""), d = param(a, 1, "step", ""); if (!s.set()) s = V::Int(0); if (!d.set()) d = V::Int(1); if (!number_(s) || !number_(d)) raise(E_TypeError, "a number is required"); return V(new Count(s.t == BOOL ? V::Int(s.b) : s, d)); });
    TYPE("repeat", FN { known(a, 2, "repeat", {"object", "times"}); V o = param(a, 0, "object", "repeat", true), n = param(a, 1, "times", ""); return V(new Repeat(o, n.set() ? std::max<int64_t>(0, integer(n)) : -1)); });
    TYPE("cycle", FN { places(a, 1, 1, "cycle"); return V(new Cycle(iter(a[0]))); });
    TYPE("accumulate", FN { known(a, 2, "accumulate", {"iterable", "func", "initial"}); V s = iter(param(a, 0, "iterable", "accumulate", true)), f = param(a, 1, "func", ""), x = a.kwget("initial"); return V(new Accumulate(s, f.none() ? V() : f, x.none() ? V() : x)); });
    TYPE("islice", FN {
        places(a, 2, 4, "islice"); const char *all = "Indices for islice() must be None or an integer: 0 <= x <= sys.maxsize.", *one = "Stop argument for islice() must be None or an integer: 0 <= x <= sys.maxsize."; int64_t start = 0, stop = -1, step = 1;
        if (a.n == 2) { if (!a[1].none()) stop = bound(a[1], one); } else { if (!a[2].none()) stop = bound(a[2], one); if (!a[1].none()) start = bound(a[1], all); if (a.n > 3 && !a[3].none()) step = bound(a[3], "Step for islice() must be a positive integer or None.", true); }
        return V(new Slice(iter(a[0]), start, stop, step)); });
    TYPE("takewhile", FN { places(a, 2, 2, "takewhile"); return V(new Take(a[0], iter(a[1]))); });
    TYPE("dropwhile", FN { places(a, 2, 2, "dropwhile"); return V(new Drop(a[0], iter(a[1]))); });
    TYPE("filterfalse", FN { places(a, 2, 2, "filterfalse"); return V(new Refuse(a[0], iter(a[1]))); });
    TYPE("compress", FN { known(a, 2, "compress", {"data", "selectors"}); V d = iter(param(a, 0, "data", "compress", true)); return V(new Compress(d, iter(param(a, 1, "selectors", "compress", true)))); });
    TYPE("starmap", FN { places(a, 2, 2, "starmap"); return V(new Star(a[0], iter(a[1]))); });
    TYPE("pairwise", FN { places(a, 1, 1, "pairwise"); return V(new Pairs(iter(a[0]))); });
    TYPE("batched", FN { known(a, 2, "batched", {"iterable", "n", "strict"}); V s = param(a, 0, "iterable", "batched", true); int64_t n = integer(param(a, 1, "n", "batched", true)); V t = a.kwget("strict"); if (n < 1) raise(E_ValueError, "n must be at least one"); return V(new Batch(iter(s), n, t.set() && truth(t))); });
    TYPE("zip_longest", FN { V x = a.kwget("fillvalue"); if (a.kw && a.kw->v.size() > (x.set() ? 1u : 0u)) raise(E_TypeError, "zip_longest() got an unexpected keyword argument"); std::vector<V> s; for (int i = 0; i < a.n; ++i) s.push_back(iter(a[i])); return V(new Longest(std::move(s), x.set() ? x : V::Nil())); });
    TYPE("product", FN {
        V k = a.kwget("repeat"); if (a.kw && a.kw->v.size() > (k.set() ? 1u : 0u)) { for (auto& p : a.kw->v) if (name_str(p.first) != "repeat") raise(E_TypeError, "product() got an unexpected keyword argument '" + name_str(p.first) + "'"); }
        int64_t n = k.set() ? chosen(k, "repeat argument cannot be negative") : 1; auto p = new Product; V r(p); std::vector<std::vector<V>> from; if (n) for (int i = 0; i < a.n; ++i) from.push_back(to_vec(a[i])); for (int64_t i = 0; i < n && !from.empty(); ++i) p->from.insert(p->from.end(), from.begin(), from.end()); return r; });
    TYPE("permutations", FN { return choose(a, "itertools.permutations", "permutations", 0); });
    TYPE("combinations", FN { return choose(a, "itertools.combinations", "combinations", 1); });
    TYPE("combinations_with_replacement", FN { return choose(a, "itertools.combinations_with_replacement", "combinations_with_replacement", 2); });
    TYPE("groupby", FN { known(a, 2, "groupby", {"iterable", "key"}); V s = iter(param(a, 0, "iterable", "groupby", true)), k = param(a, 1, "key", ""); return V(new Group(s, k.none() ? V() : k)); });
    def(m, "tee", FN {
        places(a, 1, 2, "tee"); int64_t n = a.n > 1 ? integer(a[1]) : 2; if (n < 0) raise(E_ValueError, "n must be >= 0"); if (!n) return tuple({}); V it = iter(a[0]), s; int64_t at = 0;
        if (auto t = dynamic_cast<Tee*>(it.o)) { s = t->src; at = t->at; } else { auto h = new Shared; s = V(h); h->it = it; } std::vector<V> r; for (int64_t i = 0; i < n; ++i) r.push_back(V(new Tee(s, at))); return tuple(std::move(r)); });
    return m;
}
}

// _fiber: native half of pylib/greenlet/_greenlet.py. Every greenlet runs on a stack of its own: a fiber of Windows, a ucontext elsewhere.
#include "viper_ext.hpp"
#include <cxxabi.h>
#ifdef _WIN32
#include <windows.h>
#undef min
#undef max
#else
#include <sys/mman.h>
#include <ucontext.h>
#endif
namespace __cxxabiv1 { struct __cxa_eh_globals; extern "C" __cxa_eh_globals* __cxa_get_globals() noexcept; }      // not every cxxabi.h has it
namespace vp {
using namespace ext;
#define FN [](const Args& a) -> V
namespace {
const size_t STACK = 128u << 20;                   // only reserved: what is used takes memory
struct Green; struct Home;
struct Fiber {
#ifdef _WIN32
    void* h = nullptr;
#else
    ucontext_t c; void* room = nullptr;
#endif
    Home* home;                                    // the thread it belongs to
};
// What a switch hands over: the arguments of switch(), or an exception. V() as args: an exception.
struct Load { V args, kw, exc; void clear() { args = V(); kw = V(); exc = V(); } };
enum State { FRESH, ACTIVE, DEAD };
struct Green : Obj {                               // the state of a greenlet, its attribute _g
    V parent, run, context; Load in; Fiber* f = nullptr; Home* home = nullptr; State state = FRESH; bool main = false;
    Green() : Obj(K_ELLIPSIS) { gc_track(this); }
    void gc_visit(const Visitor& g) override { g(parent); g(run); g(context); g(in.args); g(in.kw); g(in.exc); }
    void gc_clear() override { V a, b, c; std::swap(a, parent); std::swap(b, run); std::swap(c, context); }
};
// A thread that has used greenlets. It outlives the thread: greenlets may still ask about it.
struct Home { V current, origin, trace, main; std::vector<Fiber*> idle; std::vector<V> doomed; Fiber own; Green* start = nullptr; bool over = false, dooming = false; };
thread_local Home* here = nullptr; int64_t homes = 0;
V *cls_green, *cls_exit, *cls_error, *cls_context;

Green& of(const V& o) {
    static const int id = intern("_g"); V* g = o.is(K_INST) ? o.as<InstObj>()->attrs.get(id) : nullptr;
    if (!g || !g->is(K_ELLIPSIS) || typeid(*g->o) != typeid(Green)) raise(E_TypeError, "Expected a greenlet, not " + type_name(o));
    return *static_cast<Green*>(g->o);
}
[[noreturn]] void error(const std::string& s) { throw PyExc(callv(*cls_error, str(s))); }
void thread_over() {                               // this thread ends: what is suspended in it cannot run any more
    Home* h = here; if (!h) return; here = nullptr; h->over = true; --homes;
    V a, b, c, d; std::swap(a, h->current); std::swap(b, h->main); std::swap(c, h->trace); std::swap(d, h->origin); std::vector<V> gone; std::swap(gone, h->doomed);
    for (Fiber* f : h->idle) {
#ifdef _WIN32
        DeleteFiber(f->h);
#else
        munmap(f->room, STACK);
#endif
        delete f;
    }
    h->idle.clear();
#ifdef _WIN32
    ConvertFiberToThread();
#endif
}
Home* home() {
    if (here) return here;
    auto h = new Home; h->own.home = h;
#ifdef _WIN32
    h->own.h = IsThreadAFiber() ? GetCurrentFiber() : ConvertThreadToFiberEx(nullptr, FIBER_FLAG_FLOAT_SWITCH); if (!h->own.h) { delete h; win_error((int)GetLastError()); }
#endif
    here = h; ++homes;
    V m = callv(*cls_green); Green& g = of(m); g.main = true; g.state = ACTIVE; g.home = h; g.f = &h->own; g.parent = V(); h->main = m; h->current = m; return h;
}

void body(Home* h);
#ifdef _WIN32
void WINAPI entry(void* p) { for (;;) body(static_cast<Fiber*>(p)->home); }
#else
void entry(unsigned lo, unsigned hi) { auto f = reinterpret_cast<Fiber*>((uintptr_t)lo | (uintptr_t)hi << 32); for (;;) body(f->home); }
#endif
Fiber* fiber(Home* h) {
    if (!h->idle.empty()) { Fiber* f = h->idle.back(); h->idle.pop_back(); return f; }
    auto f = new Fiber; f->home = h;
#ifdef _WIN32
    f->h = CreateFiberEx(1 << 16, STACK, FIBER_FLAG_FLOAT_SWITCH, entry, f); if (!f->h) { delete f; raise(E_MemoryError); }
#else
    void* m = mmap(nullptr, STACK, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0); if (m == MAP_FAILED) { delete f; raise(E_MemoryError); }
    mprotect(m, 1 << 16, PROT_NONE);               // the stack grows towards it
    f->room = m; getcontext(&f->c); f->c.uc_stack.ss_sp = m; f->c.uc_stack.ss_size = STACK; f->c.uc_link = nullptr; uintptr_t p = (uintptr_t)f;
    makecontext(&f->c, (void (*)())entry, 2, (unsigned)p, (unsigned)(p >> 32));
#endif
    return f;
}
void leap(Fiber* from, Fiber* to) {
#ifdef _WIN32
    (void)from; SwitchToFiber(to->h);
#else
    swapcontext(&from->c, &to->c);
#endif
}
// Leaves the stack of `from` for that of `to`, and comes back when somebody switches here. No reference to the greenlet of this stack may be alive on it.
struct Caught { void* first; uintptr_t n; };       // __cxa_eh_globals: the exceptions being handled
void jump(Fiber* from, Fiber* to) {
    auto e = reinterpret_cast<Caught*>(abi::__cxa_get_globals()); Caught mine = *e; *e = {}; bool was = away; int64_t depth = away_depth; away = false;
    { Unlocked u(Unlocked::STACK); leap(from, to); }
    *e = mine; away = was; away_depth = depth;
}

void allowed(const V& target, Home* h) {
    const V* p = &target; Home* t = nullptr; for (;;) { Green& g = of(*p); if (g.home) { t = g.home; break; } if (!g.parent.set()) break; p = &g.parent; }
    if (!t) error("cannot switch to a garbage collected greenlet"); if (t->over) error("cannot switch to a different thread (which happens to have exited)");
    if (t != h) error("Cannot switch to a different thread\n\tCurrent:  " + repr(h->main) + "\n\tExpected: " + repr(t->main));
}
// Finds who really runs next, starting it if needed, gives it the load and makes it the current one: only the jump is left.
Fiber* prepare(Home* h, V target, Load& load) {
    allowed(target, h);
    for (;;) {
        Green* g = &of(target); if (g->state == ACTIVE) break;
        if (g->state == DEAD) { V p = g->parent; if (!p.set()) error("cannot switch to a garbage collected greenlet"); target = p; continue; }
        static const int run = intern("run"); V f = getattr(target, run); allowed(target, h);      // may do anything, also start it
        if (g->state != FRESH) continue;
        g->f = fiber(h); g->run = f; g->state = ACTIVE; g->home = h; h->start = g; break;
    }
    Green& g = of(target); g.in = std::move(load); load.clear(); V*& slot = this_context(); Green& me = of(h->current);
    if (&g != &me) { me.context = slot ? *slot : V(); if (g.context.set() && !g.context.none()) { if (slot) *slot = g.context; else slot = new V(g.context); } else if (slot) { V* old = slot; slot = nullptr; delete old; } g.context = V(); }
    h->origin = std::move(h->current); h->current = std::move(target); return g.f;
}
void traced(Home* h, bool threw) {
    V from = std::move(h->origin); h->origin = V(); if (!h->trace.set()) return;
    V f = h->trace, now = h->current; try { callv(f, str(threw ? "throw" : "switch"), tuple({from, now})); } catch (PyExc&) { h->trace = V(); throw; }
}
void doomed(Home* h);
// On the stack of the greenlet that is now the current one: what it was given.
V arrived(Home* h) {
    Load in; { Green& g = of(h->current); in = std::move(g.in); g.in.clear(); } while (h->idle.size() > 64) { Fiber* f = h->idle.back(); h->idle.pop_back();
#ifdef _WIN32
        DeleteFiber(f->h);
#else
        munmap(f->room, STACK);
#endif
        delete f; }
    traced(h, in.exc.set()); if (in.exc.set()) throw PyExc(in.exc);
    if (!in.kw.set() || !len(in.kw)) return in.args; return len(in.args) ? tuple({in.args, in.kw}) : in.kw;
}
V go(const V& target, Load& load) {
    Home* h = home(); Fiber *to = prepare(h, target, load), *from = of(h->origin).f; if (from != to) jump(from, to); return arrived(h);
}
// The whole life of a greenlet. Nothing may be alive in the frame of entry() when it ends.
void run_whole(Home* h, Load& out) {
    Load in; V run; { Green& g = *h->start; h->start = nullptr; in = std::move(g.in); g.in.clear(); run = std::move(g.run); g.run = V(); }
    try {
        traced(h, in.exc.set()); if (in.exc.set()) throw PyExc(in.exc);
        KW kw; if (in.kw.set()) { ForIter it(in.kw); V k; while (it.next(k)) kw.v.push_back({intern(data(k)), getitem(in.kw, k)}); }
        V args = std::move(in.args); auto& v = args.as<TupleObj>()->v; out.args = tuple({call(run, Args{v.data(), (int)v.size(), kw.v.empty() ? nullptr : &kw})});
    } catch (PyExc& e) { if (isinstance(e.v, *cls_exit)) out.args = e.v; else out.exc = e.v; }
}
Fiber* next_of(Home* h, Load& out) {               // to the parent, or the parent of the parent if that fails
    V p; { Green& g = of(h->current); g.state = DEAD; g.f = nullptr; p = g.parent; }
    while (p.set()) {
        V up = of(p).parent; try { return prepare(h, p, out); } catch (PyExc& e) { out.clear(); out.exc = e.v; }
        p = up;
    }
    std::fprintf(stderr, "greenlet: ran out of parent greenlets while propagating exception; cannot continue\n"); std::fflush(stderr); std::abort();
}
void body(Home* h) {
    Fiber* mine = h->start->f; Fiber* to; { Load out; run_whole(h, out); to = next_of(h, out); }
    h->idle.push_back(mine); jump(mine, to);       // comes back to run another greenlet
}
V single(const V& r) { return r.is(K_TUPLE) && r.as<TupleObj>()->v.size() == 1 ? V(r.as<TupleObj>()->v[0]) : r; }
void kill(Home* h, const V& me, Green& g) {
    struct Parent { Green& g; V old; ~Parent() { g.parent = old; } } back{g, g.parent}; g.parent = h->current;
    Load l; l.exc = callv(*cls_exit, str("Killing the greenlet because all references have vanished.")); go(me, l);
}
void doomed(Home* h) {                             // those whose last reference another thread dropped
    if (h->dooming || h->doomed.empty()) return; struct On { Home* h; On(Home* x) : h(x) { h->dooming = true; } ~On() { h->dooming = false; } } on(h);
    while (!h->doomed.empty()) { V g = std::move(h->doomed.back()); h->doomed.pop_back(); Green& s = of(g); if (s.state == ACTIVE) kill(h, g, s); }
}
V green_switch(const Args& a) {
    if (!a.n) raise(E_TypeError, "unbound method greenlet.switch() needs an argument"); of(a[0]); Load l; l.args = tuple(std::vector<V>(a.a + 1, a.a + a.n));
    if (a.named()) { l.kw = dict(); for (auto& p : a.kw->v) l.kw.as<DictObj>()->put(name_val(p.first), p.second); } return single(go(a[0], l));
}
V *raised;
V green_throw(const Args& a) {
    if (!a.n) raise(E_TypeError, "unbound method greenlet.throw() needs an argument"); if (a.named()) raise(E_TypeError, "greenlet.throw() takes no keyword arguments"); if (a.n > 4) raise(E_TypeError, "throw() takes at most 3 arguments (" + std::to_string(a.n - 1) + " given)");
    Load l; V e = callv(*raised, a.n > 1 ? a[1] : *cls_exit, a.n > 2 ? a[2] : V::Nil(), a.n > 3 ? a[3] : V::Nil()); if (of(a[0]).state == DEAD && isinstance(e, *cls_exit)) l.args = tuple({e}); else l.exc = e; return single(go(a[0], l));
}
}
V mod_fiber() {
    V m = new_module("_fiber", {});
    def(m, "setup", FN {                           // (greenlet, GreenletExit, error, Context, what makes the exception of throw())
        raised = new V(a[4]); auto hook = [&](const char* name, NF f) { auto n = new NativeObj(name, f); n->meth = true; a[0].as<ClassObj>()->attrs.put(intern(name), V(n)); ++class_ver; }; hook("switch", green_switch); hook("throw", green_throw);
        cls_green = new V(a[0]); cls_exit = new V(a[1]); cls_error = new V(a[2]); cls_context = new V(a[3]); return V::Nil(); });
    def(m, "new", FN { V r(new Green); if (cls_green && here) r.as<Green>()->parent = here->current; return r; });
    def(m, "attach", FN { Green& g = of(a[0]); if (!g.parent.set() && !g.main) g.parent = home()->current; doomed(home()); return V::Nil(); });
    def(m, "homes", FN { return V::Int(homes); });
    def(m, "waiting", FN { return V::Int(here ? (int64_t)here->doomed.size() : 0); });
    def(m, "over", FN { thread_over(); return V::Nil(); });
    def(m, "getcurrent", FN { a.need(0, 0, "getcurrent"); Home* h = home(); doomed(h); return h->current; });
    def(m, "kill", FN {                            // its last reference is gone
        Green& g = of(a[0]); if (g.state != ACTIVE || g.main) return V::Nil(); if (g.home->over) { g.state = DEAD; return V::Nil(); }
        if (g.home != here) { g.home->doomed.push_back(a[0]); return V::Nil(); } kill(here, a[0], g); return V::Nil(); });
    def(m, "settrace", FN { a.need(1, 1, "settrace"); Home* h = home(); V old = h->trace; h->trace = a[0].none() ? V() : a[0]; return old.set() ? old : V::Nil(); });
    def(m, "gettrace", FN { a.need(0, 0, "gettrace"); Home* h = home(); return h->trace.set() ? h->trace : V::Nil(); });
    // (active, started, main, dead, in a thread that is over, the current one, number of its thread)
    def(m, "state", FN { Green& g = of(a[0]); bool over = g.home && g.home->over; bool on = g.state == ACTIVE && !over;
        return tuple({V::Bool(on), V::Bool(g.state != FRESH), V::Bool(g.main), V::Bool(g.state != FRESH && !on), V::Bool(over), V::Bool(here && here->current.set() && here->current.o == a[0].o), V::Int((int64_t)(uintptr_t)(over ? nullptr : g.home))}); });
    def(m, "active", FN { Green& g = of(a[0]); return V::Bool(g.state == ACTIVE && !g.home->over); });
    def(m, "run", FN { Green& g = of(a[0]); return g.run.set() && g.state == FRESH ? g.run : EllipsisV; });      // Ellipsis: none
    def(m, "set_run", FN { Green& g = of(a[0]); if (g.state != FRESH) raise(E_AttributeError, "run cannot be set after the start of the greenlet"); g.run = a[1].is(K_ELLIPSIS) ? V() : a[1]; return V::Nil(); });
    def(m, "parent", FN { Green& g = of(a[0]); return g.parent.set() ? g.parent : V::Nil(); });
    def(m, "set_parent", FN {
        Green& g = of(a[0]); if (g.main) raise(E_AttributeError, "cannot set the parent of a main greenlet"); Home* t = nullptr;
        for (V p = a[1]; p.set();) { if (p.o == a[0].o) raise(E_ValueError, "cyclic parent chain"); Green& q = of(p); t = q.home; V up = q.parent; p = up; }
        if (!t) raise(E_ValueError, "parent must not be garbage collected"); if (g.home && g.home != t) raise(E_ValueError, "parent cannot be on a different thread"); g.parent = a[1]; return V::Nil(); });
    def(m, "context", FN {
        Green& g = of(a[0]); if (here && here->current.set() && here->current.o == a[0].o) { V* c = this_context(); return c ? *c : V::Nil(); }
        if (g.home && !g.home->over && g.home->current.o == a[0].o) raise(E_ValueError, "cannot get context of a greenlet that is running in a different thread"); return g.context.set() ? g.context : V::Nil(); });
    def(m, "set_context", FN {
        Green& g = of(a[0]); if (!a[1].none() && !isinstance(a[1], *cls_context)) raise(E_TypeError, "greenlet context must be a contextvars.Context or None");
        if (here && here->current.set() && here->current.o == a[0].o) { V*& c = this_context(); V* old = c; c = a[1].none() ? nullptr : new V(a[1]); delete old; return V::Nil(); }
        if (g.home && !g.home->over && g.home->current.o == a[0].o) raise(E_ValueError, "cannot set context of a greenlet that is running in a different thread"); g.context = a[1].none() ? V() : a[1]; return V::Nil(); });
    return m;
}
}

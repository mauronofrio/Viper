// _lock: native half of pylib/_thread.py.
#include "viper_ext.hpp"
#include <typeinfo>
#ifdef _WIN32
#include <windows.h>
#undef min
#undef max
#else
#include <sys/syscall.h>
#include <unistd.h>
#endif
namespace vp {
using namespace ext;
#define FN [](const Args& a) -> V
namespace {
// `held` belongs to the global lock; park, made when somebody waits the first time, only puts waiting threads to sleep.
struct Lock { bool held = false; int64_t owner = 0, count = 0; int waiting = 0; Park* park = nullptr; ~Lock() { if (park) park->leave(); } };
int64_t next_id = 1; thread_local int64_t my_id = 0;
int64_t ident() { if (!my_id) my_id = next_id++; return my_id; }
// The methods of lock and RLock that never wait, in the place of those of pylib/_thread.py, which `slow` keeps for the other cases.
enum Slot { ACQUIRE, ENTER, RACQUIRE, RENTER, SLOTS };
V* slow[SLOTS];
Lock* of(const V& self) {                          // self._l
    static const int id = intern("_l"); V* h = self.is(K_INST) ? self.as<InstObj>()->attrs.get(id) : nullptr;
    return h && h->is(K_ELLIPSIS) && typeid(*h->o) == typeid(Handle<Lock*>) ? static_cast<Handle<Lock*>*>(h->o)->h : nullptr;
}
template <int S, bool AGAIN> V take(const Args& a) {
    Lock* l = a.n == 1 && (!a.kw || a.kw->v.empty()) ? of(a[0]) : nullptr;
    if (l) { int64_t me = AGAIN ? ident() : 0; if (!l->held) { l->held = true; l->owner = me; l->count = 1; return V::Bool(true); } if (AGAIN && l->owner == me) { ++l->count; return V::Bool(true); } }
    V f = *slow[S]; return call(f, a);
}
void give(Lock* l) { l->held = false; l->owner = 0; if (l->waiting) { { std::lock_guard<Mutex> k(l->park->m); ++l->park->released; } wake_later(l->park); } }
template <bool AGAIN> V drop(const Args& a) {
    Lock* l = a.n ? of(a[0]) : nullptr; if (!l) raise(E_TypeError, "a lock was expected");
    if (AGAIN) { if (!l->held || l->owner != ident()) raise(E_RuntimeError, "cannot release un-acquired lock"); if (--l->count) return V::Nil(); } else if (!l->held) raise(E_RuntimeError, "release unlocked lock");
    give(l); return V::Nil();
}
void hook(const V& cls, const char* name, NF f, int slot = -1) {
    auto& at = cls.as<ClassObj>()->attrs; int id = intern(name); if (slot >= 0) slow[slot] = new V(*at.get(id)); auto n = new NativeObj(name, f); n->meth = true; at.put(id, V(n)); ++class_ver;
}
// Context variables: every thread has a current context, an instance of the class in pylib/contextvars.py with its dict `_data` as first attribute.
V *cls_context, *cls_var, *slow_get, *unset;
V& context() { if (!ext::this_context()) ext::this_context() = new V(callv(*cls_context)); return *ext::this_context(); }
V var_get(const Args& a) {
    static const int name = intern("name"), def = intern("_default"), data = intern("_data");
    if (a.n >= 1 && a.n <= 2 && (!a.kw || a.kw->v.empty()) && a[0].is(K_INST) && a[0].as<InstObj>()->cls.o == cls_var->o) {
        auto& at = a[0].as<InstObj>()->attrs;
        if (!ext::this_context()) { if (a.n == 2) return a[1]; if (at.size() == 2 && at.begin()[1].id() == def && at.begin()[1].v.o != unset->o) return at.begin()[1].v; }      // reading does not make a context
        V& c = context(); auto& d = c.as<InstObj>()->attrs;
        if (at.size() == 2 && at.begin()[0].id() == name && at.begin()[1].id() == def && d.size() && d.begin()->id() == data && d.begin()->v.is(K_DICT)) {
            if (V* x = d.begin()->v.as<DictObj>()->get(a[0])) return *x; if (a.n == 2) return a[1];
        }
    }
    V f = *slow_get; return call(f, a);
}
// The other methods in the place of those of pylib/contextvars.py, which stay for the odd cases. A Context has _data, _entered and _shared, in this order.
V *cls_token, *missing, *slow_set, *slow_run;
bool plain(const V& v, const V* cls) { return v.is(K_INST) && v.as<InstObj>()->cls.o == cls->o; }
Attr* fields(const V& c) { static const int shared = intern("_shared"); auto& at = c.as<InstObj>()->attrs; return at.size() >= 3 && at.begin()[2].id() == shared && at.begin()->v.is(K_DICT) ? at.begin() : nullptr; }
V copy_of(const V& c) {
    static const int ids[] = {intern("_data"), intern("_entered"), intern("_shared")}; Attr* f = plain(c, cls_context) ? fields(c) : nullptr; static const int slow = intern("copy"); if (!f) return callm(c, slow);
    V d = f[0].v; c.as<InstObj>()->attrs.put(ids[2], V::Bool(true)); auto o = new InstObj; V r(o); o->cls = *cls_context; o->attrs.start(ids, {std::move(d), V::Bool(false), V::Bool(true)}); return r;
}
V var_set(const Args& a) {
    if (a.kw && !a.kw->v.empty()) raise(E_TypeError, "ContextVar.set() takes no keyword arguments"); if (a.n && a.n != 2) raise(E_TypeError, "ContextVar.set() takes exactly one argument (" + std::to_string(a.n - 1) + " given)");
    V c = context(); Attr* f = a.n == 2 && (!a.kw || a.kw->v.empty()) && plain(a[0], cls_var) ? fields(c) : nullptr; if (!f) { V s = *slow_set; return call(s, a); }
    static const int copy = intern("copy"), data = intern("_data"), shared = intern("_shared"), ids[] = {intern("var"), intern("old_value"), intern("_context"), intern("_used")};
    if (truth(f[2].v)) { auto& at = c.as<InstObj>()->attrs; V d = callm(f[0].v, copy); at.put(data, d); at.put(shared, V::Bool(false)); }
    V d = *c.as<InstObj>()->attrs.get(data); V* x = d.as<DictObj>()->get(a[0]); auto o = new InstObj; V r(o); o->cls = *cls_token; o->attrs.start(ids, {V(a[0]), x ? *x : *missing, V(c), V::Bool(false)}); setitem(d, a[0], a[1]); return r;
}
V run_in(const Args& a) {
    static const int entered = intern("_entered"); if (a.n == 1) raise(E_TypeError, "run() missing 1 required positional argument"); if (a.n < 2 || !plain(a[0], cls_context) || !fields(a[0]) || truth(fields(a[0])[1].v)) { V s = *slow_run; return call(s, a); }
    struct In { V self, old; ~In() { V* c = ext::this_context(); if (old.set()) *c = old; else { ext::this_context() = nullptr; delete c; } self.as<InstObj>()->attrs.put(entered, V::Bool(false)); } } in{a[0], ext::this_context() ? *ext::this_context() : V()}; context() = a[0]; a[0].as<InstObj>()->attrs.put(entered, V::Bool(true));
    V f = a[1]; return call(f, Args{a.a + 2, a.n - 2, a.kw});
}
}
V mod_lock() {
    V m = new_module("_lock", {});
    def(m, "new", FN { return handle<Lock*>(new Lock, [](Lock* l) { delete l; }); });
    def(m, "acquire", FN {                         // (lock, seconds; negative: for ever)
        Lock* l = get<Lock*>(a[0]); if (!l->held) return V::Bool(l->held = true);
        double s = number(a[1]); if (s == 0) return V::Bool(false);
        auto end = Clock::now() + std::chrono::microseconds((int64_t)(std::min(s, 1e9) * 1e6)); bool late = false, main = main_waits(); if (s < 0) end = Clock::now() + std::chrono::hours(1 << 20); ++l->waiting; if (!l->park) l->park = new (std::malloc(sizeof(Park))) Park; Park* const p = l->park;
        while (l->held && !late) {                 // m is taken before the global lock is given away, so no release is missed
            uint64_t seen; Unlocked* u; alignas(Unlocked) char room[sizeof(Unlocked)];
            { std::unique_lock<Mutex> k(p->m); seen = p->released; u = new (room) Unlocked;
              if (s < 0 && !main) while (p->released == seen) p->cv.wait(k); else {
                  auto stop = main ? std::min(end, Clock::now() + std::chrono::milliseconds(50)) : end; while (p->released == seen) {
                      double ms = std::chrono::duration<double, std::milli>(stop - Clock::now()).count(); if (ms <= 0) { late = stop == end; break; } p->cv.wait_ms(k, (uint32_t)std::min(std::ceil(ms), 1e9)); } } }     // the main thread looks for signals
            u->~Unlocked(); if (main) try { run_signals(); } catch (...) { --l->waiting; throw; }                        // after m is free again: a releasing thread may want it
        }
        --l->waiting; if (l->held) return V::Bool(false); return V::Bool(l->held = true); });
    def(m, "release", FN { Lock* l = get<Lock*>(a[0]); if (!l->held) return V::Bool(false); give(l); return V::Bool(true); });
    def(m, "locked", FN { return V::Bool(get<Lock*>(a[0])->held); });
    def(m, "ident", FN { return V::Int(ident()); });
    def(m, "setup", FN {                           // (lock, RLock)
        hook(a[0], "acquire", take<ACQUIRE, false>, ACQUIRE); hook(a[0], "__enter__", take<ENTER, false>, ENTER); hook(a[0], "release", drop<false>); hook(a[0], "__exit__", drop<false>);
        hook(a[1], "acquire", take<RACQUIRE, true>, RACQUIRE); hook(a[1], "__enter__", take<RENTER, true>, RENTER); hook(a[1], "release", drop<true>); hook(a[1], "__exit__", drop<true>); return V::Nil(); });
    def(m, "own", FN { Lock* l = get<Lock*>(a[0]); l->owner = integer(a[1]); l->count = integer(a[2]); return V::Nil(); });      // (lock, thread, times)
    def(m, "owner", FN { return V::Int(get<Lock*>(a[0])->owner); }); def(m, "count", FN { Lock* l = get<Lock*>(a[0]); return V::Int(l->held ? l->count : 0); });
    def(m, "setup_context", FN { unset = new V(a[4]); cls_context = new V(a[0]); cls_var = new V(a[1]); auto& at = a[1].as<ClassObj>()->attrs; slow_get = new V(*at.get(intern("get"))); hook(a[1], "get", var_get);      // (Context, ContextVar, Token, Token.MISSING)
        cls_token = new V(a[2]); missing = new V(a[3]); slow_set = new V(*at.get(intern("set"))); slow_run = new V(*a[0].as<ClassObj>()->attrs.get(intern("run"))); hook(a[1], "set", var_set); hook(a[0], "run", run_in); hook(a[0], "copy", FN { if (a.n != 1) raise(E_TypeError, "Context.copy() takes no arguments (" + std::to_string(a.n - 1) + " given)"); return copy_of(a[0]); }); return V::Nil(); });
    def(m, "copy_context", FN { if (a.n) raise(E_TypeError, "_contextvars.copy_context() takes no arguments (" + std::to_string(a.n) + " given)"); return copy_of(context()); });
    def(m, "context", FN { return context(); });
    def(m, "swap_context", FN { V old = context(); *ext::this_context() = a[0]; return old; });
    def(m, "running_loop", FN { V* l = ext::this_loop(); return l ? *l : V::Nil(); });
    def(m, "set_running_loop", FN { V* old = ext::this_loop(); ext::this_loop() = a[0].none() ? nullptr : new V(a[0]); delete old; return V::Nil(); });
    def(m, "drop_context", FN { V* c = ext::this_context(); ext::this_context() = nullptr; delete c; return V::Nil(); });
    def(m, "native_id", FN {
#ifdef _WIN32
        return V::Int((int64_t)GetCurrentThreadId()); });
#else
        return V::Int((int64_t)syscall(SYS_gettid)); });
#endif
    def(m, "start", FN { start_thread(a[0]); return V::Nil(); });
    return m;
}
}

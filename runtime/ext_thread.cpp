// _lock: native half of pylib/_thread.py.
#include "viper_ext.hpp"
#include <condition_variable>
#include <mutex>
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
// `held` belongs to the global lock; m and cv only put waiting threads to sleep.
struct Lock { bool held = false; int64_t owner = 0, count = 0; int waiting = 0; uint64_t released = 0; std::mutex m; std::condition_variable cv; };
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
void give(Lock* l) { l->held = false; l->owner = 0; if (l->waiting) { std::lock_guard<std::mutex> k(l->m); ++l->released; l->cv.notify_one(); } }
template <bool AGAIN> V drop(const Args& a) {
    Lock* l = a.n ? of(a[0]) : nullptr; if (!l) raise(E_TypeError, "a lock was expected");
    if (AGAIN) { if (!l->held || l->owner != ident()) raise(E_RuntimeError, "cannot release un-acquired lock"); if (--l->count) return V::Nil(); } else if (!l->held) raise(E_RuntimeError, "release unlocked lock");
    give(l); return V::Nil();
}
void hook(const V& cls, const char* name, NF f, int slot = -1) {
    auto& at = cls.as<ClassObj>()->attrs; int id = intern(name); if (slot >= 0) slow[slot] = new V(*at.get(id)); auto n = new NativeObj(name, f); n->meth = true; at.put(id, V(n)); ++class_ver;
}
// Context variables: every thread has a current context, an instance of the class in pylib/contextvars.py with its dict `_data` as first attribute.
V *cls_context, *cls_var, *slow_get; thread_local V* current = nullptr;
V& context() { if (!current) current = new V(callv(*cls_context)); return *current; }
V var_get(const Args& a) {
    static const int name = intern("name"), def = intern("_default"), data = intern("_data");
    if (a.n >= 1 && a.n <= 2 && (!a.kw || a.kw->v.empty()) && a[0].is(K_INST) && a[0].as<InstObj>()->cls.o == cls_var->o) {
        auto& at = a[0].as<InstObj>()->attrs; V& c = context(); auto& d = c.as<InstObj>()->attrs;
        if (!at.d.set() && at.v.size() == 2 && at.v[0].first == name && at.v[1].first == def && !d.d.set() && !d.v.empty() && d.v[0].first == data && d.v[0].second.is(K_DICT)) {
            if (V* x = d.v[0].second.as<DictObj>()->get(a[0])) return *x; if (a.n == 2) return a[1];
        }
    }
    V f = *slow_get; return call(f, a);
}
}
V mod_lock() {
    V m = new_module("_lock", {});
    def(m, "new", FN { return handle<Lock*>(new Lock, [](Lock* l) { delete l; }); });
    def(m, "acquire", FN {                         // (lock, seconds; negative: for ever)
        Lock* l = get<Lock*>(a[0]); if (!l->held) return V::Bool(l->held = true);
        double s = number(a[1]); if (s == 0) return V::Bool(false);
        auto end = Clock::now() + std::chrono::microseconds((int64_t)(std::min(s, 1e9) * 1e6)); bool late = false, main = main_waits(); if (s < 0) end = Clock::now() + std::chrono::hours(1 << 20); ++l->waiting;
        while (l->held && !late) {                 // m is taken before the global lock is given away, so no release is missed
            uint64_t seen; Unlocked* u; alignas(Unlocked) char room[sizeof(Unlocked)];
            { std::unique_lock<std::mutex> k(l->m); seen = l->released; u = new (room) Unlocked;
              auto free = [&] { return l->released != seen; }; if (s < 0 && !main) l->cv.wait(k, free); else {
                  auto stop = main ? std::min(end, Clock::now() + std::chrono::milliseconds(50)) : end; if (!l->cv.wait_until(k, stop, free)) late = stop == end; } }     // the main thread looks for signals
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
    def(m, "setup_context", FN { cls_context = new V(a[0]); cls_var = new V(a[1]); auto& at = a[1].as<ClassObj>()->attrs; slow_get = new V(*at.get(intern("get"))); hook(a[1], "get", var_get); return V::Nil(); });      // (Context, ContextVar)
    def(m, "context", FN { return context(); });
    def(m, "swap_context", FN { V old = context(); *current = a[0]; return old; });
    def(m, "drop_context", FN { V* c = current; current = nullptr; delete c; return V::Nil(); });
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

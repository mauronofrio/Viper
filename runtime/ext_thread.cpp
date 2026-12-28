// _lock: native half of pylib/_thread.py.
#include "viper_ext.hpp"
#include <condition_variable>
#include <mutex>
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
struct Lock { bool held = false; int waiting = 0; uint64_t released = 0; std::mutex m; std::condition_variable cv; };
int64_t next_id = 1; thread_local int64_t my_id = 0;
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
    def(m, "release", FN { Lock* l = get<Lock*>(a[0]); if (!l->held) return V::Bool(false); l->held = false; if (l->waiting) { std::lock_guard<std::mutex> k(l->m); ++l->released; l->cv.notify_one(); } return V::Bool(true); });
    def(m, "locked", FN { return V::Bool(get<Lock*>(a[0])->held); });
    def(m, "ident", FN { if (!my_id) my_id = next_id++; return V::Int(my_id); });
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

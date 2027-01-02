// The global lock and the threads. A program with one thread never touches the mutex.
#ifdef VIPER_CHECK_LOCK
}
bool vp_threads = false; thread_local bool vp_locked = false;
void vp_no_lock() {
    vp_threads = false; std::fprintf(stderr, "Viper: memory was used without the global lock, at");
#ifdef _WIN32
    void* b[12]; int n = CaptureStackBackTrace(1, 12, b, nullptr); for (int i = 0; i < n; ++i) std::fprintf(stderr, " %llx", (unsigned long long)((char*)b[i] - (char*)GetModuleHandle(nullptr)) + 0x140000000ull);
#endif
    std::fprintf(stderr, "\n"); std::fflush(stderr); std::_Exit(134);
}
namespace vp {
#define LOCKED(x) vp_locked = x
#define THREADS() if (!vp_threads) { vp_locked = true; vp_threads = true; }
#else
#define LOCKED(x)
#define THREADS()
#endif
std::atomic<bool> lock_wanted{false};
#ifdef _WIN32
void Mutex::lock() { AcquireSRWLockExclusive((SRWLOCK*)&p); } void Mutex::unlock() { ReleaseSRWLockExclusive((SRWLOCK*)&p); }
void CondVar::wait(std::unique_lock<Mutex>& l) { SleepConditionVariableSRW((CONDITION_VARIABLE*)&p, (SRWLOCK*)&l.mutex()->p, INFINITE, 0); }
bool CondVar::wait_ms(std::unique_lock<Mutex>& l, uint32_t ms) { return SleepConditionVariableSRW((CONDITION_VARIABLE*)&p, (SRWLOCK*)&l.mutex()->p, ms, 0); }
void CondVar::notify_one() { WakeConditionVariable((CONDITION_VARIABLE*)&p); } void CondVar::notify_all() { WakeAllConditionVariable((CONDITION_VARIABLE*)&p); }
#endif
static Mutex gl_m; static CondVar gl_free, gl_taken;
static bool gl_held = true, gl_used = false; static int gl_waiting = 0, gl_giving = 0; static uint64_t gl_turn = 0; int importing = 0;       // gl_giving: those who wait for another to take it
static Park* to_wake[4]; static int wakes = 0, grace = 0; static std::atomic<bool> lock_asked{false};      // lock_asked: by one that has waited for 5 ms; grace: how many more tick() before those in to_wake are woken anyway
static bool wake_all() { Park* w[4]; const int n = std::exchange(wakes, 0); std::copy(to_wake, to_wake + n, w); for (int i = 0; i < n; ++i) { w[i]->cv.notify_one(); w[i]->leave(); } return n; }
void wake_later(Park* p) { if (wakes == 4) wake_all(); ++p->uses; to_wake[wakes++] = p; grace = 64; lock_wanted = true; }
static void lock_take() {
    std::unique_lock<Mutex> l(gl_m); ++gl_waiting;
    while (gl_held) if (!gl_free.wait_ms(l, 5) && gl_held) { lock_asked = true; lock_wanted = true; }
    --gl_waiting; gl_held = true; ++gl_turn; lock_asked = false; lock_wanted = signals_pending(); if (lock_wanted) rec_limit = -1; if (gl_giving) gl_taken.notify_all(); l.unlock(); LOCKED(true);
}
static void lock_drop() {
    LOCKED(false); bool some; Park* w[4]; const int n = std::exchange(wakes, 0); for (int i = 0; i < n; ++i) w[i] = to_wake[i];
    { std::unique_lock<Mutex> l(gl_m); gl_held = false; some = gl_waiting; } if (some) gl_free.notify_one(); for (int i = 0; i < n; ++i) { w[i]->cv.notify_one(); w[i]->leave(); }
}
static void state_out(Unlocked& u) { unfold(); Soft::now = nullptr; u.fold = folds; folds = nullptr; u.line = cur_line; u.frame = Frame::top; u.depth = rec_depth; u.top = exc_base; u.gen = cur_gen; cur_gen = nullptr; u.exc = std::move(cur_exc); cur_exc = V(); }
static void state_in(Unlocked& u) { folds = static_cast<Fold*>(u.fold); cur_line = u.line; Frame::top = u.frame; rec_depth = u.depth; exc_base = u.top; cur_gen = static_cast<GenObj*>(u.gen); cur_exc = std::move(u.exc); }
Unlocked::Unlocked() : on(gl_used) { if (on) { state_out(*this); own_away = own; lock_drop(); } }
Unlocked::Unlocked(Other) : on(false), stack(true) { state_out(*this); shown = ReprGuard::top; ReprGuard::top = nullptr; Frame::top = nullptr; cur_line = 0; exc_base = nullptr; }
Unlocked::~Unlocked() {
    if (stack) { state_in(*this); ReprGuard::top = static_cast<ReprGuard*>(shown); } if (!on) return; int e = errno;
#ifdef _WIN32
    DWORD w = GetLastError(); lock_take(); SetLastError(w);
#else
    lock_take();
#endif
    own = own_away; state_in(*this); errno = e;
}
void lock_yield() {
    if (wakes) { const bool more = lock_asked || signals_pending() || gc_due; if (!more && --grace > 0) return; wake_all(); if (!more) { lock_wanted = false; if (lock_asked || signals_pending()) lock_wanted = true; return; } }
    run_signals(); if (gc_due) gc_look(); if (importing) return; Unlocked u; if (u.on) { std::unique_lock<Mutex> l(gl_m); uint64_t t = gl_turn; ++gl_giving; while (gl_waiting && gl_turn == t) gl_taken.wait(l); --gl_giving; } }
Locked::Locked(int64_t depth) { lock_take(); own = own_away; cur_line = 0; Frame::top = nullptr; rec_depth = depth; exc_base = nullptr; cur_exc = V(); }
Locked::~Locked() { cur_exc = V(); own_away = own; lock_drop(); }
void use_threads() { gl_used = true; THREADS(); }
void (*on_fault)() = nullptr;
// The modules being imported, by the threads that do it, and the modules other threads wait for
static const char* import_thread() { static thread_local char me; return &me; }
static std::unordered_map<const Obj*, const char*> importers; static std::unordered_map<const char*, const Obj*> import_waits; static std::mutex import_m; static std::condition_variable import_done;
Importing::Importing(const V& x) : m(x) { ++importing; m.as<ModuleObj>()->loading = true; importers[m.o] = import_thread(); }
Importing::~Importing() { --importing; m.as<ModuleObj>()->loading = false; importers.erase(m.o); import_done.notify_all(); }
void import_wait(const V& m) {
    const char* me = import_thread();
    while (m.set() && m.is(K_MODULE) && m.as<ModuleObj>()->loading) {
        const Obj* o = m.o; for (int k = 0; k < 1000; ++k) { auto i = importers.find(o); if (i == importers.end()) break; if (i->second == me) return; auto w = import_waits.find(i->second); if (w == import_waits.end()) break; o = w->second; }      // it waits for this thread: half a module is all there can be
        import_waits[me] = m.o; { Unlocked u; std::unique_lock<std::mutex> l(import_m); import_done.wait_for(l, std::chrono::milliseconds(20)); } import_waits.erase(me);
    }
}
namespace ext { void (*thread_over)() = nullptr; }
static void thread_main(V* f) {
    lock_take(); own = {}; cur_line = 0; Frame::top = nullptr; rec_depth = 0; exc_base = nullptr; cur_exc = V();
    try { callv(*f); } catch (PyExc&) {}
    delete f; cur_exc = V(); if (ext::thread_over) ext::thread_over(); lock_drop();
}
void helper_thread(void (*f)(void*), void* p) {
    THREADS(); struct Job { void (*f)(void*); void* p; }; auto j = (Job*)std::malloc(sizeof(Job)); *j = {f, p}; bool ok;
#ifdef _WIN32
    HANDLE h = CreateThread(nullptr, 0, [](void* x) -> DWORD { Job j = *(Job*)x; std::free(x); j.f(j.p); return 0; }, j, 0, nullptr); if ((ok = h)) CloseHandle(h);
#else
    pthread_t t; ok = !pthread_create(&t, nullptr, [](void* x) -> void* { Job j = *(Job*)x; std::free(x); j.f(j.p); return nullptr; }, j); if (ok) pthread_detach(t);
#endif
    if (!ok) { std::free(j); raise(E_RuntimeError, "can't start new thread"); }
}
void start_thread(const V& f) {
    V* p = new V(f); gl_used = true; THREADS(); const size_t stack = 128u << 20; bool ok;
#ifdef _WIN32
    HANDLE h = CreateThread(nullptr, stack, [](void* x) -> DWORD { thread_main((V*)x); return 0; }, p, STACK_SIZE_PARAM_IS_A_RESERVATION, nullptr); if ((ok = h)) CloseHandle(h);
#else
    pthread_attr_t at; pthread_attr_init(&at); pthread_attr_setstacksize(&at, stack); pthread_attr_setdetachstate(&at, PTHREAD_CREATE_DETACHED); pthread_t t;
    ok = !pthread_create(&t, &at, [](void* x) -> void* { thread_main((V*)x); return nullptr; }, p); pthread_attr_destroy(&at);
#endif
    if (!ok) { delete p; raise(E_RuntimeError, "can't start new thread"); }
}

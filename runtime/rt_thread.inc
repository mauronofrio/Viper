// The global lock and the threads. A program with one thread never touches the mutex.
std::atomic<bool> lock_wanted{false};
static std::mutex gl_m; static std::condition_variable gl_free, gl_taken;
static bool gl_held = true, gl_used = false; static int gl_waiting = 0; static uint64_t gl_turn = 0; static int importing = 0;
static void lock_take() {
    std::unique_lock<std::mutex> l(gl_m); ++gl_waiting;
    while (gl_held) if (gl_free.wait_for(l, std::chrono::milliseconds(5)) == std::cv_status::timeout && gl_held) lock_wanted = true;
    --gl_waiting; gl_held = true; ++gl_turn; lock_wanted = signals_pending(); if (lock_wanted) rec_limit = -1; gl_taken.notify_all();
}
static void lock_drop(bool hand_over) {            // hand_over: wait until somebody else had the lock
    std::unique_lock<std::mutex> l(gl_m); uint64_t t = gl_turn; gl_held = false; gl_free.notify_one();
    if (hand_over) while (gl_waiting && gl_turn == t) gl_taken.wait(l);
}
static void state_out(Unlocked& u) { u.line = cur_line; u.depth = rec_depth; u.top = exc_base; u.exc = std::move(cur_exc); cur_exc = V(); }
static void state_in(Unlocked& u) { cur_line = u.line; rec_depth = u.depth; exc_base = u.top; cur_exc = std::move(u.exc); }
Unlocked::Unlocked() : on(gl_used) { if (on) { state_out(*this); lock_drop(false); } }
Unlocked::~Unlocked() {
    if (!on) return; int e = errno;
#ifdef _WIN32
    DWORD w = GetLastError(); lock_take(); SetLastError(w);
#else
    lock_take();
#endif
    state_in(*this); errno = e;
}
void lock_yield() { run_signals(); if (importing) return; Unlocked u; if (u.on) { std::unique_lock<std::mutex> l(gl_m); uint64_t t = gl_turn; while (gl_waiting && gl_turn == t) gl_taken.wait(l); } }
Importing::Importing() { ++importing; } Importing::~Importing() { --importing; }
static void thread_main(V* f) {
    lock_take(); cur_line = 0; rec_depth = 0; exc_base = nullptr; cur_exc = V();
    try { callv(*f); } catch (PyExc&) {}
    delete f; cur_exc = V(); lock_drop(false);
}
void start_thread(const V& f) {
    gl_used = true; V* p = new V(f); const size_t stack = 128u << 20; bool ok;
#ifdef _WIN32
    HANDLE h = CreateThread(nullptr, stack, [](void* x) -> DWORD { thread_main((V*)x); return 0; }, p, STACK_SIZE_PARAM_IS_A_RESERVATION, nullptr); if ((ok = h)) CloseHandle(h);
#else
    pthread_attr_t at; pthread_attr_init(&at); pthread_attr_setstacksize(&at, stack); pthread_attr_setdetachstate(&at, PTHREAD_CREATE_DETACHED); pthread_t t;
    ok = !pthread_create(&t, &at, [](void* x) -> void* { thread_main((V*)x); return nullptr; }, p); pthread_attr_destroy(&at);
#endif
    if (!ok) { delete p; raise(E_RuntimeError, "can't start new thread"); }
}

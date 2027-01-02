// Signals. The C handler only takes note; the Python handler runs on the main thread at the next loop turn, call or end of a wait.
namespace ext { [[noreturn]] void os_error(int code); }
static const int NSIG_ = 65; static std::atomic<bool> sig_set[NSIG_]; static std::atomic<bool> sig_any{false}; static V sig_fn[NSIG_];
static thread_local bool on_main = false; static int64_t user_rec_limit = 1000;
#ifdef _WIN32
static HANDLE sig_event = nullptr;
#else
static pthread_t main_thread; static volatile int wake_fd = -1;
#endif
extern "C" void vp_on_signal(int sig) {
    int e = errno;
#ifdef _WIN32
    std::signal(sig, vp_on_signal);                                     // Windows forgets the handler at each signal
#else
    if (!pthread_equal(pthread_self(), main_thread)) { pthread_kill(main_thread, sig); errno = e; return; }     // it may be waiting
#endif
#ifndef _WIN32
    if (int fd = wake_fd; fd >= 0) { unsigned char b = (unsigned char)sig; ssize_t r = ::write(fd, &b, 1); (void)r; }
#endif
    sig_set[sig] = true; sig_any = true; lock_wanted = true; rec_limit = -1;                                    // the next tick() or Frame looks
#ifdef _WIN32
    SetEvent(sig_event);
#endif
    errno = e;
}
static void sig_install(int sig, bool dfl, bool ign) {
#ifdef _WIN32
    if (std::signal(sig, dfl ? SIG_DFL : ign ? SIG_IGN : vp_on_signal) == SIG_ERR) ext::os_error(errno);
#else
    struct sigaction s{}; s.sa_handler = dfl ? SIG_DFL : ign ? SIG_IGN : vp_on_signal; if (sigaction(sig, &s, nullptr)) ext::os_error(errno);       // no SA_RESTART: waits must end
#endif
}
void run_signals() {
    if (!on_main || !sig_any) return;
    sig_any = false; lock_wanted = wakes > 0; rec_limit = user_rec_limit;
#ifdef _WIN32
    ResetEvent(sig_event);
#endif
    for (int i = 0; i < NSIG_; ++i) if (sig_set[i].exchange(false)) {
        struct Rest { ~Rest() { for (auto& x : sig_set) if (x) { sig_any = true; lock_wanted = true; rec_limit = -1; } } } rest;         // if this one raises, the others wait for the next look
        if (sig_fn[i].set()) callv(sig_fn[i], V::Int(i), V::Nil()); else if (i == SIGINT) throw_exc(mkexc(V(E_KeyboardInterrupt), {}));
    }
}
#ifdef _WIN32
void* signal_event() { return on_main ? sig_event : nullptr; }
#endif
bool main_waits() { return on_main; }
bool signals_pending() { return on_main && sig_any; }
void wait_seconds(double s) {                                           // the whole time, unless a handler raises
    auto end = std::chrono::steady_clock::now() + std::chrono::duration<double>(std::min(s, 1e9));
    for (;;) {
        double left = std::chrono::duration<double>(end - std::chrono::steady_clock::now()).count(); if (left < 0) left = 0;
        { Unlocked u;
#ifdef _WIN32
          if (on_main && left >= 0.02) WaitForSingleObject(sig_event, (DWORD)std::min(left * 1000, 4e9)); else std::this_thread::sleep_for(std::chrono::duration<double>(left)); }
#else
          timespec t{(time_t)left, (long)((left - (double)(time_t)left) * 1e9)}; nanosleep(&t, nullptr); }
#endif
        run_signals(); if (std::chrono::steady_clock::now() >= end) return;
    }
}
static void gc_look() {                                                // at a tick() or Frame
    if (!sig_any) { lock_wanted = wakes > 0; rec_limit = user_rec_limit; }
    if (gc_on) gc::collect(false); gc_due = false; gc_arm();
}
void Frame::deep() {
    if (sig_any) { --rec_depth; rec_limit = user_rec_limit; run_signals(); ++rec_depth; }
    if (gc_due) { --rec_depth; gc_look(); ++rec_depth; }
    if (rec_depth > rec_limit) { --rec_depth; too_deep(); }
}
static void sig_start() {
    on_main = true;
#ifdef _WIN32
    sig_event = CreateEventW(nullptr, TRUE, FALSE, nullptr);
#else
    main_thread = pthread_self(); std::signal(SIGPIPE, SIG_IGN);
#endif
    auto old = std::signal(SIGINT, vp_on_signal); if (old == SIG_IGN) std::signal(SIGINT, SIG_IGN); else sig_install(SIGINT, false, false);
}
#ifndef _WIN32
void forked() {                                    // in the child: this is the only thread left, and it holds the lock
    new (&gl_m) Mutex; new (&gl_free) CondVar; new (&gl_taken) CondVar; gl_held = true; gl_waiting = gl_giving = wakes = 0; lock_wanted = lock_asked = false; on_main = true; main_thread = pthread_self();
}
#endif

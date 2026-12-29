// _mp: what multiprocessing needs of the system. pylib/_multiprocessing.py and _winapi.py build CPython's modules on it.
#include "viper_ext.hpp"
#ifdef _WIN32
#include <windows.h>
#undef min
#undef max
#else
#include <fcntl.h>
#include <limits.h>
#include <semaphore.h>
#include <sys/mman.h>
#include <time.h>
#endif
namespace vp {
using namespace ext;
#define FN [](const Args& a) -> V
#ifdef _WIN32
static HANDLE hv(const V& v) { return (HANDLE)(intptr_t)integer(v); }
static V vh(HANDLE h) { return V::Int((int64_t)(intptr_t)h); }
static std::wstring wide(const V& v) { return wide_text(text(v)); }
static V num(DWORD x) { return V::Int((int64_t)x); }
[[noreturn]] static void fail() { win_error((int)GetLastError()); }
// An operation under way: the system writes in these fields until it ends.
struct Ov { HANDLE file; OVERLAPPED o{}; std::string data; bool pending = false, done = false; explicit Ov(HANDLE h) : file(h) { o.hEvent = CreateEventW(nullptr, TRUE, FALSE, nullptr); } };
static void end(Ov* v) {
    if (v->pending) { DWORD n; int e = (int)GetLastError(); if (CancelIoEx(v->file, &v->o) || GetLastError() == ERROR_NOT_FOUND) GetOverlappedResult(v->file, &v->o, &n, TRUE); else { SetLastError(e); return; } SetLastError(e); }     // cannot be freed while in use
    CloseHandle(v->o.hEvent); delete v;
}
static V started(Ov* v, V h, int ok) {          // (operation, error code)
    DWORD e = ok ? 0 : GetLastError(); if (e == ERROR_IO_PENDING) v->pending = true; else if (e && e != ERROR_MORE_DATA) win_error((int)e); return tuple({h, num(e)});
}
static DWORD wait_for(std::vector<HANDLE>& hs, bool all, DWORD ms) {       // Ctrl+C ends it on the main thread
    size_t n = hs.size(); HANDLE s = all ? nullptr : (HANDLE)signal_event(); if (s) hs.push_back(s);
    DWORD r; { Unlocked u; r = WaitForMultipleObjects((DWORD)hs.size(), hs.data(), all, ms); } if (r == WAIT_FAILED) fail();
    if (s) { hs.pop_back(); if (r == WAIT_OBJECT_0 + n) { run_signals(); os_error(EINTR); } } return r;
}
static std::vector<HANDLE> handles(const V& v) { std::vector<HANDLE> r; for (auto& x : to_vec(v)) r.push_back(hv(x)); return r; }
#endif
V mod_mp() {
    V m = new_module("_mp", {});
#ifdef _WIN32
    def(m, "sem_new", FN { HANDLE h = CreateSemaphoreW(nullptr, (LONG)integer(a[0]), (LONG)integer(a[1]), nullptr); if (!h) fail(); return vh(h); });
    def(m, "sem_wait", FN {                         // handle, milliseconds
        HANDLE h = hv(a[0]); if (WaitForSingleObject(h, 0) == WAIT_OBJECT_0) return V::Bool(true); DWORD ms = (DWORD)integer(a[1]); if (!ms) return V::Bool(false);
        std::vector<HANDLE> hs{h}; return V::Bool(wait_for(hs, false, ms) == WAIT_OBJECT_0); });
    def(m, "sem_post", FN { if (ReleaseSemaphore(hv(a[0]), 1, nullptr)) return V::Bool(true); if (GetLastError() == ERROR_TOO_MANY_POSTS) return V::Bool(false); fail(); });
    def(m, "sem_value", FN { HANDLE h = hv(a[0]); LONG n = 0; DWORD r = WaitForSingleObject(h, 0); if (r == WAIT_TIMEOUT) return V::Int(0); if (r != WAIT_OBJECT_0 || !ReleaseSemaphore(h, 1, &n)) fail(); return V::Int((int64_t)n + 1); });
    def(m, "sem_close", FN { CloseHandle(hv(a[0])); return V::Nil(); });
    def(m, "last_error", FN { return num(GetLastError()); });
    def(m, "open_process", FN { HANDLE h = OpenProcess((DWORD)integer(a[0]), truth(a[1]), (DWORD)integer(a[2])); if (!h) fail(); return vh(h); });
    def(m, "named_pipe", FN { std::wstring n = wide(a[0]); DWORD x[6]; for (int i = 0; i < 6; ++i) x[i] = (DWORD)integer(a[i + 1]); HANDLE h = CreateNamedPipeW(n.c_str(), x[0], x[1], x[2], x[3], x[4], x[5], nullptr); if (h == INVALID_HANDLE_VALUE) fail(); return vh(h); });
    def(m, "create_file", FN { std::wstring n = wide(a[0]); DWORD x[4]; for (int i = 0; i < 4; ++i) x[i] = (DWORD)integer(a[i + 1]); HANDLE h; { Unlocked u; h = CreateFileW(n.c_str(), x[0], x[1], nullptr, x[2], x[3], nullptr); } if (h == INVALID_HANDLE_VALUE) fail(); return vh(h); });
    def(m, "pipe_state", FN { DWORD x[3]; DWORD* p[3]; for (int i = 0; i < 3; ++i) { p[i] = a[i + 1].none() ? nullptr : &x[i]; if (p[i]) x[i] = (DWORD)integer(a[i + 1]); } if (!SetNamedPipeHandleState(hv(a[0]), p[0], p[1], p[2])) fail(); return V::Nil(); });
    def(m, "wait_pipe", FN { std::wstring n = wide(a[0]); DWORD t = (DWORD)integer(a[1]); int ok; { Unlocked u; ok = WaitNamedPipeW(n.c_str(), t); } if (!ok) fail(); return V::Nil(); });
    def(m, "peek", FN {                             // handle, size
        std::string s((size_t)integer(a[1]), 0); DWORD n = 0, avail = 0, left = 0; if (!PeekNamedPipe(hv(a[0]), s.empty() ? nullptr : &s[0], (DWORD)s.size(), &n, &avail, &left)) fail();
        if (s.empty()) return tuple({num(avail), num(left)}); s.resize(n); return tuple({bytes(s), num(avail), num(left)}); });
    def(m, "connect", FN {                          // handle, overlapped
        HANDLE h = hv(a[0]); if (!truth(a[1])) { int ok; { Unlocked u; ok = ConnectNamedPipe(h, nullptr); } if (!ok) fail(); return V::Nil(); }
        auto v = new Ov(h); V r = handle<Ov*>(v, end); int ok = ConnectNamedPipe(h, &v->o); DWORD e = ok ? 0 : GetLastError(); if (e == ERROR_IO_PENDING) v->pending = true; else if (e == ERROR_PIPE_CONNECTED) SetEvent(v->o.hEvent); else if (e) win_error((int)e); return r; });
    def(m, "read", FN {                             // handle, size, overlapped
        HANDLE h = hv(a[0]); std::string s((size_t)integer(a[1]), 0); if (truth(a[2])) { auto v = new Ov(h); V r = handle<Ov*>(v, end); v->data = std::move(s); return started(v, r, ReadFile(h, &v->data[0], (DWORD)v->data.size(), nullptr, &v->o)); }
        DWORD n = 0; int ok; { Unlocked u; ok = ReadFile(h, &s[0], (DWORD)s.size(), &n, nullptr); } DWORD e = ok ? 0 : GetLastError(); if (e && e != ERROR_MORE_DATA) win_error((int)e); s.resize(n); return tuple({bytes(s), num(e)}); });
    def(m, "write", FN {                            // handle, data, overlapped
        HANDLE h = hv(a[0]); std::string s = data(a[1]); if (truth(a[2])) { auto v = new Ov(h); V r = handle<Ov*>(v, end); v->data = std::move(s); return started(v, r, WriteFile(h, v->data.data(), (DWORD)v->data.size(), nullptr, &v->o)); }
        DWORD n = 0; int ok; { Unlocked u; ok = WriteFile(h, s.data(), (DWORD)s.size(), &n, nullptr); } if (!ok) fail(); return tuple({num(n), V::Int(0)}); });
    def(m, "ov_event", FN { return vh(get<Ov*>(a[0])->o.hEvent); });
    def(m, "ov_cancel", FN { auto v = get<Ov*>(a[0]); if (v->pending && !CancelIoEx(v->file, &v->o) && GetLastError() != ERROR_NOT_FOUND) fail(); return V::Nil(); });
    def(m, "ov_result", FN {                        // operation, wait: (bytes moved, error code)
        auto v = get<Ov*>(a[0]); DWORD n = 0; int w = truth(a[1]), ok; { Unlocked u; ok = GetOverlappedResult(v->file, &v->o, &n, w); } DWORD e = ok ? 0 : GetLastError();
        if (e == ERROR_IO_INCOMPLETE) return tuple({num(n), num(e)}); v->pending = false; if (e && e != ERROR_MORE_DATA && e != ERROR_OPERATION_ABORTED) win_error((int)e); v->done = true; if (v->data.size() > n) v->data.resize(n); return tuple({num(n), num(e)}); });
    def(m, "ov_data", FN { auto v = get<Ov*>(a[0]); return v->done ? bytes(v->data) : V::Nil(); });
    def(m, "wait_many", FN { auto hs = handles(a[0]); if (hs.empty() || hs.size() > MAXIMUM_WAIT_OBJECTS - 1) raise(E_ValueError, "need at most 63 handles, got a sequence of length " + std::to_string(hs.size())); return num(wait_for(hs, truth(a[1]), (DWORD)integer(a[2]))); });
    def(m, "create_mapping", FN { uint64_t n = (uint64_t)integer(a[2]); std::wstring w = a[3].none() ? L"" : wide(a[3]); SetLastError(0); HANDLE h = CreateFileMappingW(hv(a[0]), nullptr, (DWORD)integer(a[1]), (DWORD)(n >> 32), (DWORD)n, a[3].none() ? nullptr : w.c_str()); DWORD e = GetLastError(); if (!h) win_error((int)e); return tuple({vh(h), num(e)}); });
    def(m, "open_mapping", FN { std::wstring w = wide(a[2]); HANDLE h = OpenFileMappingW((DWORD)integer(a[0]), truth(a[1]), w.c_str()); if (!h) fail(); return vh(h); });
    def(m, "map_view", FN { uint64_t off = (uint64_t)integer(a[2]); void* p = MapViewOfFile(hv(a[0]), (DWORD)integer(a[1]), (DWORD)(off >> 32), (DWORD)off, (SIZE_T)integer(a[3])); if (!p) fail(); return V::Int((int64_t)(intptr_t)p); });
    def(m, "unmap_view", FN { if (!UnmapViewOfFile((void*)(intptr_t)integer(a[0]))) fail(); return V::Nil(); });
    def(m, "view_size", FN { MEMORY_BASIC_INFORMATION b; if (!VirtualQuery((void*)(intptr_t)integer(a[0]), &b, sizeof b)) fail(); return V::Int((int64_t)b.RegionSize); });
#else
    def(m, "sem_max", V::Int((int64_t)SEM_VALUE_MAX));
    def(m, "shm_open", FN { std::string n = text(a[0]); int fd = shm_open(n.c_str(), (int)integer(a[1]) | O_CLOEXEC, (mode_t)integer(a[2])); if (fd < 0) os_error(errno); return V::Int(fd); });
    def(m, "shm_unlink", FN { std::string n = text(a[0]); if (shm_unlink(n.c_str())) os_error(errno); return V::Nil(); });
    def(m, "sem_new", FN {                          // name, value, whether to remove the name at once
        std::string n = text(a[0]); sem_t* s = sem_open(n.c_str(), O_CREAT | O_EXCL, 0600, (unsigned)integer(a[1])); if (s == SEM_FAILED) os_error(errno); if (truth(a[2])) sem_unlink(n.c_str()); return V::Int((int64_t)(intptr_t)s); });
    def(m, "sem_open", FN { std::string n = text(a[0]); sem_t* s = sem_open(n.c_str(), 0); if (s == SEM_FAILED) os_error(errno); return V::Int((int64_t)(intptr_t)s); });
    def(m, "sem_unlink", FN { std::string n = text(a[0]); if (sem_unlink(n.c_str())) os_error(errno); return V::Nil(); });
    def(m, "sem_wait", FN {                         // semaphore, seconds or None
        sem_t* s = (sem_t*)(intptr_t)integer(a[0]); if (sem_trywait(s) == 0) return V::Bool(true); bool forever = a[1].none(); double t = forever ? 0 : number(a[1]); if (!forever && t <= 0) return V::Bool(false);
        timespec end; clock_gettime(CLOCK_REALTIME, &end); if (!forever) { t = std::min(t, 1e9); end.tv_sec += (time_t)t; end.tv_nsec += (long)((t - (double)(time_t)t) * 1e9); if (end.tv_nsec >= 1000000000) { end.tv_nsec -= 1000000000; ++end.tv_sec; } }
        for (;;) { int r, e; { Unlocked u; r = forever ? sem_wait(s) : sem_timedwait(s, &end); e = errno; } if (!r) return V::Bool(true); if (e == ETIMEDOUT) return V::Bool(false); if (e != EINTR) os_error(e); run_signals(); } });
    def(m, "sem_post", FN { if (sem_post((sem_t*)(intptr_t)integer(a[0]))) os_error(errno); return V::Bool(true); });
    def(m, "sem_value", FN { int n = 0; if (sem_getvalue((sem_t*)(intptr_t)integer(a[0]), &n)) os_error(errno); return V::Int(std::max(n, 0)); });
    def(m, "sem_close", FN { sem_close((sem_t*)(intptr_t)integer(a[0])); return V::Nil(); });
#endif
    return m;
}
}

// _proc: processes and pipes. pylib/_winapi.py, msvcrt.py and _viper_pipe.py build the modules that subprocess needs.
#include "viper_ext.hpp"
#include <condition_variable>
#include <atomic>
#include <cstdlib>
#include <mutex>
#ifdef _WIN32
#include <windows.h>
#include <conio.h>
#include <fcntl.h>
#include <io.h>
#include <sys/locking.h>
#else
#include <fcntl.h>
#include <grp.h>
#include <signal.h>
#include <sys/stat.h>
#ifdef __linux__
#include <sys/syscall.h>
#endif
#include <unistd.h>
#define _read read
#define _write write
#define _close close
#endif
namespace vp {
using namespace ext;
#define FN [](const Args& a) -> V
// Reads a pipe to its end in the background, so the other pipes of the process cannot block. The thread touches no Python object.
// It does not hold the global lock, so its memory comes from malloc.
struct Drain {
    std::mutex m; std::condition_variable cv; char* p = nullptr; size_t n = 0, cap = 0; bool done = false; std::atomic<int> refs{2}; int fd = 0;
    static void drop(Drain* d) { if (--d->refs == 0) { std::free(d->p); d->~Drain(); std::free(d); } }
};
static void drain(void* x) {
    auto d = (Drain*)x; char* b = (char*)std::malloc(65536);
    for (;;) {
        int n = (int)_read(d->fd, b, 65536); std::lock_guard<std::mutex> l(d->m); if (n <= 0) break;
        if (d->n + n > d->cap) { size_t c = std::max(d->cap * 2, d->n + n); char* q = (char*)std::realloc(d->p, c); if (!q) break; d->p = q; d->cap = c; } std::memcpy(d->p + d->n, b, n); d->n += n;
    }
    std::free(b); { std::lock_guard<std::mutex> l(d->m); d->done = true; } d->cv.notify_all(); Drain::drop(d);
}
#ifdef _WIN32
static HANDLE hv(const V& v) { return (HANDLE)(intptr_t)integer(v); }
static V vh(HANDLE h) { return V::Int((int64_t)(intptr_t)h); }
static std::wstring wide(const V& v) { std::wstring w = wide_text(data(v)); if (w.find(L'\0') != std::wstring::npos) raise(E_ValueError, "embedded null character"); return w; }
// Failures are (code, errno, message) for the Python side, that raises the OSError.
static V failure() {
    DWORD e = GetLastError(); wchar_t w[512]; DWORD n = FormatMessageW(FORMAT_MESSAGE_FROM_SYSTEM | FORMAT_MESSAGE_IGNORE_INSERTS, nullptr, e, 0, w, 512, nullptr); while (n && (w[n - 1] <= L' ' || w[n - 1] == L'.')) --n;
    char b[2048]; int k = WideCharToMultiByte(CP_UTF8, 0, w, (int)n, b, sizeof b, nullptr, nullptr); int err = e == ERROR_FILE_NOT_FOUND || e == ERROR_PATH_NOT_FOUND || e == ERROR_INVALID_NAME || e == ERROR_BAD_PATHNAME || e == ERROR_DIRECTORY ? 2 : e == ERROR_ACCESS_DENIED || e == ERROR_SHARING_VIOLATION ? 13 : e == ERROR_INVALID_HANDLE ? 9 : e == ERROR_BAD_EXE_FORMAT ? 8 : e == ERROR_BROKEN_PIPE || e == ERROR_NO_DATA ? 32 : 22;
    if (e == ERROR_DIRECTORY) err = 20; if (e == ERROR_INVALID_NAME || e == ERROR_FILENAME_EXCED_RANGE) err = e == ERROR_INVALID_NAME ? 22 : 2;
    return tuple({V::Int((int64_t)e), V::Int(err), str(std::string(b, k))});
}
static V create(const Args& a) {     // executable, command line, inherit, flags, environment, directory, startup info
    std::wstring app, cmd, dir, env; bool has_app = !a[0].none(), has_cmd = !a[1].none(), has_dir = !a[5].none(); if (has_app) app = wide(a[0]); if (has_cmd) cmd = wide(a[1]); if (has_dir) dir = wide(a[5]);
    if (!a[4].none()) { for (auto& kv : to_vec(a[4])) env += wide(kv) + L'\0'; if (env.empty()) env += L'\0'; env += L'\0'; }
    STARTUPINFOEXW si{}; si.StartupInfo.cb = sizeof si; auto s = to_vec(a[6]); si.StartupInfo.dwFlags = (DWORD)integer(s[0]); si.StartupInfo.hStdInput = hv(s[1]); si.StartupInfo.hStdOutput = hv(s[2]); si.StartupInfo.hStdError = hv(s[3]); si.StartupInfo.wShowWindow = (WORD)integer(s[4]);
    std::vector<HANDLE> hs; for (auto& h : to_vec(s[5])) hs.push_back(hv(h)); std::vector<char> room; DWORD flags = (DWORD)integer(a[3]) | EXTENDED_STARTUPINFO_PRESENT | CREATE_UNICODE_ENVIRONMENT; bool inherit = truth(a[2]);
    if (!hs.empty()) { SIZE_T n = 0; InitializeProcThreadAttributeList(nullptr, 1, 0, &n); room.resize(n); si.lpAttributeList = (LPPROC_THREAD_ATTRIBUTE_LIST)room.data(); if (!InitializeProcThreadAttributeList(si.lpAttributeList, 1, 0, &n) || !UpdateProcThreadAttribute(si.lpAttributeList, 0, PROC_THREAD_ATTRIBUTE_HANDLE_LIST, hs.data(), hs.size() * sizeof(HANDLE), nullptr, nullptr)) return failure(); }
    PROCESS_INFORMATION pi{}; int ok = CreateProcessW(has_app ? app.c_str() : nullptr, has_cmd ? &cmd[0] : nullptr, nullptr, nullptr, inherit, flags, a[4].none() ? nullptr : &env[0], has_dir ? dir.c_str() : nullptr, &si.StartupInfo, &pi);
    V r = ok ? tuple({vh(pi.hProcess), vh(pi.hThread), V::Int((int64_t)pi.dwProcessId), V::Int((int64_t)pi.dwThreadId)}) : failure(); if (si.lpAttributeList) DeleteProcThreadAttributeList(si.lpAttributeList); return r;
}
#else
// The child between fork and exec, as CPython's child_exec. It must not allocate: another thread may have held the lock of malloc.
struct Child {
    std::vector<char*> argv, envp, files; std::vector<int> keep; const char* cwd = nullptr; int p2cread, p2cwrite, c2pread, c2pwrite, errread, errwrite, errpipe_read, errpipe_write; bool close_fds, signals, setsid; int64_t pgid, umask;
    bool has_gid = false, has_uid = false, has_groups = false; gid_t gid = 0; uid_t uid = 0; std::vector<gid_t> groups; V before;
    static bool inherit(int fd) { int f = fcntl(fd, F_GETFD); return f >= 0 && fcntl(fd, F_SETFD, f & ~FD_CLOEXEC) >= 0; }
    static void close_range_(int from, int to) {        // to < 0: all
#ifdef SYS_close_range
        if (syscall(SYS_close_range, (unsigned)from, to < 0 ? ~0u : (unsigned)to, 0) == 0) return;
#endif
        long top = to < 0 ? sysconf(_SC_OPEN_MAX) : to + 1; if (top < 0 || top > 1 << 20) top = 1 << 20; for (long i = from; i < top; ++i) ::close((int)i);
    }
    const char* run() {                                 // returns only after a failure, with errno: what to tell the parent
        for (int fd : keep) if (fd != errpipe_write && !inherit(fd)) return "noexec";
        for (int fd : {p2cwrite, c2pread, errread, errpipe_read}) if (fd >= 0) ::close(fd);
        if (c2pwrite == 0 && (c2pwrite = dup(c2pwrite)) < 0) return "noexec";
        while (errwrite == 0 || errwrite == 1) if ((errwrite = dup(errwrite)) < 0) return "noexec";
        int from[3] = {p2cread, c2pwrite, errwrite}; for (int i = 0; i < 3; ++i) if (from[i] == i) { if (!inherit(i)) return "noexec"; } else if (from[i] >= 0 && dup2(from[i], i) < 0) return "noexec";
        if (cwd && chdir(cwd)) return "noexec:chdir";
        if (umask >= 0) ::umask((mode_t)umask); if (signals) { signal(SIGPIPE, SIG_DFL); signal(SIGXFSZ, SIG_DFL); }
        if (setsid) ::setsid(); if (pgid >= 0 && setpgid(0, (pid_t)pgid)) return "noexec";
        if (has_groups && setgroups(groups.size(), groups.data())) return "noexec"; if (has_gid && setregid(gid, gid)) return "noexec"; if (has_uid && setreuid(uid, uid)) return "noexec";
        if (!before.none()) { try { callv(before); } catch (PyExc&) { errno = 0; return "Exception occurred in preexec_fn."; } }
        if (close_fds) { int at = 3; for (int fd : keep) if (fd >= at) { if (fd > at) close_range_(at, fd - 1); at = fd + 1; } close_range_(at, -1); }
        int why = 0; for (char* f : files) if (f) { execve(f, argv.data(), envp.data()); if (errno != ENOENT && errno != ENOTDIR && !why) why = errno; } if (why) errno = why; return "";
    }
};
static V fork_exec(const Args& a) {
    std::vector<std::string> room[3]; std::string cwd; Child c; std::vector<char*>* to[3] = {&c.argv, &c.files, &c.envp}; int from[3] = {0, 1, 5};
    for (int i = 0; i < 3; ++i) { for (auto& x : to_vec(a[from[i]])) room[i].push_back(data(x)); for (auto& x : room[i]) to[i]->push_back(&x[0]); to[i]->push_back(nullptr); }
    c.close_fds = truth(a[2]); for (auto& x : to_vec(a[3])) c.keep.push_back((int)integer(x)); std::sort(c.keep.begin(), c.keep.end()); if (!a[4].none()) { cwd = data(a[4]); c.cwd = cwd.c_str(); }
    auto f = to_vec(a[6]); int* fds[8] = {&c.p2cread, &c.p2cwrite, &c.c2pread, &c.c2pwrite, &c.errread, &c.errwrite, &c.errpipe_read, &c.errpipe_write}; for (int i = 0; i < 8; ++i) *fds[i] = (int)integer(f[i]);
    c.signals = truth(a[7]); c.setsid = truth(a[8]); c.pgid = integer(a[9]); if (!a[10].none()) { c.has_gid = true; c.gid = (gid_t)integer(a[10]); }
    if (!a[11].none()) { c.has_groups = true; for (auto& x : to_vec(a[11])) c.groups.push_back((gid_t)integer(x)); } if (!a[12].none()) { c.has_uid = true; c.uid = (uid_t)integer(a[12]); } c.umask = integer(a[13]); c.before = a[14];
    pid_t pid = ::fork(); if (pid < 0) os_error(errno); if (pid) return V::Int((int64_t)pid);
    const char* what = c.run(); int e = errno, fd = c.errpipe_write; char b[96]; int n = 0; auto put = [&](const char* s) { while (*s && n < (int)sizeof b) b[n++] = *s++; };
    if (e) { put("OSError:"); char h[9]; int k = 8; h[8] = 0; for (unsigned x = (unsigned)e; x; x >>= 4) h[--k] = "0123456789abcdef"[x & 15]; put(h + k); put(":"); } else put("SubprocessError:0:");
    put(what); ssize_t r = ::write(fd, b, (size_t)n); (void)r; ::_exit(255);
}
#endif
V mod_proc() {
    V m = new_module("_proc", {});
    def(m, "read", FN { int64_t n = integer(a[1]); std::string s((size_t)std::min<int64_t>(n, 1 << 20), 0); int fd = (int)integer(a[0]), k; { Unlocked u; k = (int)_read(fd, &s[0], (unsigned)s.size()); } if (k < 0) os_error(errno); s.resize(k); return bytes(s); });
    def(m, "write", FN { std::string s = data(a[1]); int fd = (int)integer(a[0]), k; { Unlocked u; k = (int)_write(fd, s.data(), (unsigned)std::min<size_t>(s.size(), 1 << 20)); } if (k < 0) os_error(errno); return V::Int(k); });
    def(m, "close", FN { if (_close((int)integer(a[0]))) os_error(errno); return V::Nil(); });
    def(m, "drain", FN { auto d = new (std::malloc(sizeof(Drain))) Drain; d->fd = (int)integer(a[0]); helper_thread(drain, d); return handle<Drain*>(d, Drain::drop); });
    def(m, "drained", FN { auto d = get<Drain*>(a[0]); Deadline t(a[1]); bool r; { Unlocked u; std::unique_lock<std::mutex> l(d->m); if (t.forever) d->cv.wait(l, [&] { return d->done; }); else d->cv.wait_until(l, t.t, [&] { return d->done; }); r = d->done; } return V::Bool(r); });
    def(m, "take", FN {
        auto d = get<Drain*>(a[0]); size_t n = (size_t)integer(a[1]); { Unlocked u; std::unique_lock<std::mutex> l(d->m); d->cv.wait(l, [&] { return d->done; }); }
        n = std::min(n, d->n); std::string s(d->p, n); if (n < d->n) std::memmove(d->p, d->p + n, d->n - n); d->n -= n; return bytes(s); });            // the thread is over
#ifdef _WIN32
    def(m, "create", create);
    def(m, "pipe", FN { HANDLE r, w; if (!CreatePipe(&r, &w, nullptr, 0)) return failure(); return tuple({vh(r), vh(w)}); });
    def(m, "close_handle", FN { return CloseHandle(hv(a[0])) ? V::Nil() : failure(); });
    def(m, "duplicate", FN { HANDLE r; if (!DuplicateHandle(hv(a[0]), hv(a[1]), hv(a[2]), &r, (DWORD)integer(a[3]), truth(a[4]), (DWORD)integer(a[5]))) return failure(); return vh(r); });
    def(m, "std_handle", FN { HANDLE h = GetStdHandle((DWORD)integer(a[0])); return h ? vh(h) : V::Nil(); });
    def(m, "file_type", FN { return V::Int((int64_t)GetFileType(hv(a[0]))); });
    def(m, "wait", FN { HANDLE h = hv(a[0]); DWORD t = (DWORD)integer(a[1]), r; { Unlocked u; r = WaitForSingleObject(h, t); } return V::Int((int64_t)r); });
    def(m, "exit_code", FN { DWORD c; if (!GetExitCodeProcess(hv(a[0]), &c)) return failure(); return V::Int((int64_t)c); });
    def(m, "terminate", FN { return TerminateProcess(hv(a[0]), (UINT)integer(a[1])) ? V::Nil() : failure(); });
    def(m, "open_osfhandle", FN { int fd = _open_osfhandle((intptr_t)integer(a[0]), (int)integer(a[1]) | _O_BINARY); if (fd < 0) os_error(errno); return V::Int(fd); });
    def(m, "get_osfhandle", FN { intptr_t h = _get_osfhandle((int)integer(a[0])); if (h == -1 || h == -2) os_error(EBADF); return V::Int((int64_t)h); });
    def(m, "setmode", FN { int r = _setmode((int)integer(a[0]), (int)integer(a[1])); if (r < 0) os_error(errno); return V::Int(r); });
    def(m, "locking", FN { if (_locking((int)integer(a[0]), (int)integer(a[1]), (long)integer(a[2]))) os_error(errno); return V::Nil(); });
    def(m, "kbhit", FN { return V::Bool(_kbhit()); });
    def(m, "getch", FN { std::fflush(stdout); bool e = truth(a[0]); int c; { Unlocked u; c = e ? _getwche() : _getwch(); } return V::Int(c); });
    def(m, "ungetch", FN { if (_ungetwch((wchar_t)integer(a[0])) == WEOF) os_error(errno); return V::Nil(); });
    def(m, "error_mode", FN { return V::Int((int64_t)(a[0].none() ? GetErrorMode() : SetErrorMode((UINT)integer(a[0])))); });
    def(m, "putch", FN { std::wstring w = wide(a[0]); for (wchar_t c : w) _putwch(c); return V::Nil(); });
#else
    def(m, "fork_exec", fork_exec);
#endif
    return m;
}
}

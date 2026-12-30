// _unix: system calls that only Unix has. pylib's fcntl, termios, resource, pwd, grp and syslog, and part of os, are built on it.
#include "viper_ext.hpp"
#ifndef _WIN32
#include <fcntl.h>
#include <grp.h>
#include <limits.h>
#include <pwd.h>
#include <sched.h>
#include <spawn.h>
#include <stdlib.h>
#include <sys/file.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <sys/time.h>
#include <sys/uio.h>
#include <sys/wait.h>
#include <syslog.h>
#include <termios.h>
#include <unistd.h>
#if __has_include(<pty.h>)
#include <pty.h>
#include <utmp.h>
#endif
#ifdef __linux__
#include <sys/eventfd.h>
#include <sys/random.h>
#include <sys/sendfile.h>
#include <sys/syscall.h>
#include <sys/xattr.h>
#endif
#endif
namespace vp {
using namespace ext;
#ifndef _WIN32
#define FN [](const Args& a) -> V
static int I(const V& v) {                         // a C int
    int64_t n = integer(v); if (n > INT_MAX) raise(E_OverflowError, "signed integer is greater than maximum"); if (n < INT_MIN) raise(E_OverflowError, "signed integer is less than minimum"); return (int)n;
}
static V num(int64_t n) { if (n < 0) os_error(errno); return V::Int(n); }
static V ok(int64_t n) { if (n < 0) os_error(errno); return V::Nil(); }
static V done(int e) { if (e) os_error(e); return V::Nil(); }           // for those that return the error
// A call that may wait: other threads run meanwhile, and a signal that raises nothing starts it again.
template <class F> static int64_t slow(F f) { for (;;) { int64_t r; int e; { Unlocked u; r = f(); e = errno; } if (r >= 0 || e != EINTR) { errno = e; return r; } run_signals(); } }
static int close_from(posix_spawn_file_actions_t* f, int fd) {      // os has POSIX_SPAWN_CLOSEFROM only where this is
#if defined(__GLIBC__) && defined(__GLIBC_PREREQ)
#if __GLIBC_PREREQ(2, 34)
    return posix_spawn_file_actions_addclosefrom_np(f, fd);
#endif
#endif
    (void)f; (void)fd; return ENOSYS;
}
static V raw(const char* s) { return s ? bytes(s) : V::Nil(); }
static V user(const passwd* p) { return tuple({raw(p->pw_name), raw(p->pw_passwd), V::Int((int64_t)p->pw_uid), V::Int((int64_t)p->pw_gid), raw(p->pw_gecos), raw(p->pw_dir), raw(p->pw_shell)}); }
static V group(const ::group* g) { std::vector<V> m; for (char** x = g->gr_mem; x && *x; ++x) m.push_back(raw(*x)); return tuple({raw(g->gr_name), raw(g->gr_passwd), V::Int((int64_t)g->gr_gid), list(std::move(m))}); }
// *_r functions: the buffer grows until the entry fits. None: there is no such entry.
template <class T, class F> static V entry(F f, V (*make)(const T*)) {
    std::vector<char> b(1024); T t, *p = nullptr; int e;
    for (;;) { e = f(&t, b.data(), b.size(), &p); if (e != ERANGE) break; b.resize(b.size() * 2); }
    return p ? make(p) : V::Nil();
}
static double seconds(const timeval& t) { return (double)t.tv_sec + (double)t.tv_usec * 1e-6; }
static V usage(const rusage& r) {
    return tuple({V::Flt(seconds(r.ru_utime)), V::Flt(seconds(r.ru_stime)), V::Int((int64_t)r.ru_maxrss), V::Int((int64_t)r.ru_ixrss), V::Int((int64_t)r.ru_idrss), V::Int((int64_t)r.ru_isrss), V::Int((int64_t)r.ru_minflt),
                  V::Int((int64_t)r.ru_majflt), V::Int((int64_t)r.ru_nswap), V::Int((int64_t)r.ru_inblock), V::Int((int64_t)r.ru_oublock), V::Int((int64_t)r.ru_msgsnd), V::Int((int64_t)r.ru_msgrcv), V::Int((int64_t)r.ru_nsignals),
                  V::Int((int64_t)r.ru_nvcsw), V::Int((int64_t)r.ru_nivcsw)});
}
static V limits(const rlimit& r) { return tuple({V::Int((int64_t)r.rlim_cur), V::Int((int64_t)r.rlim_max)}); }
static std::vector<gid_t> gids(const V& v) { std::vector<gid_t> r; for (auto& x : to_vec(v)) r.push_back((gid_t)integer(x)); return r; }
template <class T> static V ints(const std::vector<T>& v, size_t n) { std::vector<V> r; for (size_t i = 0; i < n && i < v.size(); ++i) r.push_back(V::Int((int64_t)v[i])); return list(std::move(r)); }
struct Words {                                      // char* const[] out of a list
    std::vector<std::string> s; std::vector<char*> p; Words(const V& v) { for (auto& x : to_vec(v)) s.push_back(text(x)); for (auto& x : s) p.push_back(&x[0]); p.push_back(nullptr); }
};
#endif
V mod_unix() {
    V m = new_module("_unix", {});
#ifndef _WIN32
    // fcntl
    def(m, "fcntl", FN { int fd = I(a[0]), c = I(a[1]); int n = (int)(unsigned)integer(a[2]); return num(slow([&] { return fcntl(fd, c, n); })); });
    def(m, "fcntl_data", FN { int fd = I(a[0]), c = I(a[1]); std::string s = data(a[2]); size_t n = s.size(); s.resize(1025); ok(slow([&] { return fcntl(fd, c, &s[0]); })); s.resize(n); return bytes(s); });
    def(m, "ioctl", FN { int fd = I(a[0]); unsigned c = (unsigned)integer(a[1]); int n = I(a[2]); int r, e; { Unlocked u; r = ioctl(fd, c, n); e = errno; } errno = e; return num(r); });
    def(m, "ioctl_data", FN {                       // (result, data)
        int fd = I(a[0]); unsigned c = (unsigned)integer(a[1]); std::string s = data(a[2]); size_t n = s.size(); s.resize(n + 1024); int r, e; { Unlocked u; r = ioctl(fd, c, &s[0]); e = errno; } errno = e; V v = num(r); s.resize(n); return tuple({v, bytes(s)}); });
    def(m, "flock", FN { int fd = I(a[0]), c = I(a[1]); return ok(slow([&] { return flock(fd, c); })); });
    def(m, "lockf", FN {                            // fd, type, whether to wait, len, start, whence
        int fd = I(a[0]); struct flock l{}; l.l_type = (short)I(a[1]); l.l_len = (off_t)integer(a[3]); l.l_start = (off_t)integer(a[4]); l.l_whence = (short)I(a[5]); int c = truth(a[2]) ? F_SETLKW : F_SETLK; return ok(slow([&] { return fcntl(fd, c, &l); })); });
    // termios
    def(m, "tcgetattr", FN {
        int fd = I(a[0]); termios t{}; int r, e; { Unlocked u; r = tcgetattr(fd, &t); e = errno; } errno = e; ok(r); std::vector<V> cc; bool lines = t.c_lflag & ICANON; for (int i = 0; i < NCCS; ++i) cc.push_back(!lines && (i == VMIN || i == VTIME) ? V::Int((int64_t)t.c_cc[i]) : bytes(std::string(1, (char)t.c_cc[i])));
        return list({V::Int((int64_t)t.c_iflag), V::Int((int64_t)t.c_oflag), V::Int((int64_t)t.c_cflag), V::Int((int64_t)t.c_lflag), V::Int((int64_t)cfgetispeed(&t)), V::Int((int64_t)cfgetospeed(&t)), list(std::move(cc))}); });
    def(m, "tcsetattr", FN {                        // fd, when, six numbers, characters as numbers
        int fd = I(a[0]), when = I(a[1]); termios t{}; ok(tcgetattr(fd, &t)); auto n = to_vec(a[2]), c = to_vec(a[3]); t.c_iflag = (tcflag_t)integer(n[0]); t.c_oflag = (tcflag_t)integer(n[1]); t.c_cflag = (tcflag_t)integer(n[2]); t.c_lflag = (tcflag_t)integer(n[3]);
        for (int i = 0; i < NCCS && i < (int)c.size(); ++i) t.c_cc[i] = (cc_t)integer(c[i]); ok(cfsetispeed(&t, (speed_t)integer(n[4]))); ok(cfsetospeed(&t, (speed_t)integer(n[5]))); int r, e; { Unlocked u; r = tcsetattr(fd, when, &t); e = errno; } errno = e; return ok(r); });
    def(m, "NCCS", V::Int((int64_t)NCCS));
    def(m, "tcsendbreak", FN { int fd = I(a[0]), n = I(a[1]), r, e; { Unlocked u; r = tcsendbreak(fd, n); e = errno; } errno = e; return ok(r); });
    def(m, "tcdrain", FN { int fd = I(a[0]), r, e; { Unlocked u; r = tcdrain(fd); e = errno; } errno = e; return ok(r); });
    def(m, "tcflush", FN { return ok(tcflush(I(a[0]), I(a[1]))); });
    def(m, "tcflow", FN { return ok(tcflow(I(a[0]), I(a[1]))); });
    def(m, "get_winsize", FN { winsize w{}; ok(ioctl(I(a[0]), TIOCGWINSZ, &w)); return tuple({V::Int((int64_t)w.ws_row), V::Int((int64_t)w.ws_col)}); });
    def(m, "set_winsize", FN { winsize w{}; int fd = I(a[0]); ok(ioctl(fd, TIOCGWINSZ, &w)); w.ws_row = (unsigned short)integer(a[1]); w.ws_col = (unsigned short)integer(a[2]); return ok(ioctl(fd, TIOCSWINSZ, &w)); });
    // resource
    def(m, "getrusage", FN { rusage r{}; ok(getrusage(I(a[0]), &r)); return usage(r); });
    def(m, "getrlimit", FN { rlimit r{}; ok(getrlimit((decltype(RLIMIT_CPU))I(a[0]), &r)); return limits(r); });
    def(m, "setrlimit", FN { rlimit r{(rlim_t)integer(a[1]), (rlim_t)integer(a[2])}; return ok(setrlimit((decltype(RLIMIT_CPU))I(a[0]), &r)); });
    // pwd, grp
    def(m, "getpwuid", FN { uid_t u = (uid_t)integer(a[0]); return entry<passwd>([&](passwd* t, char* b, size_t n, passwd** p) { Unlocked x; return getpwuid_r(u, t, b, n, p); }, user); });
    def(m, "getpwnam", FN { std::string s = text(a[0], "embedded null byte"); return entry<passwd>([&](passwd* t, char* b, size_t n, passwd** p) { Unlocked x; return getpwnam_r(s.c_str(), t, b, n, p); }, user); });
    def(m, "getpwall", FN { std::vector<V> r; setpwent(); while (passwd* p = getpwent()) r.push_back(user(p)); endpwent(); return list(std::move(r)); });
    def(m, "getgrgid", FN { gid_t g = (gid_t)integer(a[0]); return entry<::group>([&](::group* t, char* b, size_t n, ::group** p) { Unlocked x; return getgrgid_r(g, t, b, n, p); }, group); });
    def(m, "getgrnam", FN { std::string s = text(a[0], "embedded null byte"); return entry<::group>([&](::group* t, char* b, size_t n, ::group** p) { Unlocked x; return getgrnam_r(s.c_str(), t, b, n, p); }, group); });
    def(m, "getgrall", FN { std::vector<V> r; setgrent(); while (::group* p = getgrent()) r.push_back(group(p)); endgrent(); return list(std::move(r)); });
    // syslog: the library keeps the pointer to the name
    static std::string ident; def(m, "openlog", FN { if (!a[0].none()) ident = text(a[0]); openlog(a[0].none() ? nullptr : ident.c_str(), I(a[1]), I(a[2])); return V::Nil(); });
    def(m, "syslog", FN { int p = I(a[0]); std::string s = text(a[1]); { Unlocked u; syslog(p, "%s", s.c_str()); } return V::Nil(); });
    def(m, "closelog", FN { closelog(); return V::Nil(); });
    def(m, "setlogmask", FN { return V::Int((int64_t)setlogmask(I(a[0]))); });
    // os: who runs the program
    def(m, "getgroups", FN { int n = getgroups(0, nullptr); num(n); std::vector<gid_t> v((size_t)n + 1); n = getgroups(n, v.data()); num(n); return ints(v, (size_t)n); });
    def(m, "setgroups", FN { auto v = gids(a[0]); return ok(setgroups((int)v.size(), v.data())); });
    def(m, "initgroups", FN { std::string s = text(a[0]); return ok(initgroups(s.c_str(), (gid_t)integer(a[1]))); });
    def(m, "getgrouplist", FN { std::string s = text(a[0]); int n = 64; std::vector<gid_t> v((size_t)n); while (getgrouplist(s.c_str(), (gid_t)integer(a[1]), v.data(), &n) < 0) { n = std::max(n, (int)v.size() * 2); v.resize((size_t)n); } return ints(v, (size_t)n); });
    def(m, "setuid", FN { return ok(setuid((uid_t)integer(a[0]))); }); def(m, "seteuid", FN { return ok(seteuid((uid_t)integer(a[0]))); }); def(m, "setgid", FN { return ok(setgid((gid_t)integer(a[0]))); }); def(m, "setegid", FN { return ok(setegid((gid_t)integer(a[0]))); });
    def(m, "setreuid", FN { return ok(setreuid((uid_t)integer(a[0]), (uid_t)integer(a[1]))); }); def(m, "setregid", FN { return ok(setregid((gid_t)integer(a[0]), (gid_t)integer(a[1]))); });
    def(m, "nice", FN { errno = 0; int n = nice(I(a[0])); if (n == -1 && errno) os_error(errno); return V::Int(n); });
    def(m, "getpriority", FN { errno = 0; int n = getpriority((decltype(PRIO_PROCESS))I(a[0]), (id_t)integer(a[1])); if (n == -1 && errno) os_error(errno); return V::Int(n); });
    def(m, "setpriority", FN { return ok(setpriority((decltype(PRIO_PROCESS))I(a[0]), (id_t)integer(a[1]), I(a[2]))); });
    def(m, "getloadavg", FN { double v[3]; if (getloadavg(v, 3) != 3) raise(E_OSError, "Load averages are unobtainable"); return tuple({V::Flt(v[0]), V::Flt(v[1]), V::Flt(v[2])}); });
    // os: files
    def(m, "fchdir", FN { return ok(fchdir(I(a[0]))); }); def(m, "fchown", FN { return ok(fchown(I(a[0]), (uid_t)integer(a[1]), (gid_t)integer(a[2]))); });
    def(m, "fdatasync", FN { int fd = I(a[0]); return ok(slow([&] { return fdatasync(fd); })); }); def(m, "sync", FN { Unlocked u; sync(); return V::Nil(); });
    def(m, "chroot", FN { std::string p = text(a[0]); return ok(chroot(p.c_str())); });
    def(m, "fpathconf", FN { errno = 0; long n = fpathconf(I(a[0]), I(a[1])); if (n == -1 && errno) os_error(errno); return V::Int((int64_t)n); });
    def(m, "pathconf", FN { std::string p = text(a[0]); errno = 0; long n = pathconf(p.c_str(), I(a[1])); if (n == -1 && errno) os_error(errno); return V::Int((int64_t)n); });
    def(m, "confstr", FN { int k = I(a[0]); errno = 0; size_t n = confstr(k, nullptr, 0); if (!n) { if (errno) os_error(errno); return V::Nil(); } std::string s(n, 0); confstr(k, &s[0], n); s.resize(n - 1); return str(s); });
    def(m, "pread", FN { int fd = I(a[0]); int64_t n = integer(a[1]), at = integer(a[2]); if (n < 0) os_error(EINVAL); std::string s((size_t)n, 0); int64_t r = slow([&] { return (int64_t)pread(fd, &s[0], (size_t)n, (off_t)at); }); ok(r); s.resize((size_t)r); return bytes(s); });
    def(m, "pwrite", FN { int fd = I(a[0]); std::string s = data(a[1]); int64_t at = integer(a[2]); return num(slow([&] { return (int64_t)pwrite(fd, s.data(), s.size(), (off_t)at); })); });
    def(m, "write", FN { int fd = I(a[0]); std::string s = data(a[1]); return num(slow([&] { return (int64_t)write(fd, s.data(), s.size()); })); });
    def(m, "mknod", FN { std::string p = text(a[0]); return ok(mknod(p.c_str(), (mode_t)integer(a[1]), (dev_t)integer(a[2]))); });
    def(m, "major", FN { return V::Int((int64_t)major((dev_t)integer(a[0]))); }); def(m, "minor", FN { return V::Int((int64_t)minor((dev_t)integer(a[0]))); }); def(m, "makedev", FN { return V::Int((int64_t)makedev((unsigned)integer(a[0]), (unsigned)integer(a[1]))); });
    def(m, "pipe2", FN { int p[2]; ok(pipe2(p, I(a[0]))); return tuple({V::Int(p[0]), V::Int(p[1])}); });
    def(m, "posix_fadvise", FN { return done(posix_fadvise(I(a[0]), (off_t)integer(a[1]), (off_t)integer(a[2]), I(a[3]))); });
    def(m, "posix_fallocate", FN { int fd = I(a[0]); off_t o = (off_t)integer(a[1]), n = (off_t)integer(a[2]); int e; { Unlocked u; e = posix_fallocate(fd, o, n); } return done(e); });
    def(m, "file_lockf", FN { int fd = I(a[0]), c = I(a[1]); off_t n = (off_t)integer(a[2]); return ok(slow([&] { return lockf(fd, c, n); })); });
    // os: terminals
    def(m, "openpty", FN { int x, y; ok(openpty(&x, &y, nullptr, nullptr, nullptr)); fcntl(x, F_SETFD, FD_CLOEXEC); fcntl(y, F_SETFD, FD_CLOEXEC); return tuple({V::Int(x), V::Int(y)}); });
    def(m, "login_tty", FN { return ok(login_tty(I(a[0]))); });
    def(m, "posix_openpt", FN { return num(posix_openpt(I(a[0]))); }); def(m, "grantpt", FN { return ok(grantpt(I(a[0]))); }); def(m, "unlockpt", FN { return ok(unlockpt(I(a[0]))); });
    def(m, "ptsname", FN { char b[256]; int e = ptsname_r(I(a[0]), b, sizeof b); if (e) os_error(e > 0 ? e : errno); return bytes(b); });
    def(m, "ttyname", FN { char b[256]; int e = ttyname_r(I(a[0]), b, sizeof b); if (e) os_error(e); return bytes(b); });
    def(m, "ctermid", FN { char b[L_ctermid + 1] = {0}; ctermid(b); return bytes(b); });
    def(m, "tcgetpgrp", FN { return num(tcgetpgrp(I(a[0]))); }); def(m, "tcsetpgrp", FN { return ok(tcsetpgrp(I(a[0]), (pid_t)integer(a[1]))); });
    // os: processes
    def(m, "wait4", FN {                            // (process, status, usage)
        pid_t p = (pid_t)integer(a[0]); int o = I(a[1]), st = 0; rusage r{}; int64_t n = slow([&] { return (int64_t)wait4(p, &st, o, &r); }); ok(n); if (!n) r = rusage{}; return tuple({V::Int(n), V::Int(st), usage(r)}); });
    def(m, "sched_yield", FN { Unlocked u; sched_yield(); return V::Nil(); });
    def(m, "sched_get_priority_max", FN { return num(sched_get_priority_max(I(a[0]))); }); def(m, "sched_get_priority_min", FN { return num(sched_get_priority_min(I(a[0]))); });
    def(m, "sched_getscheduler", FN { return num(sched_getscheduler((pid_t)integer(a[0]))); });
    def(m, "sched_setscheduler", FN { sched_param p{}; p.sched_priority = I(a[2]); return ok(sched_setscheduler((pid_t)integer(a[0]), I(a[1]), &p)); });
    def(m, "sched_getparam", FN { sched_param p{}; ok(sched_getparam((pid_t)integer(a[0]), &p)); return V::Int(p.sched_priority); });
    def(m, "sched_setparam", FN { sched_param p{}; p.sched_priority = I(a[1]); return ok(sched_setparam((pid_t)integer(a[0]), &p)); });
    def(m, "sched_rr_get_interval", FN { timespec t{}; ok(sched_rr_get_interval((pid_t)integer(a[0]), &t)); return V::Flt((double)t.tv_sec + 1e-9 * (double)t.tv_nsec); });
    def(m, "posix_spawn", FN {                      // path, argv, "NAME=value"..., file actions, (group, reset ids, new session, mask, default, scheduler), look in PATH
        std::string p = text(a[0]); Words argv(a[1]), env(a[2]); posix_spawn_file_actions_t f; posix_spawnattr_t t; posix_spawn_file_actions_init(&f); posix_spawnattr_init(&t); std::vector<std::string> names; auto acts = to_vec(a[3]); names.reserve(acts.size()); short fl = 0; int e = 0;
        struct End { posix_spawn_file_actions_t* f; posix_spawnattr_t* t; ~End() { posix_spawn_file_actions_destroy(f); posix_spawnattr_destroy(t); } } end{&f, &t};
        for (auto& x : acts) { auto w = to_vec(x); int k = I(w[0]); if (k == 0) { names.push_back(text(w[2])); e = posix_spawn_file_actions_addopen(&f, I(w[1]), names.back().c_str(), I(w[3]), (mode_t)integer(w[4])); } else if (k == 1) e = posix_spawn_file_actions_addclose(&f, I(w[1])); else if (k == 3) e = close_from(&f, I(w[1])); else e = posix_spawn_file_actions_adddup2(&f, I(w[1]), I(w[2])); done(e); }
        auto o = to_vec(a[4]); auto set = [&](const V& v) { sigset_t s; sigemptyset(&s); for (auto& x : to_vec(v)) sigaddset(&s, I(x)); return s; };
        if (!o[0].none()) { fl |= POSIX_SPAWN_SETPGROUP; done(posix_spawnattr_setpgroup(&t, (pid_t)integer(o[0]))); } if (truth(o[1])) fl |= POSIX_SPAWN_RESETIDS;
#ifdef POSIX_SPAWN_SETSID
        if (truth(o[2])) fl |= POSIX_SPAWN_SETSID;
#endif
        if (!o[3].none()) { fl |= POSIX_SPAWN_SETSIGMASK; sigset_t s = set(o[3]); done(posix_spawnattr_setsigmask(&t, &s)); } if (!o[4].none()) { fl |= POSIX_SPAWN_SETSIGDEF; sigset_t s = set(o[4]); done(posix_spawnattr_setsigdefault(&t, &s)); }
        if (!o[5].none()) { auto s = to_vec(o[5]); if (!s[0].none()) { fl |= POSIX_SPAWN_SETSCHEDULER; done(posix_spawnattr_setschedpolicy(&t, I(s[0]))); } fl |= POSIX_SPAWN_SETSCHEDPARAM; sched_param q{}; q.sched_priority = I(s[1]); done(posix_spawnattr_setschedparam(&t, &q)); }
        done(posix_spawnattr_setflags(&t, fl)); pid_t pid = 0; e = (truth(a[5]) ? posix_spawnp : posix_spawn)(&pid, p.c_str(), &f, &t, argv.p.data(), env.p.data()); done(e); return V::Int((int64_t)pid); });
#ifdef __linux__
    def(m, "waitid", FN {                           // None: nothing has changed yet
        int t = I(a[0]), o = I(a[2]); id_t id = (id_t)integer(a[1]); siginfo_t s{}; ok(slow([&] { return waitid((idtype_t)t, id, &s, o); })); if (!s.si_pid) return V::Nil(); return tuple({V::Int((int64_t)s.si_pid), V::Int((int64_t)s.si_uid), V::Int(s.si_signo), V::Int(s.si_status), V::Int(s.si_code)}); });
    def(m, "prlimit", FN {                          // process, resource, None or (soft, hard)
        rlimit n{}, o{}; bool s = !a[2].none(); if (s) { auto v = to_vec(a[2]); n = {(rlim_t)integer(v[0]), (rlim_t)integer(v[1])}; } ok(prlimit((pid_t)integer(a[0]), (__rlimit_resource)I(a[1]), s ? &n : nullptr, &o)); return limits(o); });
    def(m, "setresuid", FN { return ok(setresuid((uid_t)integer(a[0]), (uid_t)integer(a[1]), (uid_t)integer(a[2]))); }); def(m, "setresgid", FN { return ok(setresgid((gid_t)integer(a[0]), (gid_t)integer(a[1]), (gid_t)integer(a[2]))); });
    def(m, "getresuid", FN { uid_t x, y, z; ok(getresuid(&x, &y, &z)); return tuple({V::Int((int64_t)x), V::Int((int64_t)y), V::Int((int64_t)z)}); }); def(m, "getresgid", FN { gid_t x, y, z; ok(getresgid(&x, &y, &z)); return tuple({V::Int((int64_t)x), V::Int((int64_t)y), V::Int((int64_t)z)}); });
    def(m, "sched_getaffinity", FN {
        pid_t p = (pid_t)integer(a[0]); for (int n = 1024;; n *= 2) { cpu_set_t* s = CPU_ALLOC((size_t)n); size_t z = CPU_ALLOC_SIZE(n); int r = sched_getaffinity(p, z, s), e = errno; if (!r) { std::vector<V> v; for (int i = 0; i < n; ++i) if (CPU_ISSET_S(i, z, s)) v.push_back(V::Int(i)); CPU_FREE(s); return list(std::move(v)); } CPU_FREE(s); if (e != EINVAL || n > 1 << 20) os_error(e); } });
    def(m, "sched_setaffinity", FN {
        auto v = to_vec(a[1]); int64_t top = 0; for (auto& x : v) top = std::max(top, integer(x)); int n = (int)std::max<int64_t>(top + 1, 1024); cpu_set_t* s = CPU_ALLOC((size_t)n); size_t z = CPU_ALLOC_SIZE(n); CPU_ZERO_S(z, s); for (auto& x : v) CPU_SET_S((size_t)integer(x), z, s);
        int r = sched_setaffinity((pid_t)integer(a[0]), z, s), e = errno; CPU_FREE(s); errno = e; return ok(r); });
    def(m, "sendfile", FN { int o = I(a[0]), i = I(a[1]); bool at = !a[2].none(); off_t p = at ? (off_t)integer(a[2]) : 0; size_t n = (size_t)integer(a[3]); return num(slow([&] { return (int64_t)sendfile(o, i, at ? &p : nullptr, n); })); });
    def(m, "copy_file_range", FN { int i = I(a[0]), o = I(a[1]); size_t n = (size_t)integer(a[2]); bool x = !a[3].none(), y = !a[4].none(); loff_t p = x ? (loff_t)integer(a[3]) : 0, q = y ? (loff_t)integer(a[4]) : 0; return num(slow([&] { return (int64_t)copy_file_range(i, x ? &p : nullptr, o, y ? &q : nullptr, n, 0); })); });
    def(m, "splice", FN { int i = I(a[0]), o = I(a[1]); size_t n = (size_t)integer(a[2]); bool x = !a[3].none(), y = !a[4].none(); loff_t p = x ? (loff_t)integer(a[3]) : 0, q = y ? (loff_t)integer(a[4]) : 0; unsigned f = (unsigned)integer(a[5]); return num(slow([&] { return (int64_t)splice(i, x ? &p : nullptr, o, y ? &q : nullptr, n, f); })); });
    def(m, "getrandom", FN { int64_t n = integer(a[0]); unsigned f = (unsigned)integer(a[1]); if (n < 0) os_error(EINVAL); std::string s((size_t)n, 0); int64_t r = slow([&] { return (int64_t)getrandom(&s[0], (size_t)n, f); }); ok(r); s.resize((size_t)r); return bytes(s); });
    def(m, "memfd_create", FN { std::string n = text(a[0]); return num(memfd_create(n.c_str(), (unsigned)integer(a[1]))); });
    def(m, "eventfd", FN { return num(eventfd((unsigned)integer(a[0]), I(a[1]))); });
    def(m, "eventfd_read", FN { int fd = I(a[0]); eventfd_t n = 0; ok(slow([&] { return eventfd_read(fd, &n); })); return V::Int((int64_t)n); }); def(m, "eventfd_write", FN { int fd = I(a[0]); eventfd_t n = (eventfd_t)integer(a[1]); return ok(slow([&] { return eventfd_write(fd, n); })); });
#ifdef SYS_pidfd_open
    def(m, "pidfd_open", FN { return num(syscall(SYS_pidfd_open, (pid_t)integer(a[0]), (unsigned)integer(a[1]))); });
#endif
    // extended attributes: of a path, of a link itself, or of a descriptor
    def(m, "getxattr", FN {
        bool fd = !a[0].is(K_STR) && !a[0].is(K_BYTES), link = truth(a[2]); std::string p = fd ? "" : text(a[0]), k = text(a[1]); int d = fd ? I(a[0]) : 0; auto get = [&](void* b, size_t n) { return fd ? fgetxattr(d, k.c_str(), b, n) : link ? getxattr(p.c_str(), k.c_str(), b, n) : lgetxattr(p.c_str(), k.c_str(), b, n); };
        for (;;) { ssize_t n = get(nullptr, 0); ok(n); std::string s((size_t)n, 0); n = get(s.empty() ? nullptr : &s[0], s.size()); if (n < 0 && errno == ERANGE) continue; ok(n); s.resize((size_t)n); return bytes(s); } });
    def(m, "listxattr", FN {
        bool fd = !a[0].is(K_STR) && !a[0].is(K_BYTES), link = truth(a[1]); std::string p = fd ? "" : text(a[0]); int d = fd ? I(a[0]) : 0; auto get = [&](char* b, size_t n) { return fd ? flistxattr(d, b, n) : link ? listxattr(p.c_str(), b, n) : llistxattr(p.c_str(), b, n); };
        for (;;) { ssize_t n = get(nullptr, 0); ok(n); std::string s((size_t)n, 0); n = get(s.empty() ? nullptr : &s[0], s.size()); if (n < 0 && errno == ERANGE) continue; ok(n); s.resize((size_t)n); return bytes(s); } });
    def(m, "setxattr", FN {
        bool fd = !a[0].is(K_STR) && !a[0].is(K_BYTES), link = truth(a[4]); std::string p = fd ? "" : text(a[0]), k = text(a[1]), v = data(a[2]); int f = I(a[3]); return ok(fd ? fsetxattr(I(a[0]), k.c_str(), v.data(), v.size(), f) : link ? setxattr(p.c_str(), k.c_str(), v.data(), v.size(), f) : lsetxattr(p.c_str(), k.c_str(), v.data(), v.size(), f)); });
    def(m, "removexattr", FN {
        bool fd = !a[0].is(K_STR) && !a[0].is(K_BYTES), link = truth(a[2]); std::string p = fd ? "" : text(a[0]), k = text(a[1]); return ok(fd ? fremovexattr(I(a[0]), k.c_str()) : link ? removexattr(p.c_str(), k.c_str()) : lremovexattr(p.c_str(), k.c_str())); });
#endif
#endif
    return m;
}
}

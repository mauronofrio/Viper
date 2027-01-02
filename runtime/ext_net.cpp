// _net: sockets as plain descriptors. pylib/socket.py builds the classes.
#include "ext_net.hpp"
#include <vector>
#ifdef _WIN32
#include <iphlpapi.h>
#else
#include <net/if.h>
#include <sys/uio.h>
#include <sys/un.h>
#endif
#ifdef __linux__
#include <sys/epoll.h>
#endif
namespace vp {
using namespace ext;
static sock_t fd_of(const V& v) { int64_t n = integer(v); if (n < 0) os_error(
#ifdef _WIN32
    WSAENOTSOCK
#else
    EBADF
#endif
    ); return (sock_t)n; }
#ifdef _WIN32
// What ioctlsocket() said last of each socket: BLOCKS or not known, NO_WAIT, or INHERITED, when accept() took it from a listener that does not wait and nobody has asked yet.
// recv() on a socket that does not wait takes 2 us, less than a change of thread, so it keeps the global lock; send(), accept() and close() take 15 to 30 and give it away. Not once a socket has two numbers: the mode is that of the socket, and could change under the other one.
enum : char { BLOCKS, NO_WAIT, INHERITED }; static std::vector<char> modes; static bool two_numbers = false;
static char& mode_of(sock_t s) { static char none; const size_t i = (size_t)s >> 2; if (i >= 1 << 16) return none = BLOCKS; if (i >= modes.size()) modes.resize(i + 64); return modes[i]; }
static bool no_wait(sock_t s) { return !two_numbers && mode_of(s) != BLOCKS; }
#else
static bool no_wait(sock_t) { return false; }
#endif
static void set_nonblock(sock_t s, bool on) {
#ifdef _WIN32
    char& now = mode_of(s); if (on && now == INHERITED && !two_numbers) { now = NO_WAIT; return; }
    u_long m = on; if (ioctlsocket(s, FIONBIO, &m)) os_error(sock_err()); now = on ? NO_WAIT : BLOCKS;
#else
    int f = fcntl(s, F_GETFL); if (f < 0 || fcntl(s, F_SETFL, on ? f | O_NONBLOCK : f & ~O_NONBLOCK) < 0) os_error(errno);
#endif
}
static void not_inherited(sock_t s) {
#ifdef _WIN32
    SetHandleInformation((HANDLE)s, HANDLE_FLAG_INHERIT, 0);
#else
    fcntl(s, F_SETFD, FD_CLOEXEC);
#endif
}
static void fresh([[maybe_unused]] sock_t s) {        // a number that begins or ends
#ifdef _WIN32
    mode_of(s) = BLOCKS;
#endif
}
struct Addr { sockaddr_storage s{}; slen_t n = sizeof(sockaddr_storage); sockaddr* p() { return (sockaddr*)&s; } };
static V addr_out(Addr& a) {
    char b[64];
    if (a.s.ss_family == AF_INET) { auto x = (sockaddr_in*)&a.s; inet_ntop(AF_INET, &x->sin_addr, b, sizeof b); return tuple({str(b), V::Int(ntohs(x->sin_port))}); }
    if (a.s.ss_family == AF_INET6) { auto x = (sockaddr_in6*)&a.s; inet_ntop(AF_INET6, &x->sin6_addr, b, sizeof b); return tuple({str(b), V::Int(ntohs(x->sin6_port)), V::Int(ntohl(x->sin6_flowinfo)), V::Int(x->sin6_scope_id)}); }
#ifndef _WIN32
    if (a.s.ss_family == AF_UNIX) {                                     // a path; one of Linux's abstract names, which start with a NUL, is bytes
        auto x = (sockaddr_un*)&a.s; size_t at = offsetof(sockaddr_un, sun_path), n = a.n > at ? a.n - at : 0; if (n && !x->sun_path[0]) return bytes(std::string(x->sun_path, n));
        std::string p(x->sun_path, strnlen(x->sun_path, n)); static int id = intern("decode"); return p.empty() ? str("") : callm(bytes(p), id, str("utf-8"), str("surrogateescape"));
    }
#endif
    return V::Nil();
}
// A lookup failure is returned as the integer code: socket.gaierror lives in pylib.
static int lookup(const std::string& host, bool nohost, const std::string& serv, bool noserv, addrinfo h, addrinfo** r) { Unlocked u; return getaddrinfo(nohost ? nullptr : host.c_str(), noserv ? nullptr : serv.c_str(), &h, r); }
static bool addr_in(int fam, const V& v, Addr& a, int& err) {
#ifndef _WIN32
    if (fam == AF_UNIX) {
        std::string p = data(v); auto x = (sockaddr_un*)&a.s; bool path = p.empty() || p[0]; if (p.size() + path > sizeof x->sun_path) raise(E_OSError, "AF_UNIX path too long");
        x->sun_family = AF_UNIX; std::memcpy(x->sun_path, p.data(), p.size()); a.n = (slen_t)(offsetof(sockaddr_un, sun_path) + p.size() + path); return true;
    }
#endif
    auto t = to_vec(v); if (t.size() < 2) raise(E_TypeError, "address must be a pair (host, port)"); int64_t port = integer(t[1]); if (port < 0 || port > 65535) raise(E_OverflowError, "port must be 0-65535.");
    std::string host = data(t[0]); if (host.find('\0') != std::string::npos) raise(E_TypeError, "host name must not contain null character");
    addrinfo h{}, *r = nullptr; h.ai_family = fam; h.ai_flags = host.empty() ? AI_PASSIVE : 0; h.ai_socktype = SOCK_DGRAM;
    if (host == "<broadcast>") host = "255.255.255.255";
    if ((err = lookup(host, host.empty(), "0", false, h, &r))) return false;
    std::memcpy(&a.s, r->ai_addr, r->ai_addrlen); a.n = (slen_t)r->ai_addrlen; freeaddrinfo(r);
    if (a.s.ss_family == AF_INET) ((sockaddr_in*)&a.s)->sin_port = htons((uint16_t)port);
    else { auto x = (sockaddr_in6*)&a.s; x->sin6_port = htons((uint16_t)port); if (t.size() > 2) x->sin6_flowinfo = htonl((uint32_t)integer(t[2])); if (t.size() > 3) x->sin6_scope_id = (uint32_t)integer(t[3]); }
    return true;
}
// Run op, waiting as long as the timeout allows. With a timeout the descriptor is non-blocking.
template <bool BRIEF = false, class F> static auto retry(sock_t s, bool write, const V& timeout, F op) {
    const bool keep = BRIEF && timeout.t == FLOAT && timeout.f == 0 && no_wait(s); Deadline d(timeout); bool wait = !timeout.none() && number(timeout) > 0;
    for (;;) { if (wait) net_wait(s, write, d); decltype(op()) r; if (keep) r = op(); else { Unlocked u; r = op(); } if (r != (decltype(r))-1) return r; int e = sock_err(); if (SOCK_INTR(e) || (wait && SOCK_AGAIN(e))) continue; os_error(e); }
}
#define FN [](const Args& a) -> V
#ifdef _WIN32
template <class F> static F iphlp(const char* name) { static HMODULE h = LoadLibraryExA("iphlpapi.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32); return (F)(void*)GetProcAddress(h, name); }
#define IP(f) iphlp<decltype(&f)>(#f)
#else
#define IP(f) f
#endif
static V interfaces() {
    std::vector<V> r;
#ifdef _WIN32
    MIB_IF_TABLE2* t = nullptr; if (auto e = IP(GetIfTable2Ex)(MibIfTableRaw, &t)) os_error((int)e); auto name = IP(ConvertInterfaceLuidToNameA);
    for (ULONG i = 0; i < t->NumEntries; ++i) { char n[NDIS_IF_MAX_STRING_SIZE + 1]; if (!name(&t->Table[i].InterfaceLuid, n, sizeof n)) r.push_back(tuple({V::Int(t->Table[i].InterfaceIndex), str(n)})); }
    IP(FreeMibTable)(t);
#else
    auto t = if_nameindex(); if (!t) os_error(errno); for (auto p = t; p->if_index || p->if_name; ++p) r.push_back(tuple({V::Int(p->if_index), str(p->if_name)})); if_freenameindex(t);
#endif
    return list(std::move(r));
}
V mod_net() {
#ifdef _WIN32
    WSADATA w; WSAStartup(MAKEWORD(2, 2), &w);
#endif
    V m = new_module("_net", {});
    def(m, "socket", FN { sock_t s = ::socket((int)integer(a[0]), (int)integer(a[1]), (int)integer(a[2])); if (s == INVALID_SOCKET) os_error(sock_err()); not_inherited(s); fresh(s); return V::Int((int64_t)s); });
    def(m, "dup", FN {
#ifdef _WIN32
        two_numbers = true; WSAPROTOCOL_INFOW i; if (WSADuplicateSocketW(fd_of(a[0]), GetCurrentProcessId(), &i)) os_error(sock_err()); sock_t s = WSASocketW(FROM_PROTOCOL_INFO, FROM_PROTOCOL_INFO, FROM_PROTOCOL_INFO, &i, 0, WSA_FLAG_OVERLAPPED | WSA_FLAG_NO_HANDLE_INHERIT); if (s == INVALID_SOCKET) os_error(sock_err());
#else
        sock_t s = fcntl(fd_of(a[0]), F_DUPFD_CLOEXEC, 0); if (s < 0) os_error(errno);
#endif
        not_inherited(s); return V::Int((int64_t)s); });
#ifdef _WIN32
    def(m, "share", FN {                                                // (fd, process) -> what that process can make the same socket from
        two_numbers = true; WSAPROTOCOL_INFOW i; if (WSADuplicateSocketW(fd_of(a[0]), (DWORD)integer(a[1]), &i)) os_error(sock_err()); return bytes(std::string(reinterpret_cast<char*>(&i), sizeof i)); });
    def(m, "fromshare", FN {                                            // -> (fd, family, type, protocol)
        two_numbers = true; const std::string d = data(a[0]); WSAPROTOCOL_INFOW i; if (d.size() != sizeof i) raise(E_ValueError, "socket descriptor string has wrong size, should be " + std::to_string(sizeof i) + " bytes."); memcpy(&i, d.data(), sizeof i);
        sock_t s = WSASocketW(FROM_PROTOCOL_INFO, FROM_PROTOCOL_INFO, FROM_PROTOCOL_INFO, &i, 0, WSA_FLAG_OVERLAPPED | WSA_FLAG_NO_HANDLE_INHERIT); if (s == INVALID_SOCKET) os_error(sock_err());
        not_inherited(s); return tuple({V::Int((int64_t)s), V::Int(i.iAddressFamily), V::Int(i.iSocketType), V::Int(i.iProtocol)}); });
#endif
    def(m, "close", FN { const sock_t s = fd_of(a[0]); fresh(s); int r; { Unlocked u; r = closesocket(s); } if (r) os_error(sock_err()); return V::Nil(); });
    def(m, "setblocking", FN { set_nonblock(fd_of(a[0]), !truth(a[1])); return V::Nil(); });
    def(m, "connect", FN {                                              // (fd, family, address, timeout) -> 0, or a lookup error code
        sock_t s = fd_of(a[0]); Addr x; int ge; if (!addr_in((int)integer(a[1]), a[2], x, ge)) return V::Int(ge);
        Deadline d(a[3]); int ok; { Unlocked u; ok = ::connect(s, x.p(), x.n); } if (!ok) return V::Int(0); int e = sock_err();
        if (!SOCK_PROGRESS(e) || a[3].none() || number(a[3]) <= 0) os_error(e);
        for (;;) {                                                      // POLLERR alone can hide on Windows: ask select() too
            pollfd p{}; p.fd = s; p.events = POLLOUT; int left = d.ms(), r;
#ifdef _WIN32
            fd_set wr, ex; FD_ZERO(&wr); FD_ZERO(&ex); FD_SET(s, &wr); FD_SET(s, &ex); timeval tv{left / 1000, left % 1000 * 1000}; { Unlocked u; r = select(0, nullptr, &wr, &ex, &tv); }
#else
            { Unlocked u; r = poll(&p, 1, left); }
#endif
            if (r == 0) raise(E_TimeoutError, "timed out"); if (r < 0) { e = sock_err(); if (SOCK_INTR(e)) continue; os_error(e); } break;
        }
        int err = 0; slen_t n = sizeof err; if (getsockopt(s, SOL_SOCKET, SO_ERROR, (char*)&err, &n)) os_error(sock_err()); if (err) os_error(err); return V::Int(0); });
    def(m, "bind", FN { Addr x; int ge; if (!addr_in((int)integer(a[1]), a[2], x, ge)) return V::Int(ge); if (::bind(fd_of(a[0]), x.p(), x.n)) os_error(sock_err()); return V::Int(0); });
    def(m, "listen", FN { if (::listen(fd_of(a[0]), (int)integer(a[1]))) os_error(sock_err()); return V::Nil(); });
    def(m, "accept", FN { sock_t s = fd_of(a[0]); Addr x; sock_t c = retry(s, false, a[1], [&] { x.n = sizeof x.s; return ::accept(s, x.p(), &x.n); }); not_inherited(c);
#ifdef _WIN32
        mode_of(c) = mode_of(s) != BLOCKS ? INHERITED : BLOCKS;      // pylib's or socket.py's settimeout() follows where the listener has a timeout, as in CPython
#endif
        return tuple({V::Int((int64_t)c), addr_out(x)}); });
    // The room for what arrives is not cleared: servers ask for 64 KB and get a line.
    def(m, "recv", FN { sock_t s = fd_of(a[0]); int64_t n = integer(a[1]); if (n < 0) raise(E_ValueError, "negative buffersize in recv"); n = std::min<int64_t>(n, 1 << 24); std::unique_ptr<char[]> b(new char[(size_t)n + 1]); int f = (int)integer(a[2]); auto r = retry<true>(s, false, a[3], [&] { return ::recv(s, b.get(), (int)n, f); }); return bytes(std::string(b.get(), (size_t)r)); });
    def(m, "recvfrom", FN { sock_t s = fd_of(a[0]); const int n = (int)std::min<int64_t>(std::max<int64_t>(integer(a[1]), 0), 1 << 24); std::unique_ptr<char[]> b(new char[(size_t)n + 1]); int f = (int)integer(a[2]); Addr x; auto r = retry(s, false, a[3], [&] { x.n = sizeof x.s; return ::recvfrom(s, b.get(), n, f, x.p(), &x.n); }); return tuple({bytes(std::string(b.get(), (size_t)r)), addr_out(x)}); });
    def(m, "send", FN { sock_t s = fd_of(a[0]); std::string b = data(a[1]); int f = (int)integer(a[2]) | MSG_NOSIGNAL; return V::Int((int64_t)retry(s, true, a[3], [&] { return ::send(s, b.data(), (int)std::min<size_t>(b.size(), 1 << 30), f); })); });
    def(m, "sendall", FN { sock_t s = fd_of(a[0]); std::string b = data(a[1]); int f = (int)integer(a[2]) | MSG_NOSIGNAL; Deadline d(a[3]); size_t at = 0;
        while (at < b.size()) { if (!a[3].none() && number(a[3]) > 0) net_wait(s, true, d); int r; { Unlocked u; r = (int)::send(s, b.data() + at, (int)std::min<size_t>(b.size() - at, 1 << 30), f); } if (r < 0) { int e = sock_err(); if (SOCK_INTR(e) || (SOCK_AGAIN(e) && !a[3].none() && number(a[3]) > 0)) continue; os_error(e); } at += r; } return V::Nil(); });
    def(m, "sendto", FN { sock_t s = fd_of(a[0]); std::string b = data(a[2]); int f = (int)integer(a[3]) | MSG_NOSIGNAL; Addr x; int ge; if (!addr_in((int)integer(a[1]), a[4], x, ge)) return V::Int(-1000000 - std::abs(ge)); return V::Int((int64_t)retry(s, true, a[5], [&] { return ::sendto(s, b.data(), (int)b.size(), f, x.p(), x.n); })); });
    def(m, "shutdown", FN { if (::shutdown(fd_of(a[0]), (int)integer(a[1]))) os_error(sock_err()); return V::Nil(); });
    def(m, "setsockopt", FN { int r; if (a[3].t == INT || a[3].t == BOOL) { int v = (int)integer(a[3]); r = setsockopt(fd_of(a[0]), (int)integer(a[1]), (int)integer(a[2]), (const char*)&v, sizeof v); } else { std::string v = data(a[3]); r = setsockopt(fd_of(a[0]), (int)integer(a[1]), (int)integer(a[2]), v.data(), (slen_t)v.size()); } if (r) os_error(sock_err()); return V::Nil(); });
    def(m, "getsockopt", FN { int64_t want = integer(a[3]); if (want < 0 || want > 1024) raise(E_ValueError, "getsockopt buflen out of range"); if (!want) { int v = 0; slen_t n = sizeof v; if (getsockopt(fd_of(a[0]), (int)integer(a[1]), (int)integer(a[2]), (char*)&v, &n)) os_error(sock_err()); return V::Int(v); } std::string b(want, '\0'); slen_t n = (slen_t)want; if (getsockopt(fd_of(a[0]), (int)integer(a[1]), (int)integer(a[2]), b.data(), &n)) os_error(sock_err()); b.resize(n); return bytes(b); });
    def(m, "getsockname", FN { Addr x; if (::getsockname(fd_of(a[0]), x.p(), &x.n)) os_error(sock_err()); return addr_out(x); });
    def(m, "getpeername", FN { Addr x; if (::getpeername(fd_of(a[0]), x.p(), &x.n)) os_error(sock_err()); return addr_out(x); });
    def(m, "getaddrinfo", FN {                                          // (host, port, family, type, proto, flags) -> list, or the error code
        addrinfo h{}, *r = nullptr; h.ai_family = (int)integer(a[2]); h.ai_socktype = (int)integer(a[3]); h.ai_protocol = (int)integer(a[4]); h.ai_flags = (int)integer(a[5]);
        if (int e = lookup(a[0].none() ? "" : data(a[0]), a[0].none(), a[1].none() ? "" : to_str(a[1]), a[1].none(), h, &r)) return V::Int(e);
        std::vector<V> o; for (auto p = r; p; p = p->ai_next) { Addr x; std::memcpy(&x.s, p->ai_addr, std::min<size_t>(p->ai_addrlen, sizeof x.s)); o.push_back(tuple({V::Int(p->ai_family), V::Int(p->ai_socktype), V::Int(p->ai_protocol), str(p->ai_canonname ? p->ai_canonname : ""), addr_out(x)})); }
        freeaddrinfo(r); return list(o); });
#ifdef _WIN32
    def(m, "gai_strerror", FN { return str(gai_strerrorA((int)integer(a[0]))); });
#else
    def(m, "gai_strerror", FN { return str(gai_strerror((int)integer(a[0]))); });
#endif
    def(m, "getnameinfo", FN { Addr x; int ge; if (!addr_in(AF_UNSPEC, a[0], x, ge)) return V::Int(ge); char h[1025], s[32]; int fl = (int)integer(a[1]), e; { Unlocked u; e = getnameinfo(x.p(), x.n, h, sizeof h, s, sizeof s, fl); } if (e) return V::Int(e); return tuple({str(h), str(s)}); });
    def(m, "gethostname", FN { char b[1025] = {0}; if (gethostname(b, 1024)) os_error(sock_err()); return str(b); });
    def(m, "aton", FN {
        std::string s = text(a[0]); if (s == "255.255.255.255") return bytes("\xff\xff\xff\xff"); in_addr x;
#ifdef _WIN32
        x.s_addr = inet_addr(s.c_str()); if (x.s_addr == INADDR_NONE) return V::Nil();
#else
        if (!::inet_aton(s.c_str(), &x)) return V::Nil();
#endif
        return bytes(std::string((char*)&x, 4)); });
    def(m, "pton", FN { char b[16]; int f = (int)integer(a[0]); if (inet_pton(f, text(a[1]).c_str(), b) != 1) return V::Nil(); return bytes(std::string(b, f == AF_INET ? 4 : 16)); });
    def(m, "ntop", FN { char b[64]; int f = (int)integer(a[0]); std::string d = data(a[1]); if (f != AF_INET && f != AF_INET6) raise(E_ValueError, "unknown address family " + std::to_string(f)); if (d.size() != (f == AF_INET ? 4u : 16u)) raise(E_ValueError, "invalid length of packed IP address string"); inet_ntop(f, d.data(), b, sizeof b); return str(b); });
    def(m, "poll", FN {                                                 // ([(fd, want_read, want_write)], timeout) -> [(fd, readable, writable)]
        std::vector<pollfd> p; for (auto& e : to_vec(a[0])) { auto t = to_vec(e); pollfd x{}; x.fd = fd_of(t[0]); x.events = (truth(t[1]) ? POLLIN : 0) | (truth(t[2]) ? POLLOUT : 0); p.push_back(x); }
        Deadline d(a[1]);
#ifdef _WIN32
        if (p.empty()) { if (!d.forever) wait_seconds(d.ms() / 1000.0); return list({}); }
#endif
        int r; for (;;) { int t = d.ms(), cut = main_waits() && (t < 0 || t > 100) ? 100 : t; { Unlocked u; r = poll(p.data(), (unsigned long)p.size(), cut); } int e = r < 0 ? sock_err() : 0; run_signals(); if (r > 0 || (r == 0 && cut == t)) break; if (r < 0 && !SOCK_INTR(e)) os_error(e); }
        std::vector<V> o; for (auto& x : p) if (x.revents) { bool bad = x.revents & (POLLERR | POLLHUP | POLLNVAL); o.push_back(tuple({V::Int((int64_t)x.fd), V::Bool((x.events & POLLIN) && (bad || (x.revents & POLLIN))), V::Bool((x.events & POLLOUT) && (bad || (x.revents & POLLOUT)))})); } return list(o); });
    def(m, "select", FN {
        if (a.kw && !a.kw->v.empty()) raise(E_TypeError, "select.select() takes no keyword arguments"); if (a.n < 3 || a.n > 4) raise(E_TypeError, std::string("select expected at ") + (a.n < 3 ? "least 3" : "most 4") + " arguments, got " + std::to_string(a.n));
        static const int fileno = intern("fileno"), fl = intern("__float__"); V limit = a.n > 3 ? a[3] : V::Nil();
        if (!limit.none()) { V f; const V& u = unwrapped(limit); if (!(u.t == INT || u.t == BOOL || u.t == FLOAT || (!u.is(K_STR) && find_attr(limit, fl, f)))) raise(E_TypeError, "timeout must be a float or None"); double s = number(limit); if (std::isnan(s)) raise(E_ValueError, "Invalid value NaN (not a number)"); if (s < 0) raise(E_ValueError, "timeout must be non-negative"); }
        std::vector<V> in[3]; std::vector<sock_t> fd[3];
        for (int k = 0; k < 3; ++k) {
            try { in[k] = to_vec(a[k]); } catch (PyExc& e) { if (exc_match(e.v, E_TypeError)) raise(E_TypeError, "arguments 1-3 must be sequences"); throw; }
            for (auto& x : in[k]) {
                const V* n = &unwrapped(x); V r; if (n->t != INT && n->t != BOOL) { V f; if (!find_attr(x, fileno, f)) raise(E_TypeError, "argument must be an int, or have a fileno() method."); r = callv(f); n = &unwrapped(r); if (n->t != INT && n->t != BOOL) raise(E_TypeError, "fileno() returned a non-integer"); }
                int64_t i = integer(*n); if (i < 0) raise(E_ValueError, "file descriptor cannot be a negative integer (" + std::to_string(i) + ")"); fd[k].push_back((sock_t)i); } }
        Deadline d(limit); int r;
#ifdef _WIN32
        if (fd[0].empty() && fd[1].empty() && fd[2].empty()) { if (!d.forever) wait_seconds(d.ms() / 1000.0); else for (;;) wait_seconds(3600); return tuple({list({}), list({}), list({})}); }
        struct Set { std::vector<sock_t> b; fd_set* of(const std::vector<sock_t>& v) { b.assign(v.size() + 1, 0); *(u_int*)b.data() = (u_int)v.size(); std::copy(v.begin(), v.end(), b.begin() + 1); return v.empty() ? nullptr : (fd_set*)b.data(); } } set[3];      // as a fd_set, of any length
#else
        std::vector<pollfd> p; auto at = [&](sock_t s) { return std::find_if(p.begin(), p.end(), [&](auto& x) { return x.fd == s; }); };
        for (int k = 0; k < 3; ++k) for (sock_t s : fd[k]) { auto i = at(s); if (i == p.end()) { pollfd x{}; x.fd = s; i = p.insert(i, x); } i->events |= k == 0 ? POLLIN : k == 1 ? POLLOUT : POLLPRI; }
#endif
        for (;;) {
            int t = d.ms(), cut = main_waits() && (t < 0 || t > 100) ? 100 : t;
#ifdef _WIN32
            fd_set* f[3]; for (int k = 0; k < 3; ++k) f[k] = set[k].of(fd[k]); timeval tv{cut / 1000, cut % 1000 * 1000}; { Unlocked u; r = ::select(0, f[0], f[1], f[2], cut < 0 ? nullptr : &tv); }
#else
            { Unlocked u; r = poll(p.data(), p.size(), cut); }
#endif
            int e = r < 0 ? sock_err() : 0; run_signals(); if (r > 0 || (r == 0 && cut == t)) break; if (r < 0 && !SOCK_INTR(e)) os_error(e); }
#ifndef _WIN32
        for (auto& x : p) if (x.revents & POLLNVAL) os_error(EBADF);
#endif
        V out[3]; for (int k = 0; k < 3; ++k) { std::vector<V> o; if (r > 0) for (size_t i = 0; i < in[k].size(); ++i) {
#ifdef _WIN32
                auto b = set[k].b.data(); bool yes = std::find(b + 1, b + 1 + *(u_int*)b, fd[k][i]) != b + 1 + *(u_int*)b;
#else
                bool yes = at(fd[k][i])->revents & (k == 0 ? POLLIN | POLLHUP | POLLERR : k == 1 ? POLLOUT | POLLERR : POLLPRI);
#endif
                if (yes) o.push_back(in[k][i]); } out[k] = list(std::move(o)); }
        return tuple({out[0], out[1], out[2]}); });
    def(m, "ready", FN {                                                // (files to read, to write, file -> SelectorKey, timeout) -> [(key, events)], for selectors.SelectSelector
        std::vector<pollfd> p; for (int k = 0; k < 2; ++k) for (auto& e : to_vec(a[k])) { sock_t s = fd_of(e); auto i = std::find_if(p.begin(), p.end(), [&](auto& x) { return x.fd == s; }); if (i == p.end()) { pollfd x{}; x.fd = s; i = p.insert(i, x); } i->events |= k ? POLLOUT : POLLIN; }
        Deadline d(a[3]); std::vector<V> o;
#ifdef _WIN32
        if (p.empty()) { if (!d.forever) wait_seconds(d.ms() / 1000.0); return list({}); }
#endif
        int r; for (;;) { int t = d.ms(), cut = main_waits() && (t < 0 || t > 100) ? 100 : t; { Unlocked u; r = poll(p.data(), (unsigned long)p.size(), cut); } int e = r < 0 ? sock_err() : 0; run_signals(); if (r > 0 || (r == 0 && cut == t)) break; if (r < 0 && !SOCK_INTR(e)) os_error(e); }
        if (r > 0) { std::sort(p.begin(), p.end(), [](auto& x, auto& y) { return x.fd < y.fd; }); for (auto& x : p) if (x.revents) { V key = callm(a[2], intern("get"), V::Int((int64_t)x.fd)); if (!truth(key)) continue;
            bool bad = x.revents & (POLLERR | POLLHUP | POLLNVAL); int64_t e = ((x.events & POLLIN) && (bad || (x.revents & POLLIN)) ? 1 : 0) | ((x.events & POLLOUT) && (bad || (x.revents & POLLOUT)) ? 2 : 0); if (e) o.push_back(tuple({key, V::Int(e & integer(to_vec(key)[2]))})); } }
        return list(std::move(o)); });
#ifndef _WIN32
    def(m, "pair", FN { int p[2]; if (::socketpair((int)integer(a[0]), (int)integer(a[1]), (int)integer(a[2]), p)) os_error(errno); not_inherited(p[0]); not_inherited(p[1]); return tuple({V::Int(p[0]), V::Int(p[1])}); });
    def(m, "cmsg_len", FN { return V::Int((int64_t)CMSG_LEN(integer(a[0]))); }); def(m, "cmsg_space", FN { return V::Int((int64_t)CMSG_SPACE(integer(a[0]))); });
    def(m, "sendmsg", FN {                                              // (fd, family, [bytes], [(level, type, bytes)], flags, address or None, timeout)
        sock_t s = fd_of(a[0]); std::vector<std::string> b, cb; for (auto& x : to_vec(a[2])) b.push_back(data(x)); std::vector<iovec> io; for (auto& x : b) io.push_back({(void*)x.data(), x.size()});
        struct C { int level, type; std::string d; }; std::vector<C> cs; size_t room = 0; for (auto& x : to_vec(a[3])) { auto t = to_vec(x); cs.push_back({(int)integer(t[0]), (int)integer(t[1]), data(t[2])}); room += CMSG_SPACE(cs.back().d.size()); }
        std::vector<uint64_t> ctl(room / 8 + 1); msghdr h{}; h.msg_iov = io.data(); h.msg_iovlen = io.size(); Addr to; int ge; if (!a[5].none()) { if (!addr_in((int)integer(a[1]), a[5], to, ge)) return V::Int(-1000000 - std::abs(ge)); h.msg_name = to.p(); h.msg_namelen = to.n; }
        if (room) { h.msg_control = ctl.data(); h.msg_controllen = room; auto c = CMSG_FIRSTHDR(&h); for (auto& x : cs) { c->cmsg_level = x.level; c->cmsg_type = x.type; c->cmsg_len = CMSG_LEN(x.d.size()); std::memcpy(CMSG_DATA(c), x.d.data(), x.d.size()); c = CMSG_NXTHDR(&h, c); } }
        int f = (int)integer(a[4]) | MSG_NOSIGNAL; return V::Int((int64_t)retry(s, true, a[6], [&] { return ::sendmsg(s, &h, f); })); });
    def(m, "recvmsg", FN {                                              // (fd, [sizes], ancbufsize, flags, timeout) -> ([bytes], [(level, type, bytes)], flags, address)
        sock_t s = fd_of(a[0]); std::vector<std::string> b; for (auto& x : to_vec(a[1])) b.emplace_back((size_t)integer(x), '\0'); std::vector<iovec> io; for (auto& x : b) io.push_back({x.data(), x.size()});
        size_t room = (size_t)integer(a[2]); std::vector<uint64_t> ctl(room / 8 + 1); msghdr h{}; Addr from; int f = (int)integer(a[3]);
#ifdef MSG_CMSG_CLOEXEC
        f |= MSG_CMSG_CLOEXEC;
#endif
        auto r = retry(s, false, a[4], [&] { h = msghdr{}; h.msg_iov = io.data(); h.msg_iovlen = io.size(); h.msg_name = from.p(); h.msg_namelen = sizeof from.s; if (room) { h.msg_control = ctl.data(); h.msg_controllen = room; } return ::recvmsg(s, &h, f); });
        std::vector<V> out, anc; size_t left = (size_t)r; for (auto& x : b) { size_t n = std::min(left, x.size()); out.push_back(bytes(x.substr(0, n))); left -= n; } from.n = h.msg_namelen;
        if (room) for (auto c = CMSG_FIRSTHDR(&h); c; c = CMSG_NXTHDR(&h, c)) {
            size_t at = (size_t)((char*)CMSG_DATA(c) - (char*)ctl.data()), n = std::min<size_t>(c->cmsg_len - CMSG_LEN(0), h.msg_controllen > at ? h.msg_controllen - at : 0); anc.push_back(tuple({V::Int(c->cmsg_level), V::Int(c->cmsg_type), bytes(std::string((char*)CMSG_DATA(c), n))})); }
        int fl = h.msg_flags;
#ifdef MSG_CMSG_CLOEXEC
        fl &= ~MSG_CMSG_CLOEXEC;
#endif
        return tuple({list(std::move(out)), list(std::move(anc)), V::Int(fl), from.n ? addr_out(from) : V::Nil()}); });
    def(m, "poll_events", FN {                                          // ([(fd, events)], milliseconds or None) -> [(fd, revents)]
        std::vector<pollfd> p; for (auto& e : to_vec(a[0])) { auto t = to_vec(e); pollfd x{}; x.fd = (int)integer(t[0]); x.events = (short)integer(t[1]); p.push_back(x); }
        Deadline d(a[1].none() ? V::Nil() : V::Flt(number(a[1]) / 1000)); int r;
        for (;;) { int t = d.ms(), cut = main_waits() && (t < 0 || t > 100) ? 100 : t; { Unlocked u; r = poll(p.data(), (unsigned long)p.size(), cut); } int e = r < 0 ? errno : 0; run_signals(); if (r > 0 || (r == 0 && cut == t)) break; if (r < 0 && !SOCK_INTR(e)) os_error(e); }
        std::vector<V> o; for (auto& x : p) if (x.revents) o.push_back(tuple({V::Int(x.fd), V::Int((int64_t)(unsigned short)x.revents)})); return list(std::move(o)); });
#endif
#ifdef __linux__
    def(m, "epoll_new", FN { int f = epoll_create1(EPOLL_CLOEXEC); if (f < 0) os_error(errno); return V::Int(f); });
    def(m, "epoll_ctl", FN { epoll_event e{}; e.events = (uint32_t)integer(a[3]); e.data.fd = (int)integer(a[2]); if (epoll_ctl((int)integer(a[0]), (int)integer(a[1]), (int)integer(a[2]), &e)) os_error(errno); return V::Nil(); });
    def(m, "epoll_wait", FN {                                           // (epfd, seconds or None, most) -> [(fd, events)]
        int ep = (int)integer(a[0]), r; std::vector<epoll_event> v((size_t)integer(a[2])); Deadline d(a[1]);
        for (;;) { int t = d.ms(), cut = main_waits() && (t < 0 || t > 100) ? 100 : t; { Unlocked u; r = epoll_wait(ep, v.data(), (int)v.size(), cut); } int e = r < 0 ? errno : 0; run_signals(); if (r > 0 || (r == 0 && cut == t)) break; if (r < 0 && !SOCK_INTR(e)) os_error(e); }
        std::vector<V> o; for (int i = 0; i < r; ++i) o.push_back(tuple({V::Int(v[i].data.fd), V::Int((int64_t)v[i].events)})); return list(std::move(o)); });
#endif
    def(m, "servbyport", FN { std::string p = a[1].none() ? "" : text(a[1]); auto e = getservbyport(htons((unsigned short)integer(a[0])), a[1].none() ? nullptr : p.c_str()); return e ? str(e->s_name) : V::Nil(); });
    def(m, "interfaces", FN { return interfaces(); });
    def(m, "name_index", FN { return V::Int(IP(if_nametoindex)(text(a[0]).c_str())); });
    def(m, "index_name", FN { char b[256]; errno = 0; return IP(if_indextoname)((unsigned)integer(a[0]), b) ? str(b) : V::Int(errno); });


    return m;
}
}

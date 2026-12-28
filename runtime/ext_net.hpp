#pragma once
#include "viper_ext.hpp"
#ifdef _WIN32
#include <winsock2.h>
#include <ws2tcpip.h>
#undef min
#undef max
typedef SOCKET sock_t; typedef int slen_t;
inline int sock_err() { return WSAGetLastError(); }
#define SOCK_AGAIN(e) ((e) == WSAEWOULDBLOCK)
#define SOCK_PROGRESS(e) ((e) == WSAEWOULDBLOCK)
#define SOCK_INTR(e) ((e) == WSAEINTR)
#define poll WSAPoll
#else
#include <arpa/inet.h>
#include <cerrno>
#include <fcntl.h>
#include <netdb.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <poll.h>
#include <sys/socket.h>
#include <unistd.h>
typedef int sock_t; typedef socklen_t slen_t;
inline int sock_err() { return errno; }
#define SOCK_AGAIN(e) ((e) == EAGAIN || (e) == EWOULDBLOCK)
#define SOCK_PROGRESS(e) ((e) == EINPROGRESS)
#define SOCK_INTR(e) ((e) == EINTR)
#define closesocket close
#define INVALID_SOCKET (-1)
#endif
#ifndef MSG_NOSIGNAL
#define MSG_NOSIGNAL 0
#endif
namespace vp::ext {
inline void net_wait(sock_t s, bool write, const Deadline& d) {      // until ready, else TimeoutError
    for (;;) {
        pollfd p{}; p.fd = s; p.events = write ? POLLOUT : POLLIN; int r, t = d.ms(); { Unlocked u; r = poll(&p, 1, t); }
        if (r > 0) return; if (r == 0) raise(E_TimeoutError, "timed out"); int e = sock_err(); if (!SOCK_INTR(e)) os_error(e);
    }
}
}

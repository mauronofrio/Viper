import _net
import sys

error = OSError


def _fd(x):
    fd = x if isinstance(x, int) else x.fileno()
    if fd < 0:
        raise ValueError("file descriptor cannot be a negative integer (-1)")
    return fd


def select(rlist, wlist, xlist, timeout=None):
    rlist, wlist, xlist = list(rlist), list(wlist), list(xlist)
    if timeout is not None and timeout < 0:
        raise ValueError("timeout must be non-negative")
    want = {}
    for i, items in enumerate((rlist, wlist)):
        for x in items:
            want.setdefault(_fd(x), [False, False])[i] = True
    ready = {fd: (r, w) for fd, r, w in _net.poll([(fd, r, w) for fd, (r, w) in want.items()], timeout)}
    none = (False, False)
    return [x for x in rlist if ready.get(_fd(x), none)[0]], [x for x in wlist if ready.get(_fd(x), none)[1]], []


if sys.platform != "win32":
    POLLIN, POLLPRI, POLLOUT, POLLERR, POLLHUP, POLLNVAL, POLLRDNORM, POLLRDBAND = 1, 2, 4, 8, 16, 32, 64, 128
    if sys.platform == "linux":
        POLLWRNORM, POLLWRBAND, POLLMSG, POLLRDHUP = 256, 512, 1024, 0x2000
    else:
        POLLWRNORM, POLLWRBAND = 4, 256
    PIPE_BUF = 4096 if sys.platform == "linux" else 512

    class _Poll:
        __module__, __qualname__ = "select", "poll"

        def __init__(self): self._fds, self._busy = {}, False

        def register(self, fd, eventmask=POLLIN | POLLPRI | POLLOUT, /): self._fds[_fd(fd)] = _mask(eventmask)

        def modify(self, fd, eventmask, /):
            fd = _fd(fd)
            if fd not in self._fds:
                raise FileNotFoundError(2, "No such file or directory")
            self._fds[fd] = _mask(eventmask)

        def unregister(self, fd, /): del self._fds[_fd(fd)]

        def poll(self, timeout=None, /):
            if self._busy:
                raise RuntimeError("concurrent poll() invocation")
            self._busy = True
            try:
                return _net.poll_events(list(self._fds.items()), None if timeout is None or timeout < 0 else timeout)
            finally:
                self._busy = False

    def _mask(n):
        if n < 0:
            raise ValueError("value must be positive")
        if n > 0xFFFF:
            raise OverflowError("Python int too large for C unsigned short")
        return n if n < 0x8000 else n - 0x10000

    def poll(): return _Poll()

if sys.platform == "linux" and hasattr(_net, "epoll_new"):
    EPOLLIN, EPOLLPRI, EPOLLOUT, EPOLLERR, EPOLLHUP, EPOLLRDNORM, EPOLLRDBAND, EPOLLWRNORM, EPOLLWRBAND, EPOLLMSG, EPOLLRDHUP = 1, 2, 4, 8, 16, 64, 128, 256, 512, 1024, 0x2000
    EPOLLEXCLUSIVE, EPOLLWAKEUP, EPOLLONESHOT, EPOLLET, EPOLL_CLOEXEC = 1 << 28, 1 << 29, 1 << 30, 1 << 31, 0o2000000

    class epoll:
        def __init__(self, sizehint=-1, flags=0):
            if sizehint < -1 or sizehint == 0:
                raise ValueError("negative sizehint")
            if flags & ~EPOLL_CLOEXEC:
                raise OSError(22, "Invalid argument")
            self._ep = _net.epoll_new()

        def _open(self):
            if self._ep < 0:
                raise ValueError("I/O operation on closed epoll object")
            return self._ep

        def close(self):
            fd, self._ep = self._ep, -1
            if fd >= 0:
                _net.close(fd)

        def __del__(self):
            if getattr(self, "_ep", -1) >= 0:
                self.close()

        @property
        def closed(self): return self._ep < 0

        def fileno(self): return self._open()
        def register(self, fd, eventmask=EPOLLIN | EPOLLPRI | EPOLLOUT): _net.epoll_ctl(self._open(), 1, _fd(fd), eventmask)
        def modify(self, fd, eventmask): _net.epoll_ctl(self._open(), 3, _fd(fd), eventmask)
        def unregister(self, fd): _net.epoll_ctl(self._open(), 2, _fd(fd), 0)

        def poll(self, timeout=None, maxevents=-1):
            ep = self._open()
            if maxevents == -1:
                maxevents = 1023
            elif maxevents <= 0:
                raise ValueError(f"maxevents must be greater than 0, got {maxevents}")
            return _net.epoll_wait(ep, None if timeout is None or timeout < 0 else timeout, maxevents)

        def __enter__(self):
            self._open()
            return self

        def __exit__(self, *exc): self.close()

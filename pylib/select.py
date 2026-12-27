import _net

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

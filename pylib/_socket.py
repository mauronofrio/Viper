"""The socket type and functions behind the standard socket.py, on top of the native _net module."""
import _net
import sys as _sys
import errno as _errno

_host_constants_ = None          # the compiler puts here the constants of the _socket it runs with: they belong to the system
has_ipv6 = True
error, timeout = OSError, TimeoutError
_WIN = _sys.platform == "win32"
_default = None


class herror(OSError): pass
class gaierror(OSError): pass


def _gai(code):
    if code:
        raise gaierror(code, "getaddrinfo failed" if _WIN else _net.gai_strerror(code))


def _host(h):
    if isinstance(h, (bytes, bytearray)):
        return h.decode("ascii")
    if not isinstance(h, str):
        raise TypeError(f"str, bytes or bytearray expected, not {type(h).__name__}")
    return h if h.isascii() else h.encode("idna").decode("ascii")


def _address(family, address, what):
    if not _WIN and family == AF_UNIX:
        if isinstance(address, str):
            import os
            address = os.fsencode(address)
        elif not isinstance(address, (bytes, bytearray, memoryview)):
            raise TypeError(f"a bytes-like object is required, not '{type(address).__name__}'")
        return bytes(address)
    if family not in (AF_INET, AF_INET6):
        raise OSError(f"{what}(): bad family")
    if not isinstance(address, tuple):
        raise TypeError(f"{what}(): AF_INET{'6' if family == AF_INET6 else ''} address must be tuple, not {type(address).__name__}")
    if not isinstance(address[1], int):
        raise TypeError(f"'{type(address[1]).__name__}' object cannot be interpreted as an integer")
    if not 0 <= address[1] <= 65535:
        raise OverflowError(f"{what}(): port must be 0-65535.")
    return (_host(address[0]),) + tuple(address[1:])


def _seconds(value):
    if not isinstance(value, float):
        if not hasattr(type(value), "__index__"):
            raise TypeError(f"'{type(value).__name__}' object cannot be interpreted as an integer")
        value = value.__index__()
    if value != value:
        raise ValueError("Invalid value NaN (not a number)")
    if value < 0:
        raise ValueError("Timeout value out of range")
    if value >= 2**63 / 10**9:
        raise OverflowError("timestamp out of range for platform time_t" if value >= 2**63 else "timeout doesn't fit into C timeval" if _WIN else "timestamp too large to convert to C PyTime_t")
    return float(value)


class socket:
    _fd = -1
    _timeout = None

    def __init__(self, family=-1, type=-1, proto=-1, fileno=None):
        if _WIN and isinstance(fileno, bytes):
            self._fd, family, type, proto = _net.fromshare(fileno)
        elif fileno is not None:
            self._fd = fileno
            if family == -1:
                name = _net.getsockname(fileno)
                family = AF_UNIX if name.__class__ in (str, bytes) else AF_INET6 if len(name) == 4 else AF_INET
            if type == -1:
                type = _net.getsockopt(fileno, SOL_SOCKET, SO_TYPE, 0)
            proto = 0 if proto == -1 else proto
        else:
            family = AF_INET if family == -1 else family
            type = SOCK_STREAM if type == -1 else type
            proto = 0 if proto == -1 else proto
            self._fd = _net.socket(int(family), int(type), int(proto))
        self._family, self._type, self._proto = int(family), int(type), int(proto)
        if _default is not None:
            self.settimeout(_default)

    @property
    def family(self): return self._family

    @property
    def type(self): return self._type

    @property
    def proto(self): return self._proto

    @property
    def timeout(self): return self._timeout

    def fileno(self): return self._fd

    def detach(self):
        fd, self._fd = self._fd, -1
        return fd

    if _WIN:
        def share(self, process_id, /):
            if not isinstance(process_id, int):
                raise TypeError(f"'{type(process_id).__name__}' object cannot be interpreted as an integer")
            return _net.share(self._fd, process_id)

    def close(self):
        fd, self._fd = self._fd, -1
        if fd != -1:
            try:
                _net.close(fd)
            except ConnectionResetError:
                pass

    def __del__(self):
        fd, self._fd = self._fd, -1
        if fd != -1:
            try:
                _net.close(fd)
            except OSError:
                pass

    def settimeout(self, value):
        if value is not None:
            value = _seconds(value)
        _net.setblocking(self._fd, value is None)
        self._timeout = value

    def gettimeout(self): return self._timeout
    def setblocking(self, flag): self.settimeout(None if flag else 0.0)
    def getblocking(self): return self._timeout is None or self._timeout > 0

    def connect(self, address):
        _gai(_net.connect(self._fd, self._family, _address(self._family, address, "connect"), self._timeout))

    def connect_ex(self, address):
        try:
            self.connect(address)
        except gaierror:
            raise
        except TimeoutError as e:
            return e.errno or (10035 if _WIN else _errno.EAGAIN)
        except OSError as e:
            if e.errno is None:
                raise
            return e.errno
        return 0

    def bind(self, address): _gai(_net.bind(self._fd, self._family, _address(self._family, address, "bind")))
    def listen(self, backlog=128): _net.listen(self._fd, max(0, backlog))
    def _accept(self): return _net.accept(self._fd, self._timeout)
    def recv(self, bufsize, flags=0): return _net.recv(self._fd, bufsize, int(flags), self._timeout)
    def recvfrom(self, bufsize, flags=0): return _net.recvfrom(self._fd, bufsize, int(flags), self._timeout)

    def recv_into(self, buffer, nbytes=0, flags=0):
        view, nbytes = _into(buffer, nbytes, "recv_into", "buffer too small for requested bytes")
        data = _net.recv(self._fd, nbytes, int(flags), self._timeout)
        view[:len(data)] = data
        return len(data)

    def recvfrom_into(self, buffer, nbytes=0, flags=0):
        view, nbytes = _into(buffer, nbytes, "recvfrom_into", "nbytes is greater than the length of the buffer")
        data, addr = _net.recvfrom(self._fd, nbytes, int(flags), self._timeout)
        view[:len(data)] = data
        return len(data), addr

    def send(self, data, flags=0): return _net.send(self._fd, _data(data), int(flags), self._timeout)
    def sendall(self, data, flags=0): _net.sendall(self._fd, _data(data), int(flags), self._timeout)

    def sendto(self, data, flags, address=None):
        if address is None:
            flags, address = 0, flags
        n = _net.sendto(self._fd, self._family, _data(data), int(flags), _address(self._family, address, "sendto"), self._timeout)
        if n < 0:
            _gai(-1000000 - n if _WIN else n + 1000000)
        return n

    def shutdown(self, how): _net.shutdown(self._fd, int(how))
    def getsockname(self): return _net.getsockname(self._fd)
    def getpeername(self): return _net.getpeername(self._fd)
    def getsockopt(self, level, option, buflen=0): return _net.getsockopt(self._fd, level, option, buflen)

    def setsockopt(self, level, option, value, optlen=None):
        _net.setsockopt(self._fd, level, option, value if value is not None else bytes(optlen))


    if not _WIN:
        def sendmsg(self, buffers, ancdata=(), flags=0, address=None, /):
            n = _net.sendmsg(self._fd, self._family, [_data(b) for b in buffers], [(level, kind, _data(d)) for level, kind, d in ancdata], int(flags),
                             None if address is None else _address(self._family, address, "sendmsg"), self._timeout)
            if n < 0:
                _gai(n + 1000000)
            return n

        def recvmsg(self, bufsize, ancbufsize=0, flags=0, /):
            if bufsize < 0:
                raise ValueError("negative buffer size in recvmsg()")
            data, anc, flags, addr = _net.recvmsg(self._fd, [bufsize], _anc(ancbufsize), int(flags), self._timeout)
            return data[0], anc, flags, addr

        def recvmsg_into(self, buffers, ancbufsize=0, flags=0, /):
            views = [_into(b, 0, "recvmsg_into", "")[0] for b in buffers]
            data, anc, flags, addr = _net.recvmsg(self._fd, [v.nbytes for v in views], _anc(ancbufsize), int(flags), self._timeout)
            for v, d in zip(views, data):
                v.cast("B")[:len(d)] = d
            return sum(map(len, data)), anc, flags, addr


SocketType = socket
if not _WIN:
    def _anc(n):
        if n < 0:
            raise ValueError("invalid ancillary data buffer length")
        return n

    def socketpair(family=None, type=1, proto=0, /):
        family = AF_UNIX if family is None else family
        return tuple(socket(family, type, proto, fd) for fd in _net.pair(int(family), int(type), int(proto)))

    def CMSG_LEN(n, /):
        if n < 0 or n > 0x7fffffff:
            raise OverflowError("CMSG_LEN() argument out of range")
        return _net.cmsg_len(n)

    def CMSG_SPACE(n, /):
        if n < 0 or n > 0x7fffffff:
            raise OverflowError("CMSG_SPACE() argument out of range")
        return _net.cmsg_space(n)


def _into(buffer, nbytes, what, small):
    """Where to receive, and how much."""
    try:
        view = memoryview(buffer)
    except TypeError:
        view = None
    if view is None or view.readonly:
        raise TypeError(f"{what}() argument 1 must be read-write bytes-like object, not {type(buffer).__name__}")
    if nbytes < 0:
        raise ValueError(f"negative buffersize in {what}")
    if nbytes > view.nbytes:
        raise ValueError(small)
    return view, nbytes or view.nbytes


def _data(d):
    if isinstance(d, str):
        raise TypeError("a bytes-like object is required, not 'str'")
    return bytes(d)


def getdefaulttimeout(): return _default


def setdefaulttimeout(timeout):
    global _default
    _default = None if timeout is None else _seconds(timeout)


def close(fd): _net.close(fd)
def dup(fd): return _net.dup(fd)
def gethostname(): return _net.gethostname()


def getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    if isinstance(port, (bytes, bytearray)):
        port = port.decode()
    r = _net.getaddrinfo(None if host is None else _host(host), port, int(family), int(type), int(proto), int(flags))
    if isinstance(r, int):
        _gai(r)
    return r


def _no_nul(host, f):
    if ("\0" if isinstance(host, str) else b"\0") in host:
        raise TypeError(f"{f}() argument 1 must be encoded string without null bytes, not {type(host).__name__}")


def _name(s):
    if "\0" in s:
        raise ValueError("embedded null character")
    return s


def gethostbyname(host):
    _no_nul(host, "gethostbyname")
    if host == "":
        return "0.0.0.0"
    return getaddrinfo(host, None, AF_INET, SOCK_STREAM)[0][4][0]


def gethostbyname_ex(host):
    _no_nul(host, "gethostbyname_ex")
    r = getaddrinfo(host, None, AF_INET, SOCK_STREAM, 0, AI_CANONNAME)
    return r[0][3] or host, [], [x[4][0] for x in r]


def getnameinfo(sockaddr, flags):
    r = _net.getnameinfo((_host(sockaddr[0]),) + tuple(sockaddr[1:]), int(flags))
    if isinstance(r, int):
        _gai(r)
    return r


def gethostbyaddr(host):
    _no_nul(host, "gethostbyaddr")
    ip = getaddrinfo(host, None, 0, SOCK_STREAM)[0][4]
    try:
        return getnameinfo((ip[0], 0), 8 if not _WIN else 4)[0], [], [ip[0]]
    except gaierror:
        raise herror(11004 if _WIN else 1, "host not found") from None


def getservbyname(name, proto=None):
    _name(name)
    _name(proto or "")
    try:
        return getaddrinfo(None, name, AF_INET, SOCK_DGRAM if proto == "udp" else SOCK_STREAM)[0][4][1]
    except gaierror:
        raise OSError("service/proto not found") from None


def getservbyport(*args):
    if not 1 <= len(args) <= 2:
        raise TypeError(f"getservbyport() takes at {'most 2 arguments' if args else 'least 1 argument'} ({len(args)} given)")
    port, proto = _index(args[0]), args[1] if len(args) == 2 else None
    if not 0 <= port <= 65535:
        raise OverflowError("getservbyport: port must be 0-65535.")
    r = _net.servbyport(port, None if proto is None else _name(proto))
    if r is None:
        raise OSError("port/proto not found")
    return r


def _index(n):
    if not hasattr(type(n), "__index__"):
        raise TypeError(f"'{type(n).__name__}' object cannot be interpreted as an integer")
    return n.__index__()


def if_nameindex(): return _net.interfaces()


def if_nametoindex(name, /):
    r = _net.name_index(_name(_fsdecode(name)))
    if not r:
        raise OSError("no interface with this name")
    return r


def _fsdecode(s): return s.decode() if isinstance(s, bytes) else s


def if_indextoname(index, /):
    r = _net.index_name(_index(index))
    if type(r) is int:
        import os
        raise OSError(r, os.strerror(r) if r else "Error")
    return r


def getprotobyname(name):
    try:
        return {"tcp": 6, "udp": 17, "icmp": 1, "ip": 0, "ipv6": 41}[_name(name).lower()]
    except KeyError:
        raise OSError("protocol not found") from None


def _swap(n, size, what=""):
    if n < 0:
        raise OverflowError(f"{what}: can't convert negative Python int to C 16-bit unsigned integer" if size == 2 else "can't convert negative value to unsigned int")
    if n >> 8 * size:
        raise OverflowError(f"{what}: Python int too large to convert to C 16-bit unsigned integer" if size == 2
                            else "Python int too large to convert to C unsigned long" if _WIN or n >> 64 else "int larger than 32 bits")
    return int.from_bytes(n.to_bytes(size, "big"), _sys.byteorder)


def htons(x): return _swap(x, 2, "htons")
def ntohs(x): return _swap(x, 2, "ntohs")
def htonl(x): return _swap(x, 4)
def ntohl(x): return _swap(x, 4)


def inet_pton(family, ip):
    r = _net.pton(int(family), ip)
    if r is None:
        raise OSError("illegal IP address string passed to inet_pton")
    return r


def inet_ntop(family, packed): return _net.ntop(int(family), bytes(packed))


def inet_aton(ip):
    r = _net.aton(_name(ip))
    if r is None:
        raise OSError("illegal IP address string passed to inet_aton")
    return r


def inet_ntoa(packed):
    if len(packed) != 4:
        raise OSError("packed IP wrong length for inet_ntoa")
    return ".".join(str(b) for b in bytes(packed))

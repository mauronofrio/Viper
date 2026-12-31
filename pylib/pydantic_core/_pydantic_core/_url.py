"""Url and MultiHostUrl, their validators, and the parser of URLs of the WHATWG as Rust's url does it."""
from operator import index

from ._build import is_strict, need, option
from ._errors import SchemaError, ValError, bad, validation_error
from ._idna import decode_label, to_ascii
from ._input import State, v_str
from ._simple import Validator
from ._strings import one_of

PORTS = {"http": 80, "ws": 80, "https": 443, "wss": 443, "ftp": 21, "file": None}
CONTROLS = "".join(map(chr, range(32))) + "\x7f"
FRAGMENT = frozenset(CONTROLS + ' "<>`')
PATH = FRAGMENT | frozenset("#?{}")
USERINFO = PATH | frozenset("/:;=@[\\]^|")
QUERY = frozenset(CONTROLS + ' "#<>')
SPECIAL_QUERY = QUERY | {"'"}
CONTROLS = frozenset(CONTROLS)
OPAQUE_DENIED = frozenset("\0\t\n\r #/:<>?@[\\]^|")
HEX = "0123456789abcdefABCDEF"
SCHEME = frozenset("abcdefghijklmnopqrstuvwxyz0123456789+-.")
LETTERS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ")
POINTS = LETTERS | frozenset("0123456789!$&'()*+,-./:;=?@_~")
UP = ("..", "%2e%2e", "%2e.", ".%2e")
BLANKS = "".join(map(chr, range(33)))
EMPTY_HOST = "empty host"
BAD_DOMAIN = "invalid international domain name"
BAD_PORT = "invalid port number"
BAD_V4 = "invalid IPv4 address"
BAD_V6 = "invalid IPv6 address"
BAD_CHARACTER = "invalid domain character"
RELATIVE = "relative URL without a base"
NO_HOST = "a cannot-be-a-base URL doesn\u2019t have a host to set"


class ParseError(Exception):
    """The text of an error of the crate."""


def quote(s, chars):
    """The bytes of these characters, and everything that is not ASCII, as %XX."""
    if s.isascii() and chars.isdisjoint(s):
        return s
    r = []
    for c in s:
        if c >= "\x80":
            for b in c.encode("utf-8"):
                r.append(f"%{b:02X}")
        elif c in chars:
            r.append(f"%{ord(c):02X}")
        else:
            r.append(c)
    return "".join(r)


def unquote(s):
    """The bytes meant by a text with %XX."""
    b = s.encode("utf-8")
    if b"%" not in b:
        return b
    parts = b.split(b"%")
    r = [parts[0]]
    for x in parts[1:]:
        if len(x) > 1 and chr(x[0]) in HEX and chr(x[1]) in HEX:
            r.append(bytes((int(x[:2], 16),)))
            r.append(x[2:])
        else:
            r.append(b"%")
            r.append(x)
    return b"".join(r)


def _drive(s):
    return len(s) == 2 and s[0] in LETTERS and s[1] in ":|"


def _path_drive(s):
    """A path that starts with /C: or /C|."""
    return len(s) >= 3 and s[0] in "/\\?#" and s[1] in LETTERS and s[2] in ":|" and (len(s) == 3 or s[3] in "/\\?#")


def _v4_number(s):
    """None = not a number, -1 = too large."""
    if not s:
        return None
    base = 10
    digits = "0123456789"
    if s[:2] in ("0x", "0X"):
        s = s[2:]
        base = 16
        digits = HEX
    elif len(s) > 1 and s[0] == "0":
        s = s[1:]
        base = 8
        digits = "01234567"
    if not s:
        return 0
    for c in s:
        if c not in digits:
            return None
    s = s.lstrip("0") or "0"
    if len(s) > 11:
        return -1
    n = int(s, base)
    return n if n < 1 << 32 else -1


def _is_number(domain):
    parts = domain.split(".")
    last = parts.pop()
    if not last:
        if not parts:
            return False
        last = parts.pop()
    if last and last.isdigit():
        return True
    return _v4_number(last) is not None


def _v4(domain):
    parts = domain.split(".")
    if not parts[-1]:
        parts.pop()
    if len(parts) > 4:
        raise ParseError(BAD_V4)
    numbers = [_v4_number(x) for x in parts]
    if None in numbers or -1 in numbers:
        raise ParseError(BAD_V4)
    n = numbers.pop()
    if n > 0xFFFFFFFF >> 8 * len(numbers):
        raise ParseError(BAD_V4)
    for i, x in enumerate(numbers):
        if x > 255:
            raise ParseError(BAD_V4)
        n += x << 8 * (3 - i)
    return f"{n >> 24}.{n >> 16 & 255}.{n >> 8 & 255}.{n & 255}"


def _v6(s):
    pieces = [0] * 8
    at = i = 0
    compress = None
    n = len(s)
    wrong = ParseError(BAD_V6)
    if n < 2:
        raise wrong
    if s[0] == ":":
        if s[1] != ":":
            raise wrong
        i = 2
        at = compress = 1
    v4 = False
    while i < n:
        if at == 8:
            raise wrong
        if s[i] == ":":
            if compress is not None:
                raise wrong
            i += 1
            at += 1
            compress = at
            continue
        start = i
        end = min(n, start + 4)
        value = 0
        while i < end and s[i] in HEX:
            value = value * 16 + int(s[i], 16)
            i += 1
        if i < n:
            if s[i] == ".":
                if i == start or at > 6:
                    raise wrong
                i = start
                v4 = True
                break
            if s[i] != ":":
                raise wrong
            i += 1
            if i == n:
                raise wrong
        pieces[at] = value
        at += 1
    if v4:
        seen = 0
        while i < n:
            if seen:
                if seen < 4 and s[i] == ".":
                    i += 1
                else:
                    raise wrong
            x = None
            while i < n and "0" <= s[i] <= "9":
                d = ord(s[i]) - 48
                if x is None:
                    x = d
                elif x == 0:
                    raise wrong
                else:
                    x = x * 10 + d
                    if x > 255:
                        raise wrong
                i += 1
            if x is None:
                raise wrong
            pieces[at] = pieces[at] * 256 + x
            seen += 1
            if seen == 2 or seen == 4:
                at += 1
        if seen != 4:
            raise wrong
    if compress is not None:
        k = at - compress
        pieces = pieces[:compress] + [0] * (8 - at) + pieces[compress:compress + k]
    elif at != 8:
        raise wrong
    # the longest run of zeros, the first of the equal ones, becomes ::
    best = where = run = 0
    for i, x in enumerate(pieces):
        run = 0 if x else run + 1
        if run > best:
            best = run
            where = i + 1 - run
    if best < 2:
        return "[" + ":".join([f"{x:x}" for x in pieces]) + "]"
    return "[" + ":".join([f"{x:x}" for x in pieces[:where]]) + "::" + ":".join([f"{x:x}" for x in pieces[where + best:]]) + "]"


def parse_host(s, special):
    """(text, whether it is a domain)"""
    if s[:1] == "[":
        if s[-1] != "]":
            raise ParseError(BAD_V6)
        return _v6(s[1:-1]), False
    if not special:
        if not OPAQUE_DENIED.isdisjoint(s):
            raise ParseError(BAD_CHARACTER)
        return quote(s, CONTROLS), True
    d = to_ascii(unquote(s))
    if d is None:
        raise ParseError(BAD_DOMAIN)
    if not d:
        raise ParseError(EMPTY_HOST)
    if _is_number(d):
        return _v4(d), False
    return d, True


class Parsed:
    """The parts of an URL, as they are written in it."""
    __slots__ = ("scheme", "authority", "user", "username", "password", "host", "domain", "port", "dot", "path", "query", "fragment")

    def __init__(self, scheme):
        self.scheme = scheme
        self.authority = False      # with //
        self.user = ""              # all of it, the @ too
        self.username = ""
        self.password = None
        self.host = None            # None: there is no host, or it is empty
        self.domain = False         # the host is a name, not an address
        self.port = None
        self.dot = ""               # /. in front of a path with // when there is no authority
        self.path = ""
        self.query = None
        self.fragment = None

    def copy(self):
        r = Parsed(self.scheme)
        for k in Parsed.__slots__:
            setattr(r, k, getattr(self, k))
        return r

    def before(self):
        s = self.scheme + ":"
        if self.authority:
            s += "//" + self.user + (self.host or "")
            if self.port is not None:
                s += f":{self.port}"
        return s + self.dot

    def text(self, path=None):
        s = self.before() + (self.path if path is None else path)
        if self.query is not None:
            s += "?" + self.query
        if self.fragment is not None:
            s += "#" + self.fragment
        return s

    def opaque(self):
        """Cannot be a base."""
        return not self.authority and self.path[:1] != "/"

    def set_host(self, host):
        if self.opaque():
            raise ParseError(NO_HOST)
        special = self.scheme in PORTS
        if not host and special and self.scheme != "file":
            raise ParseError(EMPTY_HOST)
        if host[:1] != "[" or host[-1:] != "]":
            i = host.find(":")
            if i == 0:
                raise ParseError(BAD_CHARACTER)
            if i > 0:
                host = host[:i]
        host, self.domain = parse_host(host, special)
        self.host = host or None
        self.authority = True

    def set_port(self, port):
        if self.host is None or self.scheme == "file":
            raise ParseError(EMPTY_HOST)
        self.port = None if port == PORTS.get(self.scheme) else port

    def set_path(self, path):
        path = _clean(path)
        p = Parser(path, False, True)
        if self.opaque():
            if path[:1] == "/":
                path = "%2F" + path[1:]
            self.path = quote(path, CONTROLS)
        else:
            self.path = ""
            p.path_start(self, path)


def _clean(s):
    if "\t" in s or "\n" in s or "\r" in s:
        return s.replace("\t", "").replace("\n", "").replace("\r", "")
    return s


class Parser:
    """violation: the last break of the rules, kept only when strict."""
    __slots__ = ("strict", "setter", "violation", "text", "has_host")

    def __init__(self, text, strict, setter=False):
        self.strict = strict
        self.setter = setter
        self.violation = None
        self.text = text
        self.has_host = False

    def log(self, text):
        if self.strict:
            self.violation = text

    def check(self, s, after=""):
        """after: what follows the text, for a % at its end."""
        if not self.strict or POINTS.issuperset(s):
            return
        whole = s + after[:2]
        for i, c in enumerate(s):
            if c == "%":
                x = whole[i + 1:i + 3]
                if len(x) < 2 or x[0] not in HEX or x[1] not in HEX:
                    self.violation = "expected 2 hex digits after %"
            elif c not in POINTS:
                n = ord(c)
                if n < 0xA0 or 0xFDD0 <= n < 0xFDF0 or n & 0xFFFE == 0xFFFE or 0xE0000 <= n < 0xE1000:
                    self.violation = "non-URL code point"

    def parse(self):
        s = self.text.strip(BLANKS)
        if len(s) < len(self.text):
            self.log("leading or trailing control or space character are ignored in URLs")
        x = _clean(s)
        if len(x) < len(s):
            self.log("tabs or newlines are ignored in URLs")
        s = x
        i = s.find(":")
        scheme = s[:i].lower() if i > 0 else ""
        if not scheme or not scheme.isascii() or s[0] not in LETTERS or not SCHEME.issuperset(scheme):
            raise ParseError(RELATIVE)
        s = s[i + 1:]
        u = Parsed(scheme)
        if scheme == "file":
            if s[:2] != "//":
                self.log("expected // after file:")
            s = self.file(u, s)
        elif scheme in PORTS:
            x = s.lstrip("/\\")
            if s[:len(s) - len(x)] != "//":
                self.log("expected //")
            s = self.after_slashes(u, x, True)
        elif s[:2] == "//":
            s = self.after_slashes(u, s[2:], False)
        elif s[:1] == "/":
            u.path = "/"
            s = self.path(u, s[1:])
            if u.path[:2] == "//":
                u.dot = "/."
        else:
            n = _find(s, "?#")
            self.check(s[:n], s[n:])
            u.path = quote(s[:n], CONTROLS)
            s = s[n:]
        if s[:1] == "?":
            i = s.find("#")
            q = s[1:] if i < 0 else s[1:i]
            self.check(q, "" if i < 0 else "#")
            u.query = quote(q, SPECIAL_QUERY if scheme in PORTS else QUERY)
            s = "" if i < 0 else s[i:]
        if s:
            s = s[1:]
            if self.strict:
                parts = s.split("\0")
                for i, x in enumerate(parts):
                    if i:
                        self.log("NULL characters are ignored in URL fragment identifiers")
                    self.check(x, "" if i == len(parts) - 1 else "\0")
            u.fragment = quote(s, FRAGMENT)
        return u

    def after_slashes(self, u, s, special):
        u.authority = True
        end = _find(s, "/?#\\" if special else "/?#")
        i = s.rfind("@", 0, end)
        if i >= 0:
            if s.find("@") != i:
                self.log("unencoded @ sign in username or password")
            user = s[:i]
            s = s[i + 1:]
            if not user:
                if s[:1] and s[0] in ("/?#\\" if special else "/?#"):
                    raise ParseError(EMPTY_HOST)
            else:
                self.check(user, "@")
                name, colon, password = user.partition(":")
                u.username = quote(name, USERINFO)
                u.user = u.username
                if password:
                    u.password = quote(password, USERINFO)
                    u.user += ":" + u.password
                if u.user:
                    u.user += "@"
        end = 0
        inside = False
        for c in s:
            if c == ":" and not inside or c in "/?#" or c == "\\" and special:
                break
            if c == "[":
                inside = True
            elif c == "]":
                inside = False
            end += 1
        host = s[:end]
        s = s[end:]
        if special and not host:
            raise ParseError(EMPTY_HOST)
        host, u.domain = parse_host(host, special)
        if not host and s[:1] == ":":
            raise ParseError(EMPTY_HOST)
        if s[:1] == ":":
            n = 1
            port = 0
            while n < len(s) and "0" <= s[n] <= "9":
                port = port * 10 + ord(s[n]) - 48
                if port > 65535:
                    raise ParseError(BAD_PORT)
                n += 1
            if n < len(s) and s[n] not in "/\\?#":
                raise ParseError(BAD_PORT)
            if n > 1 and port != PORTS.get(u.scheme):
                u.port = port
            s = s[n:]
        u.host = host or None
        if u.host is None and u.user:
            raise ParseError(EMPTY_HOST)
        self.has_host = True
        return self.path_start(u, s)

    def file(self, u, s):
        u.authority = True
        if s[:1] not in ("/", "\\"):
            u.path = "/"
            return self.path(u, s)
        if s[0] == "\\":
            self.log("backslash")
        if s[1:2] not in ("/", "\\"):
            return self.path(u, s)
        if s[1] == "\\":
            self.log("backslash")
        s = s[2:]
        end = _find(s, "/\\?#")
        host = s[:end]
        if not _drive(host):
            s = s[end:]
            if host:
                host, u.domain = parse_host(host, True)
                if host != "localhost":
                    u.host = host
        self.has_host = u.host is not None
        if self.has_host:
            s = self.path_start(u, s)
        else:
            u.path = "/"
            s = self.path(u, s)
        if not self.has_host:
            u.host = None
        return s

    def path_start(self, u, s):
        c = s[:1]
        if u.scheme in PORTS:
            if c == "\\":
                self.log("backslash")
            if u.host is not None or u.user or u.port is not None:
                u.path = "/"
                if c == "/" or c == "\\":
                    s = s[1:]
        elif c == "?" or c == "#":
            return s
        elif c and c != "/":
            u.path = "/"
        return self.path(u, s)

    def path(self, u, s):
        """Adds to the path what is in s, and returns the rest."""
        special = u.scheme in PORTS
        file = u.scheme == "file"
        ends = ("/\\" if special else "/") if self.setter else "/\\?#" if special else "/?#"
        p = u.path
        while True:
            start = len(p)
            n = _find(s, ends)
            x = s[:n]
            s = s[n:]
            if x:
                self.check(x, s)
                if file and _drive(p[1:]) and p[2] == ":":
                    p += "/"
                    start += 1
                x = quote(x, PATH)
            slash = s[:1] == "/" or s[:1] == "\\"
            if slash:
                if s[0] == "\\":
                    self.log("backslash")
                s = s[1:]
            low = x.lower() if len(x) < 7 else x
            if low in UP:
                if p[-1:] == "/":
                    i = p.rfind("/", 0, len(p) - 1)
                    if i >= 0 and not _path_drive(p[i:]):
                        p = p[:-1]
                if p and not (file and _drive(p) and p[1] == ":"):
                    i = p.rfind("/") + 1
                    if not (file and _drive(p[i:]) and p[i + 1] == ":"):
                        p = p[:i]
                if slash and p[-1:] != "/":
                    p += "/"
            elif low == "." or low == "%2e":
                if p[-1:] != "/":
                    p += "/"
            else:
                if file and start == 1 and _drive(x):
                    x = x[0] + ":"
                    if self.has_host:
                        self.log("file: with host and Windows drive letter")
                        self.has_host = False
                p += x + "/" if slash else x
            if not slash:
                break
        if file:
            p = "/" + p.lstrip("/")
        u.path = p
        return s


def _find(s, chars):
    """Where the first of the characters is, or the end."""
    r = len(s)
    for c in chars:
        i = s.find(c, 0, r)
        if i >= 0:
            r = i
    return r


def parsing(v, text):
    return bad("url_parsing", v, {"error": text})


def parse_url(s, v, strict):
    if not s:
        raise parsing(v, "input is empty")
    p = Parser(s, strict)
    try:
        u = p.parse()
    except ParseError as e:
        text = str(e)
    else:
        if p.violation is not None:
            raise bad("url_syntax_violation", v, {"error": p.violation})
        return u
    raise parsing(v, text)


def _empty_path(u, s, preserve):
    """Whether the / of the path has been added to it."""
    if not preserve or u.path != "/" or u.scheme not in PORTS:
        return False
    s = s[s.index(":") + 1:].lstrip("/")
    n = _find(s, "/?#")
    return n == len(s) or s[n] != "/"


def _unicode_host(domain):
    r = []
    for x in domain.split("."):
        if x.startswith("xn--"):
            x = decode_label(x[4:])
            if x is None:
                return None
        r.append(x)
    return ".".join(r)


def _is_punycode(u):
    if u.host is None or not u.domain or u.scheme not in PORTS:
        return False
    return any(x.startswith("xn--") for x in u.host.split("."))


def _unicode_url(s, u):
    if not _is_punycode(u):
        return s
    d = _unicode_host(u.host)
    if d is None:
        return s
    n = len(u.scheme) + 3
    return s[:n] + d + s[n + len(u.host):]


def _port(u):
    return PORTS.get(u.scheme) if u.port is None else u.port


def _host_dict(u):
    return {"username": u.username or None, "password": u.password, "host": u.host, "port": _port(u)}


def _query_params(u):
    r = []
    for x in (u.query or "").split("&"):
        if x:
            k, _, v = x.replace("+", " ").partition("=")
            r.append((unquote(k).decode("utf-8", "replace"), unquote(v).decode("utf-8", "replace")))
    return r


def _text_argument(name, x, optional=True):
    if x is None and optional or isinstance(x, str):
        return x
    raise TypeError(f"argument '{name}': '{type(x).__name__}' object is not an instance of 'str'")


def _port_argument(x):
    if x is None:
        return None
    try:
        n = index(x)
    except TypeError as e:
        text = str(e)
    else:
        if n < 0:
            raise OverflowError("argument 'port': can't convert negative int to unsigned")
        if n > 65535:
            raise OverflowError("argument 'port': out of range integral type conversion attempted")
        return n
    raise TypeError(f"argument 'port': {text}")


def _host_text(username, password, host, port):
    s = ""
    if password is not None:
        s = f"{username or ''}:{password}@"
    elif username is not None:
        s = username + "@"
    if host is not None:
        s += host
    return s if port is None else f"{s}:{port}"


def _end(s, path, query, fragment):
    if path is not None:
        s += "/" + path
    if query is not None:
        s += "?" + query
    if fragment is not None:
        s += "#" + fragment
    return s


def _made(validator, v):
    try:
        return validator.validate(v, State())
    except ValError as e:
        r = validation_error(validator.name, e.lines, 0, False, False)
    raise r


class Url:
    __slots__ = ("_url", "_empty", "__weakref__")
    __module__ = "pydantic_core._pydantic_core"

    def __new__(cls, url, *, preserve_empty_path=False):
        x = _made(SIMPLE[bool(preserve_empty_path)], url)
        r = object.__new__(cls)
        _set(r, "_url", x._url)
        _set(r, "_empty", x._empty)
        return r

    def __init_subclass__(cls, **k):
        super().__init_subclass__(**k)

    def __setattr__(self, name, value):
        if name in Url.__slots__ or type(self) is Url:
            raise AttributeError(f"'{type(self).__name__}' object has no attribute '{name}'")
        object.__setattr__(self, name, value)

    @property
    def scheme(self):
        return self._url.scheme

    @property
    def username(self):
        return self._url.username or None

    @property
    def password(self):
        return self._url.password

    @property
    def host(self):
        return self._url.host

    def unicode_host(self):
        u = self._url
        return _unicode_host(u.host) if _is_punycode(u) else u.host

    @property
    def port(self):
        return _port(self._url)

    @property
    def path(self):
        p = self._url.path
        return None if not p or p == "/" and self._empty else p

    @property
    def query(self):
        return self._url.query

    def query_params(self):
        return _query_params(self._url)

    @property
    def fragment(self):
        return self._url.fragment

    def unicode_string(self):
        return _unicode_url(Url.__str__(self), self._url)

    def __format__(self, spec):
        if spec:
            raise TypeError(f"unsupported format string passed to {type(self).__module__}.{type(self).__qualname__}.__format__")
        return str(self)

    def __str__(self):
        u = self._url
        return u.text("") if self._empty and u.path == "/" else u.text()

    def __repr__(self):
        return f"Url('{Url.__str__(self)}')"

    def __eq__(self, other):
        return Url.__str__(self) == Url.__str__(other) if isinstance(other, Url) else NotImplemented

    def __ne__(self, other):
        return Url.__str__(self) != Url.__str__(other) if isinstance(other, Url) else NotImplemented

    def __lt__(self, other):
        return Url.__str__(self) < Url.__str__(other) if isinstance(other, Url) else NotImplemented

    def __le__(self, other):
        return Url.__str__(self) <= Url.__str__(other) if isinstance(other, Url) else NotImplemented

    def __gt__(self, other):
        return Url.__str__(self) > Url.__str__(other) if isinstance(other, Url) else NotImplemented

    def __ge__(self, other):
        return Url.__str__(self) >= Url.__str__(other) if isinstance(other, Url) else NotImplemented

    def __hash__(self):
        return hash((self._url.text(), self._empty and self._url.path == "/"))

    def __bool__(self):
        return True

    def __deepcopy__(self, memo, /):
        return new_url(self._url, self._empty)

    def __getnewargs__(self):
        return (Url.__str__(self),)

    def __getstate__(self):
        return getattr(self, "__dict__", None) or None

    @classmethod
    def build(cls, *, scheme, host, username=None, password=None, port=None, path=None, query=None, fragment=None):
        _text_argument("scheme", scheme, False)
        _text_argument("host", host, False)
        _text_argument("username", username)
        _text_argument("password", password)
        port = _port_argument(port)
        _text_argument("path", path)
        _text_argument("query", query)
        _text_argument("fragment", fragment)
        return cls(_end(f"{scheme}://" + _host_text(username, password, host, port), path, query, fragment))


class MultiHostUrl:
    __slots__ = ("_ref", "_extra", "__weakref__")
    __module__ = "pydantic_core._pydantic_core"

    def __new__(cls, url, *, preserve_empty_path=False):
        x = _made(SIMPLE_MULTI[bool(preserve_empty_path)], url)
        r = object.__new__(cls)
        _set(r, "_ref", x._ref)
        _set(r, "_extra", x._extra)
        return r

    def __init_subclass__(cls, **k):
        super().__init_subclass__(**k)

    def __setattr__(self, name, value):
        if name in MultiHostUrl.__slots__ or type(self) is MultiHostUrl:
            raise AttributeError(f"'{type(self).__name__}' object has no attribute '{name}'")
        object.__setattr__(self, name, value)

    @property
    def scheme(self):
        return self._ref.scheme

    @property
    def path(self):
        return self._ref.path

    @property
    def query(self):
        return self._ref.query

    @property
    def fragment(self):
        return self._ref.fragment

    def query_params(self):
        return self._ref.query_params()

    def hosts(self):
        u = self._ref._url
        if self._extra is not None:
            return [_host_dict(x) for x in self._extra] + [_host_dict(u)]
        return [] if u.host is None else [_host_dict(u)]

    def _whole(self, s, show):
        if self._extra is None:
            return s
        special = self._ref.scheme in PORTS
        r = []
        for u in self._extra:
            x = show(u.text(), u)[len(u.scheme) + 3:]
            r.append((x[:-1] if special else x) + ",")
        n = len(self._ref.scheme) + 3
        return s[:n] + "".join(r) + s[n:]

    def unicode_string(self):
        return MultiHostUrl._whole(self, self._ref.unicode_string(), _unicode_url)

    def __format__(self, spec):
        if spec:
            raise TypeError(f"unsupported format string passed to {type(self).__module__}.{type(self).__qualname__}.__format__")
        return str(self)

    def __str__(self):
        return MultiHostUrl._whole(self, str(self._ref), _as_it_is)

    def __repr__(self):
        return f"MultiHostUrl('{MultiHostUrl.__str__(self)}')"

    def __eq__(self, other):
        return _shown(self) == _shown(other) if isinstance(other, MultiHostUrl) else NotImplemented

    def __ne__(self, other):
        return _shown(self) != _shown(other) if isinstance(other, MultiHostUrl) else NotImplemented

    def __lt__(self, other):
        return _shown(self) < _shown(other) if isinstance(other, MultiHostUrl) else NotImplemented

    def __le__(self, other):
        return _shown(self) <= _shown(other) if isinstance(other, MultiHostUrl) else NotImplemented

    def __gt__(self, other):
        return _shown(self) > _shown(other) if isinstance(other, MultiHostUrl) else NotImplemented

    def __ge__(self, other):
        return _shown(self) >= _shown(other) if isinstance(other, MultiHostUrl) else NotImplemented

    def __hash__(self):
        return hash((self._ref, None if self._extra is None else tuple([u.text() for u in self._extra])))

    def __bool__(self):
        return True

    def __deepcopy__(self, memo, /):
        return new_multi(self._ref, self._extra)

    def __getnewargs__(self):
        return (MultiHostUrl.__str__(self),)

    def __getstate__(self):
        return getattr(self, "__dict__", None) or None

    @classmethod
    def build(cls, *, scheme, hosts=None, path=None, query=None, fragment=None, host=None, username=None, password=None, port=None):
        _text_argument("scheme", scheme, False)
        if hosts is not None:
            hosts = [_host_parts(x) for x in hosts]
        _text_argument("path", path)
        _text_argument("query", query)
        _text_argument("fragment", fragment)
        _text_argument("host", host)
        _text_argument("username", username)
        _text_argument("password", password)
        port = _port_argument(port)
        if hosts is not None:
            if host is not None or username is not None or password is not None or port is not None:
                raise ValueError("expected one of `hosts` or singular values to be set.")
            for x in hosts:
                if x[1] is None and x[2] is None and x[3] is None:
                    raise ValueError("expected one of 'host', 'username', 'password' or 'port' to be set")
            s = ",".join([_host_text(*x) for x in hosts])
        elif host is not None:
            s = _host_text(username, password, host, port)
        else:
            raise ValueError("expected either `host` or `hosts` to be set")
        return cls(_end(f"{scheme}://" + s, path, query, fragment))


_set = object.__setattr__


def _shown(x):
    return MultiHostUrl.unicode_string(x)


def _as_it_is(s, u):
    return s


def _host_parts(d):
    if not isinstance(d, dict):
        raise TypeError(f"argument 'hosts': '{type(d).__name__}' object is not an instance of 'dict'")
    return (_text_argument("hosts", d.get("username")), _text_argument("hosts", d.get("password")), _text_argument("hosts", d.get("host")),
            _port_argument(d.get("port")))


def new_url(u, empty):
    r = object.__new__(Url)
    _set(r, "_url", u)
    _set(r, "_empty", empty)
    return r


def new_multi(ref, extra):
    r = object.__new__(MultiHostUrl)
    _set(r, "_ref", ref)
    _set(r, "_extra", extra)
    return r


class UrlValidator(Validator):
    __slots__ = ("strict", "max_length", "schemes", "expected", "host_required", "default_host", "default_port", "default_path", "name", "preserve")
    kind = "url"

    def __init__(self, schema, config, defs=None):
        allowed = schema.get("allowed_schemes")
        self.name = self.kind
        self.schemes = self.expected = None
        if allowed is not None:
            if not allowed:
                raise SchemaError("`allowed_schemes` should have length > 0")
            r = [repr(x) for x in allowed]
            self.schemes = frozenset(allowed)
            self.expected = one_of(r)
            self.name = f"{self.kind}[{','.join(r)}]"
        self.default_host = schema.get("default_host")
        self.check_host()
        self.strict = is_strict(schema, config)
        self.max_length = schema.get("max_length")
        self.host_required = bool(schema.get("host_required"))
        self.default_port = schema.get("default_port")
        self.default_path = schema.get("default_path")
        preserve = schema.get("preserve_empty_path")
        if preserve is None and config is not None:
            preserve = config.get("url_preserve_empty_path")
        self.preserve = bool(preserve)

    def check_host(self):
        pass

    def get_name(self):
        return self.name

    def check_length(self, s, v):
        if self.max_length is not None and len(s.encode("utf-8")) > self.max_length:
            raise bad("url_too_long", v, {"max_length": self.max_length})

    def read(self, v, strict, st):
        try:
            return v_str(v, strict, st)
        except ValError:
            pass
        raise bad("url_type", v)

    def validate(self, v, st):
        strict = self.strict if st.strict is None else st.strict
        if st.kind == 0 and isinstance(v, Url):
            self.check_length(Url.__str__(v), v)
            return self.checked(v, v._url, v, st)
        if st.kind == 0 and isinstance(v, MultiHostUrl):
            s = MultiHostUrl.__str__(v)
        else:
            s = self.read(v, strict, st)
        self.check_length(s, v)
        u = parse_url(s, v, strict)
        return self.checked(new_url(u, _empty_path(u, s, self.preserve)), u, v, st)

    def replaced(self, r, u):
        """The same with other parts."""
        return new_url(u, r._empty)

    def checked(self, r, u, v, st):
        if self.schemes is not None and u.scheme not in self.schemes:
            raise bad("url_scheme", v, {"expected_schemes": self.expected})
        old = u
        try:
            if u.host is None:
                if self.default_host is not None:
                    u = u.copy()
                    u.set_host(self.default_host)
                elif self.host_required:
                    raise ParseError(EMPTY_HOST)
            if self.default_port is not None and u.port is None:
                u = u.copy()
                u.set_port(self.default_port)
            if self.default_path is not None and (not u.path or u.path == "/"):
                u = u.copy()
                u.set_path(self.default_path)
        except ParseError as e:
            text = str(e)
        else:
            st.floor(0)
            return r if u is old else self.replaced(r, u)
        raise parsing(v, text)


class MultiHostUrlValidator(UrlValidator):
    __slots__ = ()
    kind = "multi-host-url"

    def check_host(self):
        if self.default_host is not None and "," in self.default_host:
            raise SchemaError("default_host cannot contain a comma, see pydantic-core#326")

    def validate(self, v, st):
        strict = self.strict if st.strict is None else st.strict
        if st.kind == 0 and isinstance(v, MultiHostUrl):
            self.check_length(MultiHostUrl.__str__(v), v)
            r = v
        elif st.kind == 0 and isinstance(v, Url):
            self.check_length(Url.__str__(v), v)
            r = new_multi(new_url(v._url, v._empty), None)
        else:
            s = self.read(v, strict, st)
            self.check_length(s, v)
            r = self.split(s, v, strict)
        return self.checked(r, r._ref._url, v, st)

    def replaced(self, r, u):
        return new_multi(new_url(u, r._ref._empty), r._extra)

    def split(self, s, v, strict):
        if not s:
            raise parsing(v, "input is empty")
        start = len(s) - len(s.lstrip(BLANKS))
        i = start
        while i < len(s) and s[i].lower() in SCHEME and s[i] < "\x80":
            i += 1
        if i == start or s[i:i + 1] != ":":
            raise parsing(v, RELATIVE)
        scheme = s[start:i].lower()
        i += 1
        while i < len(s) and s[i] in "/\\":
            i += 1
        hosts = s[i:i + _find(s[i:], "/?#\\" if scheme in PORTS else "/?#")].split(",")
        last = hosts.pop()
        if "" in hosts:
            raise parsing(v, EMPTY_HOST)
        x = s[:i] + s[i + sum(map(len, hosts)) + len(hosts):]
        u = parse_url(x, v, strict)
        ref = new_url(u, _empty_path(u, x, self.preserve))
        if not hosts:
            return new_multi(ref, None)
        if u.host is None:
            raise parsing(v, EMPTY_HOST)
        scheme = u.scheme if u.scheme in PORTS else "x"
        extra = [parse_url(f"{scheme}://{h}", v, strict) for h in hosts]
        for u in extra:
            if u.host is None:
                raise parsing(v, EMPTY_HOST)
        return new_multi(ref, extra)


SIMPLE = UrlValidator({}, None), UrlValidator({"preserve_empty_path": True}, None)
SIMPLE_MULTI = MultiHostUrlValidator({}, None), MultiHostUrlValidator({"preserve_empty_path": True}, None)

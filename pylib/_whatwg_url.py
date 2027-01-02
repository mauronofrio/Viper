"""The parser of URLs of the WHATWG, as Rust's url crate does it: for pydantic_core and frostwork."""
from _whatwg_idna import to_ascii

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
    """violation: the last break of the rules, kept only when strict. base: what a relative URL is relative to. encode: a text to the bytes that a query has of it."""
    __slots__ = ("strict", "setter", "violation", "text", "has_host", "base", "encode")

    def __init__(self, text, strict, setter=False, base=None, encode=None):
        self.base = base
        self.encode = encode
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
        base = self.base
        if not scheme or not scheme.isascii() or s[0] not in LETTERS or not SCHEME.issuperset(scheme):
            if base is None:
                raise ParseError(RELATIVE)
            if base.opaque() and s[:1] != "#":
                raise ParseError("relative URL with a cannot-be-a-base base")
            return self.relative(base, s)
        s = s[i + 1:]
        if base is not None and base.scheme == scheme and (scheme == "file" or scheme in PORTS and len(s) - len(s.lstrip("/\\")) < 2):
            return self.relative(base, s)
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
            n = find(s, "?#")
            self.check(s[:n], s[n:])
            u.path = quote(s[:n], CONTROLS)
            s = s[n:]
        return self.ending(u, s)

    def relative(self, base, s):
        u = base.copy()
        u.fragment = None
        special = u.scheme in PORTS
        file = u.scheme == "file"
        self.has_host = u.host is not None
        slashes = "/\\" if special else "/"
        if s[:1] == "#" or not s:
            return self.ending(u, s)
        u.query = None
        if s[0] != "?":
            u.dot = ""
            if s[0] in slashes:
                if s[1:2] and s[1] in slashes:
                    u = Parsed(u.scheme)
                    s = self.file(u, s) if file else self.after_slashes(u, s.lstrip(slashes) if special else s[2:], special)
                else:
                    keep = file and not _path_drive(s) and _path_drive(u.path) and u.path[2] == ":"      # the drive stays
                    u.path = u.path[:3] + "/" if keep else "/"
                    s = self.path(u, s[1:])
            elif file and _path_drive("/" + s):
                u.path = "/"
                s = self.path(u, s)
            else:
                u.path = u.path[:u.path.rfind("/") + 1] or ("/" if special or u.authority else "")
                s = self.path(u, s)
            if not u.authority and u.path[:2] == "//":
                u.dot = "/."
        return self.ending(u, s)

    def ending(self, u, s):
        """The query and the fragment."""
        scheme = u.scheme
        if s[:1] == "?":
            i = s.find("#")
            q = s[1:] if i < 0 else s[1:i]
            self.check(q, "" if i < 0 else "#")
            if self.encode is not None and scheme in PORTS and scheme[0] != "w" and not q.isascii():
                q = "".join(["%%%02X" % b if b >= 128 else chr(b) for b in self.encode(q)])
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
        end = find(s, "/?#\\" if special else "/?#")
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
        end = find(s, "/\\?#")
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
            n = find(s, ends)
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


def find(s, chars):
    """Where the first of the characters is, or the end."""
    r = len(s)
    for c in chars:
        i = s.find(c, 0, r)
        if i >= 0:
            r = i
    return r

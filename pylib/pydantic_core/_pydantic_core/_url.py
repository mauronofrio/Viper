"""Url and MultiHostUrl, and their validators."""
from operator import index

from _whatwg_idna import decode_label
from _whatwg_url import BLANKS, EMPTY_HOST, PORTS, RELATIVE, SCHEME, ParseError, Parser, find as _find, unquote

from ._build import is_strict, need, option
from ._errors import SchemaError, ValError, bad, validation_error
from ._input import State, v_str
from ._simple import Validator
from ._strings import one_of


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

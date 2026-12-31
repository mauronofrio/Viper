"""What Viper runs once on a machine to learn which parts of its runtime programs use most (build.trained_runtime). A little of everything, and as much of each thing."""
import argparse
import collections
import configparser
import contextvars
import copy
import csv
import dataclasses
import datetime
import email.message
import email.utils
import enum
import functools
import html
import html.parser
import http.cookies
import io
import itertools
import json
import logging
import re
import string
import textwrap
import threading
import urllib.parse
import weakref
import wsgiref.handlers
import wsgiref.headers
import wsgiref.util
from decimal import Decimal


# --- a small template engine and a small web application: many functions, each called a few times
class Markup(str):
    __slots__ = ()

    def __new__(cls, value=""):
        if hasattr(value, "__html__"):
            value = value.__html__()
        return super().__new__(cls, value)

    def __html__(self):
        return self

    def __add__(self, other):
        return self.__class__(super().__add__(escape(other))) if isinstance(other, str) or hasattr(other, "__html__") else NotImplemented

    def __mod__(self, args):
        return self.__class__(super().__mod__(tuple(escape(a) if isinstance(a, str) else a for a in args) if isinstance(args, tuple) else args))


def escape(s):
    if type(s) is Markup:
        return s
    if hasattr(s, "__html__"):
        return Markup(s.__html__())
    return Markup(html.escape(str(s)))


class cached_property:
    def __init__(self, func):
        self.func = func

    def __set_name__(self, owner, name):
        self.name = name

    def __get__(self, obj, cls=None):
        if obj is None:
            return self
        value = obj.__dict__[self.name] = self.func(obj)
        return value


class Lazy:
    """Passes everything on to what it makes when first asked."""
    def __init__(self, make):
        object.__setattr__(self, "_make", make)
        object.__setattr__(self, "_made", None)

    def _get(self):
        if self._made is None:
            object.__setattr__(self, "_made", self._make())
        return self._made

    def __getattr__(self, name):
        return getattr(self._get(), name)

    def __bool__(self):
        return bool(self._get())


class Missing(KeyError):
    def __str__(self):
        return "missing " + super().__str__()


class Context:
    def __init__(self, *dicts, **more):
        self.dicts = [dict(d) for d in dicts] + [more]

    def push(self, **values):
        self.dicts.append(values)
        return self

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.dicts.pop()

    def __getitem__(self, key):
        for d in reversed(self.dicts):
            if key in d:
                return d[key]
        raise Missing(key)

    def __setitem__(self, key, value):
        self.dicts[-1][key] = value

    def get(self, key, default=None):
        try:
            return self[key]
        except KeyError:
            return default


class Node:
    children = ()

    def __init__(self, *children):
        if children:
            self.children = children

    def render(self, context):
        return Markup("").join(str(c.annotated(context)) for c in self.children)

    def annotated(self, context):
        try:
            return self.render(context)
        except TypeError as e:
            e.node = self
            raise


class Text(Node):
    def __init__(self, text):
        super().__init__()
        self.text = text

    def render(self, context):
        return self.text


class Variable(Node):
    def __init__(self, path, filters=(), **options):
        super().__init__()
        self.path, self.filters, self.options = path.split("."), filters, options

    def resolve(self, context):
        value = context[self.path[0]]
        for name in self.path[1:]:
            try:
                value = value[name]
            except (TypeError, KeyError, IndexError):
                try:
                    value = getattr(value, name)
                except AttributeError:
                    return self.options.get("default", "")
            if callable(value):
                value = value()
        return value

    def render(self, context):
        value = self.resolve(context)
        for f, args in self.filters:
            value = f(value, *args)
        return escape(value if isinstance(value, str) else str(value))


class For(Node):
    def __init__(self, name, over, *body):
        super().__init__(*body)
        self.name, self.over = name, over

    def render(self, context):
        values = list(self.over.resolve(context))
        out, n = [], len(values)
        with context.push():
            for i, item in enumerate(values):
                context["loop"] = {"index": i + 1, "first": i == 0, "last": i == n - 1}
                context[self.name] = item
                for node in self.children:
                    out.append(node.annotated(context))
        return Markup("".join(out))


class If(Node):
    def __init__(self, test, *body):
        super().__init__(*body)
        self.test = test

    def render(self, context):
        return super().render(context) if self.test(context) else ""


def filter_(f=None, *, safe=False, name=None):
    def deco(f):
        @functools.wraps(f)
        def inner(*args, **kwargs):
            args = list(args)
            args[0] = str(args[0])
            r = f(*args, **kwargs)
            return Markup(r) if safe and all(isinstance(a, (str, int)) for a in args) else r
        FILTERS[name or f.__name__] = inner
        return inner
    return deco(f) if f else deco


FILTERS = {}


@filter_
def title(s):
    return s.title().replace("Of", "of")


@filter_(safe=True, name="cut")
def cut_(s, n, *, end="..."):
    return s if len(s) <= n else s[:n - len(end)].rstrip() + end


def money(value, places=2):
    return f"{Decimal(str(value)).quantize(Decimal(1).scaleb(-places)):,}"


@dataclasses.dataclass
class Item:
    id: int
    name: str
    price: float = 0.0
    tags: list = dataclasses.field(default_factory=list)

    @property
    def expensive(self):
        return self.price > 20

    def url(self):
        return "/items/" + str(self.id) + "?" + urllib.parse.urlencode({"name": self.name, "tag": self.tags}, doseq=True)


class Level(enum.IntEnum):
    LOW = 1
    HIGH = 2


class Headers:
    def __init__(self, items=()):
        self._list = []
        for k, v in items:
            self.add(k, v)

    def add(self, key, value, **options):
        if options:
            value = "; ".join([value, *(f"{k.replace('_', '-')}={v}" for k, v in options.items())])
        if "\n" in value or "\r" in value:
            raise ValueError("newline in a header")
        self._list.append((key, str(value)))

    def __getitem__(self, key):
        key = key.lower()
        for k, v in self._list:
            if k.lower() == key:
                return v
        raise KeyError(key)

    def get(self, key, default=None, type=None):
        try:
            v = self[key]
        except KeyError:
            return default
        if type is None:
            return v
        try:
            return type(v)
        except ValueError:
            return default

    def __iter__(self):
        return iter(self._list)

    def __contains__(self, key):
        return any(k.lower() == key.lower() for k, _ in self._list)


class Request:
    def __init__(self, environ):
        self.environ = environ
        self.method = environ.get("REQUEST_METHOD", "GET").upper()
        self.path = "/" + environ.get("PATH_INFO", "").lstrip("/")

    @cached_property
    def args(self):
        out = collections.defaultdict(list)
        for k, v in urllib.parse.parse_qsl(self.environ.get("QUERY_STRING", ""), keep_blank_values=True):
            out[k].append(v)
        return out

    @cached_property
    def headers(self):
        return Headers((k[5:].replace("_", "-").title(), v) for k, v in self.environ.items() if k.startswith("HTTP_"))


class Response:
    charset = "utf-8"

    def __init__(self, body="", status=200, headers=None, mimetype="text/html"):
        self.status, self.headers = status, Headers(headers.items() if headers else ())
        self.body = body.encode(self.charset) if isinstance(body, str) else bytes(body)
        self.headers.add("Content-Type", mimetype, charset=self.charset)
        self.headers.add("Content-Length", str(len(self.body)))

    def __call__(self, environ, start):
        start(f"{self.status} {'OK' if self.status == 200 else 'NOT FOUND'}", list(self.headers))
        return [self.body]


current = contextvars.ContextVar("request")


class App:
    def __init__(self):
        self.routes, self.before, self.lock = [], [], threading.RLock()

    def route(self, rule, **options):
        pattern = re.compile("^" + re.sub(r"<(?:(\w+):)?(\w+)>", lambda m: f"(?P<{m[2]}>{chr(92) + 'd+' if m[1] == 'int' else '[^/]+'})", rule) + "$")

        def deco(f):
            self.routes.append((pattern, f, options.get("methods", ("GET",))))
            return f
        return deco

    def dispatch(self, request):
        for pattern, f, methods in self.routes:
            m = pattern.match(request.path)
            if m and request.method in methods:
                return f(**{k: int(v) if v.isdigit() else v for k, v in m.groupdict().items()})
        raise LookupError(request.path)

    def __call__(self, environ, start):
        request = Request(environ)
        token = current.set(request)
        try:
            with self.lock:
                for f in self.before:
                    f(request)
            try:
                rv = self.dispatch(request)
            except LookupError as e:
                rv = f"<p>{escape(e)}</p>", 404
            status, headers = 200, None
            if isinstance(rv, tuple):
                rv, status, *rest = rv
                headers = rest[0] if rest else None
            if isinstance(rv, dict):
                rv = Response(json.dumps(rv, sort_keys=True, separators=(",", ":")), status, headers, "application/json")
            elif not isinstance(rv, Response):
                rv = Response(rv, status, headers)
            return rv(environ, start)
        finally:
            current.reset(token)


app = App()
request = Lazy(lambda: current.get())
STORE = {i: Item(i, f"item <{i}> of {'many' if i % 3 else 'few'}", i * 3.75, ["a & b", "c"][:i % 3]) for i in range(1, 31)}
PAGE = Node(
    Text("<html><title>"), Variable("title", [(FILTERS["title"], ())]), Text("</title><ul>"),
    For("item", Variable("items"),
        Text("<li>"), Variable("loop.index"), Text(' <a href="'), Variable("item.url"), Text('">'), Variable("item.name", [(FILTERS["cut"], (12,))]), Text("</a> "),
        Variable("item.price", [(money, (2,))]), If(lambda c: c["item"].expensive and not c["loop"]["last"], Text(" <b>"), Variable("item.missing", default="new"), Text("</b>")), Text("</li>\n")),
    Text("</ul>"), Variable("user.name", default="nobody"), Text("</html>"))


@app.before.append
def check(r):
    r.level = Level.HIGH if r.headers.get("X-Level", type=int) == 2 else Level.LOW


@app.route("/page")
def page():
    r = current.get()
    return PAGE.render(Context({"title": "list of things", "user": {"name": r.args["user"][0]} if "user" in r.args else {}}, items=[x for x in STORE.values() if x.id <= 12]))


@app.route("/json/<int:n>")
def data(n):
    picked = sorted((x for x in STORE.values() if x.id <= n), key=lambda x: (-x.price, x.name))
    return {"items": [dataclasses.asdict(x) for x in picked], "level": current.get().level, "q": current.get().args.get("q", [None])[0], "total": sum(x.price for x in picked)}, 200, {"X-Count": str(len(picked))}


def web(times):
    total = 0
    for i in range(times):
        for path, query in (("/page", "user=J%C3%B6rg+%26+co"), ("/json/10", "q=a%20b&x="), ("/nothing/here", "")):
            seen = []
            environ = {"REQUEST_METHOD": "GET", "PATH_INFO": path, "QUERY_STRING": query, "SERVER_NAME": "localhost", "HTTP_HOST": "localhost:80", "HTTP_X_LEVEL": str(i % 3), "HTTP_ACCEPT": "*/*", "wsgi.input": io.BytesIO()}
            body = b"".join(app(environ, lambda status, headers: seen.append((status, dict(headers)))))
            if path.startswith("/json"):
                body = json.loads(body)["items"]
            total += len(body) + int(seen[0][0].split()[0])
    return total


# --- modules written in Python: long ways through many functions, as in most programs
class Handler(wsgiref.handlers.SimpleHandler):
    def log_exception(self, exc_info):
        raise exc_info[1]


class Links(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.found, self.words = [], 0

    def handle_starttag(self, tag, attrs):
        self.found += [v for k, v in attrs if k == "href"]

    def handle_data(self, data):
        self.words += len(data.split())


class Local:
    """Attributes that belong to a context, and what stands for one of them."""
    def __init__(self):
        object.__setattr__(self, "_store", contextvars.ContextVar("store"))

    def __getattr__(self, name):
        try:
            return self._store.get({})[name]
        except KeyError:
            raise AttributeError(f"{type(self).__name__!r} object has no attribute {name!r}") from None

    def __setattr__(self, name, value):
        self._store.set({**self._store.get({}), name: value})


class Signal:
    def __init__(self):
        self.receivers = []

    def connect(self, f, sender=None):
        self.receivers.append(((id(f), id(sender)), weakref.ref(f)))

    def send(self, sender, **named):
        return [(f, f(sender=sender, signal=self, **named)) for (_, who), r in self.receivers if who in (id(None), id(sender)) and (f := r()) is not None]


class Field:
    def __init__(self, default=None, *, null=False):
        self.default, self.null = default, null

    def __set_name__(self, owner, name):
        self.name = name
        owner.__dict__.get("fields", []).append(self)

    def __get__(self, obj, cls=None):
        return self if obj is None else obj.__dict__.get(self.name, self.default)

    def __set__(self, obj, value):
        if value is None and not self.null:
            raise ValueError(f"{self.name} may not be empty")
        obj.__dict__[self.name] = value


class ModelType(type):
    def __new__(mcs, name, bases, ns, **options):
        ns.setdefault("fields", [])
        cls = super().__new__(mcs, name, bases, ns)
        cls.options = options
        return cls


class Model(metaclass=ModelType):
    def __init__(self, *args, **kwargs):
        made.send(type(self), args=args)
        for f, v in zip(self.fields, args):
            setattr(self, f.name, v)
        for k, v in kwargs.items():
            if not hasattr(type(self), k):
                raise TypeError(f"unknown field {k}")
            setattr(self, k, v)
        super().__init__()

    def __repr__(self):
        return f"<{type(self).__name__}: {self}>"

    def __str__(self):
        return ", ".join(f"{f.name}={getattr(self, f.name)}" for f in self.fields)


class Book(Model, table="books"):
    title = Field("")
    price = Field(1.5)
    year = Field(null=True)


class Query:
    """Every method gives a copy with something more."""
    def __init__(self, model):
        self.model, self.where, self.order, self.limit = model, [], (), None

    def _clone(self):
        c = copy.copy(self)
        c.where = self.where[:]
        return c

    def filter(self, **conditions):
        c = self._clone()
        for k, v in conditions.items():
            name, _, op = k.partition("__")
            c.where.append((name, {"": "=", "gt": ">", "in": "IN"}[op], v))
        return c

    def order_by(self, *names):
        c = self._clone()
        c.order = names
        return c

    def __getitem__(self, k):
        c = self._clone()
        c.limit = k.stop
        return c

    def sql(self):
        out, params = [f'SELECT {", ".join(chr(34) + f.name + chr(34) for f in self.model.fields)} FROM "{self.model.options["table"]}"'], []
        if self.where:
            parts = []
            for name, op, v in self.where:
                if op == "IN":
                    parts.append('"%s" IN (%s)' % (name, ", ".join(["?"] * len(v))))
                    params.extend(v)
                else:
                    parts.append(f'"{name}" {op} ?')
                    params.append(v)
            out.append("WHERE " + " AND ".join(parts))
        if self.order:
            out.append("ORDER BY " + ", ".join(f'"{n.lstrip("-")}" {"DESC" if n.startswith("-") else "ASC"}' for n in self.order))
        if self.limit is not None:
            out.append(f"LIMIT {self.limit:d}")
        return " ".join(out), tuple(params)


made, local, log = Signal(), Local(), logging.getLogger("train")


def seen(sender, signal, args=(), **named):
    log.debug("made %s with %d values", sender.__name__, len(args))


made.connect(seen)


def models(times):
    total = 0
    for i in range(times):
        q = Query(Book).filter(price__gt=i, title="x").filter(year__in=[1, 2, i]).order_by("-price", "title")[:i % 9 + 1]
        text, params = q.sql()
        total += len(text) + len(params)
        local.user = i
        for b in [Book(f"t{k}", k / 4, year=1990 + k) for k in range(5)]:
            total += len(repr(b)) + int(b.price) + local.user + len(getattr(local, "nobody", "none"))
        for bad in ({"titel": 1}, {"title": None}):
            try:
                Book(**bad)
            except (TypeError, ValueError) as e:
                total += len(str(e))
    return total


def library(times):
    total, out = 0, io.StringIO()
    handler = logging.StreamHandler(out)
    handler.setFormatter(logging.Formatter("%(levelname)s:%(name)s:%(message)s"))
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    log.propagate = False
    options = argparse.ArgumentParser(prog="train")
    options.add_argument("files", nargs="*")
    options.add_argument("-n", "--number", type=int, default=3, help="how many")
    options.add_argument("--name", choices=("a", "b"))
    for i in range(times):
        environ = {"PATH_INFO": "/page", "QUERY_STRING": "user=x", "HTTP_COOKIE": f"session=abc{i}; theme=\"dark one\""}
        wsgiref.util.setup_testing_defaults(environ)
        body = io.BytesIO()
        h = Handler(io.BytesIO(), body, io.StringIO(), environ, multithread=False)
        h.run(app)
        head, _, page = body.getvalue().partition(b"\r\n\r\n")
        parser = Links()
        parser.feed(page.decode())
        cookies = http.cookies.SimpleCookie(environ["HTTP_COOKIE"])
        cookies["theme"]["max-age"] = 60
        url = urllib.parse.urljoin(wsgiref.util.request_uri(environ), parser.found[i % 3])
        parts = urllib.parse.urlsplit(url)
        total += len(head) + parser.words + len(cookies.output()) + len(parts.hostname) + (parts.port or 80) + len(urllib.parse.urlunsplit(parts._replace(fragment="caf\u00e9"))) + len(urllib.parse.quote(url + "\u00e9 "))
        total += len(urllib.parse.parse_qs(parts.query)) + len(urllib.parse.unquote(parts.query))
        message = email.message.Message()
        message["Subject"], message["Date"] = f"number {i}", email.utils.formatdate(86400 * i, usegmt=True)
        message.add_header("Content-Disposition", "attachment", filename="a b.txt")
        message.set_payload("text\n")
        total += len(message.as_string()) + len(message.get_params(header="content-disposition")) + email.utils.parsedate_to_datetime(message["Date"]).day
        headers = wsgiref.headers.Headers([("A", "1")])
        headers.add_header("X-Thing", "v", size=str(i))
        headers["A"] = "2"
        total += len(bytes(headers)) + len(headers.get_all("x-thing"))
        log.info("request %d of %s", i, url)
        a = options.parse_args(["one", "two", f"--number={i}", "--name", "ab"[i % 2]])
        config = configparser.ConfigParser()
        config.read_string(f"[main]\nsize = {i}\nbig = %(size)s0\n[other]\non = yes\n")
        total += a.number + len(a.files) + config.getint("main", "big") + config.getboolean("other", "on")
        rows = list(csv.DictReader(io.StringIO("a,b\n1,\"x, y\"\n2,z\n")))
        w = io.StringIO()
        csv.writer(w).writerows([list(r.values()) for r in rows])
        total += len(w.getvalue()) + len(textwrap.fill("some words of a text that is too long for a line " * 2, 40)) + len(string.Template("$who has ${n}").substitute(who="x", n=i)) + len(copy.deepcopy({"a": [1, {"b": (2, i)}]}))
    return total + len(out.getvalue())


# --- the language itself
class Shape:
    count = 0

    def __init__(self, w, h):
        self.w, self.h = w, h
        Shape.count += 1

    def area(self):
        return self.w * self.h

    def __lt__(self, other):
        return self.area() < other.area()

    def __eq__(self, other):
        return isinstance(other, Shape) and (self.w, self.h) == (other.w, other.h)

    def __hash__(self):
        return hash((self.w, self.h))

    def __repr__(self):
        return f"{type(self).__name__}({self.w!r}, {self.h!r})"


class Square(Shape):
    __slots__ = ("_name",)

    def __init__(self, w):
        super().__init__(w, w)
        self._name = "square"

    @property
    def name(self):
        return self._name

    @name.setter
    def name(self, v):
        self._name = v

    @classmethod
    def of(cls, xs):
        return [cls(x) for x in xs]

    @staticmethod
    def big(s, limit=5):
        return s.w > limit


def objects(times):
    total = 0
    for i in range(times):
        shapes = [Shape(i % 7, 3), *Square.of(range(8))]
        shapes.sort()
        shapes[0].name = "x"
        total += len({*shapes}) + len(repr(shapes)) + sum(s.area() for s in shapes if not Square.big(s, limit=6)) + max(shapes).w
        d = {s: k for k, s in enumerate(shapes)}
        total += d[Shape(2, 2)] + (Shape(9, 9) in d)
    return total


def numbers(times):
    total, big = 0, 1
    for i in range(times):
        x = i * 1.5
        total += i % 7 + (i // 3 ^ 5) + (i << 2 & 0xFF)
        if x > 10 and not i % 5:
            total -= int(x / 3) + round(x, 1).is_integer()
        elif i % 11 == 0:
            big = big * 31 % (1 << 90)
            total += big % 1000 + len(str(big))
        total += divmod(i, 9)[1] + abs(-i) + min(i, 5) + pow(i, 3, 17)
    grid = [[r * c % 10 for c in range(12)] for r in range(12)]
    for r in range(1, 11):
        for c in range(1, 11):
            grid[r][c] = (grid[r - 1][c] + grid[r + 1][c] + grid[r][c - 1] + grid[r][c + 1]) % 97
    return total + sum(map(sum, grid))


def text(times):
    total = 0
    for i in range(times):
        line = f"  key{i % 10} = value {i:>5d}; caf\u00e9 {i / 7:.3f}, x-{i:x}  "
        k, _, v = line.strip().partition(" = ")
        words = v.replace(";", " ").replace(",", " ").split()
        total += len(words) + line.count("e") + line.find("caf") + (k.startswith("key") and k.endswith("1")) + len(" ".join(w.upper() for w in words))
        total += sum(ord(c) for c in k) + len("%s:%5.2f|%-4d" % (k, i / 3, i)) + len("{} {name!r:>10}".format(i, name=k)) + (words[0] == "value") + len(line.encode()) + len(line.encode().decode("utf-8"))
        m = re.search(r"(\w+)\s+([\d.]+),\s*x-(?P<hex>[0-9a-f]+)", line)
        total += int(m["hex"], 16) + len(re.split(r"[;,=]", line)) + len(re.sub(r"\d", "#", line)) + len(re.findall(r"[a-z]+", line))
        total += int(str(i)) + int(float(str(i / 4))) + line.isascii() + k.isalnum() + len(line[2:-2:2]) + len(line.splitlines())
    return total


def containers(times):
    total = 0
    for i in range(times):
        a = [(j * 7919 + i) % 101 for j in range(20)]
        b = sorted(set(a), reverse=True)
        d = {str(x): x for x in a}
        d.update(zip("abc", b))
        d["z"] = d.pop("a") + len(d)
        q = collections.deque(a, maxlen=10)
        q.append(1)
        q.popleft()
        c = collections.Counter(x % 5 for x in a)
        total += len(d) + sum(d.values()) + c.most_common(1)[0][1] + q[0] + a.index(a[3]) + (b[0] in a) + len(a[3:9]) + a.pop() + d.get("nothing", 1) + d.setdefault("s", 2)
        a.insert(2, 5), a.extend(b[:3]), a.reverse(), a.remove(5)
        first, *rest, last = a
        total += first + last + len(rest) + sum(x * y for x, y in zip(a, b)) + len(list(itertools.chain(a, b))) + any(x > 100 for x in a) + all(a)
        for k, v in d.items():
            total += v if k > "5" else 0
        for x in filter(None, map(lambda x: x - 50, a)):
            total += x > 0
        total += len([*itertools.islice(itertools.count(), 3, 6)]) + len(set(a) & set(b) | {1}) - len(tuple(reversed(a))) + (1, 2, i) .__len__()
    return total


def numbered(xs):
    n = 0
    for x in xs:
        n += 1
        got = yield n, x
        if got:
            n += got


def tree(n):
    if n:
        yield from tree(n - 1)
        yield n
        yield from tree(n - 1)


def counter():
    n = 0

    def step(by=1, *more, **named):
        nonlocal n
        n += by + len(more) + len(named)
        return n
    return step


@functools.lru_cache(maxsize=64)
def fib(n):
    return n if n < 2 else fib(n - 1) + fib(n - 2)


def calls(times):
    total = 0
    for i in range(times):
        step = counter()
        step()
        step(2)
        step(1, 2, 3)
        step(by=4)
        step(*(1, 2), **{"x": 1})
        total += step() + fib(i % 70) % 1000 + sum(n for n, _ in numbered("abcde")) + sum(tree(4)) + functools.reduce(lambda a, b: a ^ b, range(9)) + functools.partial(max, 3)(i % 5)
        for bad in ("x", None, "7"):
            try:
                total += int(bad)
            except ValueError as e:
                total += len(e.args)
            except (TypeError, KeyError):
                total += 1
            else:
                total += 2
            finally:
                total += 1
        try:
            {}[i]
        except LookupError:
            pass
        total += getattr(step, "nothing", 3) + isinstance(step, (int, str)) + (datetime.date(2024, 1, 1) + datetime.timedelta(days=i)).day + len(json.dumps([i, {"a": None, "b": [1.5, True, "\u00e9\n"]}]))
    return total


if __name__ == "__main__":
    for part, times in ((web, 60), (library, 40), (models, 150), (objects, 400), (numbers, 12000), (text, 500), (containers, 500), (calls, 400)):
        print(part.__name__, part(times))

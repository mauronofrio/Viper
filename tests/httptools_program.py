"""httptools: parsers of requests, answers and addresses; compared with CPython by test_packages.py."""
import asyncio
import gc
import weakref

import httptools
from httptools.parser import errors


class Log:
    def __init__(self, fail=None):
        self.seen, self.fail = [], fail

    def note(self, name, *a):
        self.seen.append((name, *a))
        if name == self.fail:
            raise ValueError("from " + name)

    def on_message_begin(self): self.note("begin")
    def on_url(self, url): self.note("url", url)
    def on_status(self, s): self.note("status", s)
    def on_header(self, k, v): self.note("header", k, v)
    def on_headers_complete(self): self.note("headers")
    def on_body(self, b): self.note("body", b)
    def on_message_complete(self): self.note("complete")
    def on_chunk_header(self): self.note("chunk")
    def on_chunk_complete(self): self.note("chunk end")


GET = b"GET /a/b?c=%20d#e HTTP/1.1\r\nHost: example.org\r\nAccept: */*\r\nX-Empty:\r\n\r\n"
CHUNKED = b"POST /up HTTP/1.1\r\nHost: h\r\nTransfer-Encoding: chunked\r\n\r\n5\r\nhello\r\n6;x=1\r\n world\r\n0\r\nVary: *\r\n\r\n"
UPGRADE = b"GET /ws HTTP/1.1\r\nHost: h\r\nConnection: Upgrade\r\nUpgrade: websocket\r\n\r\nafter that"
ANSWER = b"HTTP/1.1 404 Not Found\r\nContent-Length: 3\r\nConnection: close\r\n\r\nabc"


def feed(kind, *parts, fail=None, **lenient):
    log = Log(fail)
    p = kind(log)
    if lenient:
        p.set_dangerous_leniencies(**lenient)
    try:
        for x in parts:
            p.feed_data(x)
    except Exception as e:
        print(type(e).__name__, e, "|", repr(e.__context__), "|", e.args)
    for x in log.seen:
        print("  ", *x)
    print(p.get_http_version(), p.should_keep_alive(), p.should_upgrade(), p.get_method() if kind is httptools.HttpRequestParser else p.get_status_code())


Q, R = httptools.HttpRequestParser, httptools.HttpResponseParser
for data in (GET, CHUNKED, UPGRADE, GET + GET, b"HEAD / HTTP/1.0\r\n\r\n"):
    feed(Q, data)
feed(Q, *[GET[i:i + 1] for i in range(len(GET))])
feed(Q, *[CHUNKED[i:i + 7] for i in range(0, len(CHUNKED), 7)])
feed(Q, bytearray(GET))
feed(Q, memoryview(b"xx" + GET)[2:])
feed(R, ANSWER)
feed(R, ANSWER[:30], ANSWER[30:])
for bad in (b"NOPE / HTTP/1.1\r\n\r\n", b"GET / HTTP/9.x\r\n\r\n", b"GET /\x01 HTTP/1.1\r\n\r\n", b"GET / HTTP/1.1\r\nA B: c\r\n\r\n", b"\x16\x03\x01", b"POST / HTTP/1.1\r\nContent-Length: 1\r\nContent-Length: 2\r\n\r\n",
            b"POST / HTTP/1.1\r\nContent-Length: 1\r\nTransfer-Encoding: chunked\r\n\r\n", b"POST / HTTP/1.1\r\nTransfer-Encoding: chunked\r\n\r\nzz\r\n"):
    feed(Q, bad)
feed(R, b"HTTP/1.1 9999 X\r\n\r\n")
feed(R, b"HTTP/1.1 abc X\r\n\r\n")
for name in ("begin", "url", "header", "headers", "body", "complete", "chunk", "chunk end"):
    feed(Q, CHUNKED, fail=name)
feed(R, ANSWER, fail="status")
feed(Q, b"GET / HTTP/1.1\r\nA: b\x01c\r\n\r\n", lenient_headers=True)
feed(Q, b"GET / HTTP/1.1\nA: b\n\n", lenient_optional_cr_before_lf=True, lenient_headers=None)


class Few:
    pass


p = Q(Few())
p.feed_data(CHUNKED)
print(p.get_method(), p.get_http_version())
for wrong in (lambda: Q(), lambda: p.feed_data("text"), lambda: p.feed_data(None), lambda: p.get_status_code(), lambda: Q(1, 2)):
    try:
        print(wrong())
    except (TypeError, AttributeError) as e:
        print(type(e).__name__)


class Mine(Q):
    def on_url(self, url): print("mine", url)
    def __init__(self): super().__init__(self)


Mine().feed_data(GET)


class Server:                       # each has the other, as in uvicorn
    def __init__(self): self.parser = Q(self)
    def on_url(self, url): self.url = url


servers = [Server() for _ in range(5)]
for s in servers:
    s.parser.feed_data(GET)
refs = [weakref.ref(s) for s in servers]
print([s.url for s in servers][-1])
del servers, s
gc.collect()
print([r() for r in refs])

for u in (b"http://user:pw@example.org:8080/a/b?c=d#e", b"/only/path?x", b"/p#f", b"example.org:443", b"http://[::1]:90/", b"*", b"https://h", b"http://h?q", b"", b"http://", b"no space", b"http://h:99999/", b"/" + b"x" * 70000, bytearray(b"/z"), "text"):
    try:
        x = httptools.parse_url(u)
        print(x)
        print(x.schema, x.host, x.port, x.path, x.query, x.fragment, x.userinfo)
    except (httptools.HttpParserInvalidURLError, TypeError) as e:
        print(type(e).__name__, str(e)[:80])
x = httptools.parse_url(b"/a")
try:
    x.path = b"other"
except AttributeError as e:
    print(e)
print(sorted(httptools.__all__), httptools.__version__, issubclass(errors.HttpParserInvalidURLError, httptools.HttpParserError))


class Echo(asyncio.Protocol):
    def connection_made(self, t): self.t, self.parser = t, Q(self)
    def data_received(self, data): self.parser.feed_data(data)
    def on_url(self, url): self.url = url
    def on_message_complete(self): self.t.write(b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\n\r\n%s" % (len(self.url), self.url))


async def main():
    server = await asyncio.get_running_loop().create_server(Echo, "127.0.0.1", 0)
    r, w = await asyncio.open_connection(*server.sockets[0].getsockname())
    w.write(GET * 3)
    print(await r.readuntil(b"#e"), await r.readuntil(b"#e"))
    w.close()
    server.close()

asyncio.run(main())

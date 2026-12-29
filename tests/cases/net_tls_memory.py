# TLS without sockets: ssl.MemoryBIO, SSLContext.wrap_bio, and what asyncio builds on them.
import asyncio
import os
import ssl

b = ssl.MemoryBIO()
print(b.pending, b.eof, b.read(), b.write(b"hello"), b.write(bytearray(b" you")), b.pending, b.read(3), b.read(0), b.read(-1), b.eof)
print(b.write(memoryview(b"abc")), b.write_eof(), b.eof, b.read(), b.eof, b.read())
for bad in ("text", None, 5):
    try:
        ssl.MemoryBIO().write(bad)
    except TypeError as e:
        print("TypeError", e)
try:
    b.write(b"x")
except ssl.SSLError as e:
    print("SSLError", e.args[0] if len(e.args) == 1 else e.args[-1])

cert = os.environ["VIPER_CERT"]
server_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
server_ctx.load_cert_chain(cert, os.path.join(os.path.dirname(cert), "key.pem"))
client_ctx = ssl.create_default_context(cafile=cert)
c_in, c_out, s_in, s_out = (ssl.MemoryBIO() for _ in range(4))
client = client_ctx.wrap_bio(c_in, c_out, server_hostname="localhost")
server = server_ctx.wrap_bio(s_in, s_out, server_side=True)
print(type(client).__name__, client.server_side, server.server_side, client.server_hostname, client.version(), client.context is client_ctx)
for f in (client.read, client.getpeercert):
    try:
        f()
    except (ssl.SSLError, ValueError) as e:
        print(type(e).__name__)


def step(f):
    try:
        return f() or "done"
    except ssl.SSLWantReadError as e:
        return "want read", e.errno


def move():
    s_in.write(c_out.read())
    c_in.write(s_out.read())


for _ in range(4):
    print(step(client.do_handshake), step(server.do_handshake))
    move()
print(client.version() == server.version(), client.cipher()[0] == server.cipher()[0], client.getpeercert()["subjectAltName"], server.getpeercert())
print(step(server.read), client.write(b"question"))
move()
print(server.read(3), server.pending(), server.read(), server.write(b"a" * 40000))
move()
data = b""
while len(data) < 40000:
    data += client.read(100000)
print(len(data), set(data))
buf = bytearray(10)
server.write(b"12345")
move()
print(client.read(10, buf), buf)
print(step(client.unwrap))
move()
try:
    print(server.read())
except ssl.SSLZeroReturnError as e:
    print("closed", e.errno)
print(step(server.unwrap))
move()
print(step(client.unwrap))
other = client_ctx.wrap_bio(ssl.MemoryBIO(), ssl.MemoryBIO(), server_hostname="localhost")
step(other.do_handshake)

# the other end goes away
x_in = ssl.MemoryBIO()
x = client_ctx.wrap_bio(x_in, ssl.MemoryBIO(), server_hostname="localhost")
print(step(x.do_handshake), x_in.write_eof())
try:
    x.do_handshake()
except ssl.SSLError as e:
    print(type(e).__name__)
try:
    client_ctx.wrap_bio(1, 2, server_hostname="localhost")
except TypeError:
    print("TypeError")


async def serve(reader, writer):
    while line := await reader.readline():
        writer.write(line.upper())
        await writer.drain()
    writer.close()


async def main():
    s = await asyncio.start_server(serve, "127.0.0.1", 0, ssl=server_ctx)
    port = s.sockets[0].getsockname()[1]

    async def ask(n):
        r, w = await asyncio.open_connection("127.0.0.1", port, ssl=client_ctx, server_hostname="localhost")
        w.write(b"line %d\n" % n)
        a = await r.readline()
        w.write(b"x" * 60000 + b"\n")
        big = await r.readline()
        info = w.get_extra_info("ssl_object").version().startswith("TLS"), w.get_extra_info("peername")[0]
        w.close()
        await w.wait_closed()
        return a, len(big), info
    print(await asyncio.gather(*(ask(i) for i in range(5))))
    try:
        await asyncio.open_connection("127.0.0.1", port, ssl=client_ctx, server_hostname="wrong.example")
    except ssl.SSLCertVerificationError as e:
        print(e.reason, e.verify_code)

    # from clear text to TLS on the same connection
    async def upgrade(reader, writer):
        writer.write(b"go\n")
        await reader.readline()
        writer.write(b"ready\n")
        await writer.start_tls(server_ctx)
        writer.write(b"secret " + await reader.readline())
        await writer.drain()
        writer.close()
    t = await asyncio.start_server(upgrade, "127.0.0.1", 0)
    r, w = await asyncio.open_connection("127.0.0.1", t.sockets[0].getsockname()[1])
    print(await r.readline())
    w.write(b"now\n")
    print(await r.readline())
    await w.start_tls(client_ctx, server_hostname="localhost")
    w.write(b"hidden\n")
    print(await asyncio.wait_for(r.readline(), 10))
    w.close()
    s.close()
    t.close()

asyncio.run(asyncio.wait_for(main(), 40))

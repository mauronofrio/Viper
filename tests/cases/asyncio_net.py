import asyncio, sys
async def handle(r, w):
    while line := await r.readline(): w.write(line.upper()); await w.drain()
    w.close(); await w.wait_closed()
class Echo(asyncio.Protocol):
    def connection_made(self, t): self.t = t
    def data_received(self, d): self.t.write(b"<" + d + b">"); self.t.close()
class Udp(asyncio.DatagramProtocol):
    def connection_made(self, t): self.t = t
    def datagram_received(self, d, a): self.t.sendto(d[::-1], a)
class UdpC(asyncio.DatagramProtocol):
    def __init__(self, f): self.f = f
    def connection_made(self, t): t.sendto(b"abc")
    def datagram_received(self, d, a): self.f.set_result(d)
async def client(port, n):
    r, w = await asyncio.open_connection("127.0.0.1", port)
    for i in range(3): w.write(f"c{n} l{i}\n".encode()); await w.drain(); assert await r.readline() == f"C{n} L{i}\n".encode()
    big = b"x" * 300000 + b"\n"; w.write(big); assert await r.readexactly(len(big)) == big.upper()
    w.write_eof(); rest = await r.read(); w.close(); await w.wait_closed(); return n, rest
async def main():
    s = await asyncio.start_server(handle, "127.0.0.1", 0, limit=2**20); port = s.sockets[0].getsockname()[1]
    async with s: print(await asyncio.gather(*(client(port, i) for i in range(5))))
    loop = asyncio.get_running_loop(); s = await loop.create_server(Echo, "127.0.0.1", 0)
    r, w = await asyncio.open_connection(*s.sockets[0].getsockname()); w.write(b"hi"); print(await r.read()); w.close(); s.close(); await s.wait_closed()
    t, _ = await loop.create_datagram_endpoint(Udp, local_addr=("127.0.0.1", 0)); f = loop.create_future()
    c, _ = await loop.create_datagram_endpoint(lambda: UdpC(f), remote_addr=t.get_extra_info("sockname")); print(await f); t.close(); c.close()
    try: await asyncio.open_connection("127.0.0.1", port)
    except ConnectionRefusedError as e: print(type(e).__name__)
    r, w = await asyncio.open_connection("127.0.0.1", (await asyncio.start_server(handle, "127.0.0.1", 0)).sockets[0].getsockname()[1]); w.write(b"part"); w.write_eof()
    try: await r.readexactly(10)
    except asyncio.IncompleteReadError as e: print(e.partial, e.expected)
    w.close()
    p = await asyncio.create_subprocess_exec(*(ME + ["child"]), stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    out, err = await p.communicate(b"input data"); print(out.split(), err.split(), p.returncode)
    p = await asyncio.create_subprocess_shell("echo shell", stdout=asyncio.subprocess.PIPE); print(await p.stdout.readline() != b"", await p.wait())
    p = await asyncio.create_subprocess_exec(*(ME + ["sleep"])); p.kill(); print(await p.wait() != 0)
ME = [sys.executable] + ([__file__] if "python" in sys.executable.lower() else [])
if sys.argv[1:] == ["child"]: print("got", sys.stdin.read()); print("err", file=sys.stderr); sys.exit(4)
elif sys.argv[1:] == ["sleep"]: import time; time.sleep(30)
else: asyncio.run(main())

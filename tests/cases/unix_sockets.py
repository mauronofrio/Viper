# Unix sockets, poll and epoll; on Windows there is nothing to do
import sys, os, socket, select, selectors, asyncio, tempfile, threading, array
if sys.platform != "win32":
    def t(n, f):
        try: print(n, f())
        except BaseException as e: print(n, type(e).__name__, e)
    d = tempfile.mkdtemp(); p = os.path.join(d, "s"); s = socket.socket(socket.AF_UNIX); s.bind(p); s.listen(); print(s.family.name, s.getsockname() == p, os.path.exists(p))
    def serve():
        c, a = s.accept(); print("from", repr(a)); c.sendall(c.recv(10).upper()); c.close()
    th = threading.Thread(target=serve); th.start(); c = socket.socket(socket.AF_UNIX); c.settimeout(5); c.connect(p); c.sendall(b"ciao"); print(c.recv(10), c.getpeername() == p, repr(c.getsockname()), c.recv(5)); th.join(); c.close(); s.close()
    t("again", lambda: socket.socket(socket.AF_UNIX).connect(p)); t("long", lambda: socket.socket(socket.AF_UNIX).bind("x" * 200)); t("kind", lambda: socket.socket(socket.AF_UNIX).bind(("a", 1)))
    a, b = socket.socketpair(); print(a.family.name, a.type.name, repr(a.getsockname())); a.sendall(b"xy"); print(b.recv(5)); print(socket.CMSG_LEN(4) >= 16, socket.CMSG_SPACE(4) >= 20)
    r, w = os.pipe(); print(socket.send_fds(a, [b"fd"], [w])); m, fds, fl, ad = socket.recv_fds(b, 10, 2); print(m, len(fds), fl); os.write(fds[0], b"through"); print(os.read(r, 20)); os.close(fds[0])
    print(a.sendmsg([b"ab", bytearray(b"cd")])); x, y = bytearray(3), bytearray(3); print(b.recvmsg_into([x, y])[0], x, y); a.sendmsg([b"q"]); print(b.recvmsg(4))
    u, v = socket.socketpair(socket.AF_UNIX, socket.SOCK_DGRAM); u.send(b"one"); u.send(b"two"); print(v.recv(9), v.recv(9)); u.close(); v.close()
    # poll
    q = select.poll(); q.register(r, select.POLLIN); q.register(b); print(q.poll(0) == [(b.fileno(), select.POLLOUT)]); os.write(w, b"1"); print(dict(q.poll(1000))[r] == select.POLLIN); q.modify(b, select.POLLIN); print(q.poll(10) == [(r, select.POLLIN)]); q.unregister(r); print(q.poll(5))
    t("unreg", lambda: q.unregister(r)); t("mod", lambda: q.modify(r, 1)); t("neg", lambda: q.register(-1)); t("negm", lambda: q.register(r, -1)); os.close(w); q.register(r, select.POLLIN); print([e & select.POLLHUP for f, e in q.poll()]); os.read(r, 5)
    if hasattr(select, "epoll"):
        e = select.epoll(); print(e.closed, e.fileno() > 0); e.register(b, select.EPOLLIN | select.EPOLLET); print(e.poll(0)); a.send(b"z"); print(e.poll(1) == [(b.fileno(), 1)], e.poll(0)); e.modify(b, select.EPOLLOUT); print(e.poll(1, 5) == [(b.fileno(), 4)])
        t("twice", lambda: e.register(b)); t("max", lambda: e.poll(0, 0)); e.unregister(b); t("gone", lambda: e.unregister(b)); e.close(); t("closed", lambda: e.poll(0)); print(e.closed)
        with select.epoll() as e: pass
        print(e.closed, selectors.DefaultSelector.__name__)
    async def main():
        async def h(rd, wr): wr.write((await rd.readline())[::-1]); await wr.drain(); wr.close()
        n = os.path.join(d, "a"); srv = await asyncio.start_unix_server(h, n); rd, wr = await asyncio.open_unix_connection(n); wr.write(b"abc\n"); print(await rd.read()); wr.close(); srv.close(); await srv.wait_closed()
    asyncio.run(main())
else: print("no Unix sockets here", hasattr(select, "poll"), hasattr(select, "epoll"), hasattr(socket, "AF_UNIX"))

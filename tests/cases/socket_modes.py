"""Blocking and non-blocking sockets: what an accepted socket takes from the listener, and the same descriptor seen by two objects."""
import select, socket, sys, threading, time


def tried(f, *a):
    try: return f(*a)
    except OSError as e: return type(e).__name__, e.errno


def pair(mode):
    """a client and what accept() gives with a listener in that mode"""
    s = socket.socket(); s.bind(("127.0.0.1", 0)); s.listen(5); s.settimeout(mode)
    c = socket.create_connection(s.getsockname()); select.select([s], [], [], 5); r, addr = s.accept()
    assert addr == c.getsockname(); return s, c, r


def late(c, data):
    def go(): time.sleep(.15); c.sendall(data)
    t = threading.Thread(target=go); t.start(); return t


for mode in (None, 0, 0.0, 5):
    s, c, r = pair(mode); print("listener", mode, "new socket", r.gettimeout(), r.getblocking())
    if sys.platform != "win32" and not mode: mode = None
    if mode == 0: print(tried(r.recv, 10), tried(r.recv, 10, socket.MSG_PEEK))      # Windows: as the listener, whatever gettimeout() says
    else: t = late(c, b"late"); print(r.recv(10)); t.join()
    r.setblocking(False); print(tried(r.recv, 10)); r.setblocking(True); t = late(c, b"again"); print(r.recv(10)); t.join()
    r.setblocking(0); r.setblocking(0); print(tried(r.recv, 10), tried(s.accept) if mode == 0 else ""); c.sendall(b"x" * 10); select.select([r], [], [], 5); print(r.recv(4), r.recv(100), tried(r.recv, 1)); print(r.send(b"back"), c.recv(10))
    r.settimeout(.05); print(tried(r.recv, 1)); r.setblocking(0); c.close(); select.select([r], [], [], 5); print(r.recv(5)); r.close(); print(tried(r.recv, 1), tried(r.setblocking, 0)); s.close()

# Others while one object waits: nobody may hold the program.
s, c, r = pair(0); r.setblocking(False); d = r.dup(); print(d.gettimeout()); d.setblocking(True); ticks = []
t = threading.Thread(target=lambda: [ticks.append(time.sleep(.01)) for _ in range(10)]); t.start(); u = late(c, b"for d"); print(d.recv(10)); u.join(); t.join(); print(len(ticks), r.gettimeout()); r.setblocking(False); print(tried(r.recv, 1), d.gettimeout())
e = socket.socket(fileno=r.fileno()); print(e.gettimeout(), e.family == r.family, e.type == r.type); e.setblocking(True); ticks.clear()
t = threading.Thread(target=lambda: [ticks.append(time.sleep(.01)) for _ in range(10)]); t.start(); u = late(c, b"for r"); print(r.recv(10)); u.join(); t.join(); print(len(ticks)); e.detach()
for x in (s, c, r, d): x.close()
# The number of a closed socket comes back for another one.
for k in range(6): s, c, r = pair(0 if k % 2 else None); r.setblocking(k % 3 > 0); t = late(c, b"k%d" % k) if k % 3 else None; print(k, tried(r.recv, 9) if k % 3 == 0 and False else r.recv(9) if t else r.gettimeout()); t and t.join(); [x.close() for x in (s, c, r)]
s, c, r = pair(0); r.setblocking(0); big = b"y" * 300000; sent = 0
while sent < 3000000:
    n = tried(r.send, big)
    if type(n) is tuple: break
    sent += n
print("full", n); got = 0
while got < sent: got += len(c.recv(1 << 20))
print(got == sent); socket.setdefaulttimeout(3); a, b, q = pair(0); print(a.gettimeout(), q.gettimeout()); socket.setdefaulttimeout(None)
for x in (s, c, r, a, b, q): x.close()

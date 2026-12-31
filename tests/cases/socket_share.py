"""socket.share and fromshare, that only Windows has."""
import os
import socket
import sys

if sys.platform == "win32":
    a = socket.socket()
    a.bind(("127.0.0.1", 0))
    a.listen()
    info = a.share(os.getpid())
    b = socket.fromshare(info)
    print(type(info), len(info), b.family, b.type, b.proto, b.getsockname() == a.getsockname(), b.fileno() != a.fileno())
    a.close()
    c = socket.create_connection(b.getsockname())
    d, _ = b.accept()
    c.sendall(b"hello")
    print(d.recv(5))
    for f in (lambda: socket.fromshare(b"short"), lambda: b.share("x"), lambda: b.share(2 ** 40), lambda: b.share(-1)):
        try:
            print(f())
        except Exception as e:
            print(type(e).__name__, e)
    for s in (b, c, d):
        s.close()
else:
    print(hasattr(socket.socket, "share"), hasattr(socket, "fromshare"))

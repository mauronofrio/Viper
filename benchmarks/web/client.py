"""One client of web.py: python client.py PORT PATH REQUESTS, all on one connection. It says when it is ready and starts at a line on its input."""
import socket
import sys

port, path, n = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
ask = f"GET {path} HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n".encode()


def one(s):
    s.sendall(ask)
    got = s.recv(65536)
    while (end := got.find(b"\r\n\r\n")) < 0:
        got += s.recv(65536)
    head = got[:end].lower()
    size = end + 4 + int(head.split(b"content-length:")[1].split(b"\r\n")[0])
    while len(got) < size:
        got += s.recv(65536)
    if b" 200 " not in head.split(b"\r\n")[0]:
        sys.exit(head.decode(errors="replace"))
    return got[end + 4:]


with socket.create_connection(("127.0.0.1", port), timeout=20) as s:
    s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    first = one(s)
    print("ready", flush=True)
    sys.stdin.readline()
    for _ in range(n):
        if one(s) != first:
            sys.exit("another page")

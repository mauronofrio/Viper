import os, re, socket, ssl, struct, sys, tempfile, threading
def show(f, *a, **k):
    try: r = f(*a, **k)
    except Exception as e: print(type(e).__name__, re.sub(r"\(_ssl.c.*\)|tmp\w+", "", str(e))[:110].replace("NOT_ENOUGH_DATA] not enough data", "HEADER_TOO_LONG] header too long")); return      # OpenSSL 4 and 3
    print(repr(r)[:200])
def pair():
    s = socket.create_server(("127.0.0.1", 0)); c = socket.create_connection(s.getsockname()); a, _ = s.accept(); s.close(); a.settimeout(3); return c, a
c, a = pair(); print(a.get_inheritable(), c.get_inheritable(), c.dup().get_inheritable()); a.set_inheritable(True); print(a.get_inheritable())
c.sendall(b"hello world"); b = bytearray(3); show(a.recv_into, b, 5); print(b); show(a.recv_into, b, 2); print(b); show(a.recv_into, b); show(a.recv_into, bytearray(3), -1); show(a.recv, -1); show(a.recv_into, b"abc"); show(a.recv_into, bytearray(0)); show(a.recv_into, memoryview(b)[1:]); print(b); show(a.recv, 100)
c.sendall(b"12345678"); show(a.recv, 4, socket.MSG_PEEK); show(a.recv, 8)
show(a.recvfrom_into, b, 9); show(a.recvfrom_into, b, -1); c.sendall(b"xy"); show(lambda: a.recvfrom_into(b)[0])
u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); u.bind(("127.0.0.1", 0)); u.settimeout(3)
v = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); v.sendto(b"datagram", u.getsockname()); show(lambda: u.recvfrom(100)[0]); v.sendto(b"abcdef", u.getsockname()); show(lambda: u.recv(3)); v.close(); u.close()
for s in ("1.2.3.4", "1.2.3", "0x7f.1", "1.2.3.4 ", " 1.2.3.4", "1.2.3.4 x", "256.1.1.1", "", "1", "4294967295", "4294967296", "01.02.03.04", "1.2.3.08", "a.b", "1.2.3.4.5", "1..2"): print(s, end=" "); show(socket.inet_aton, s); show(socket.inet_pton, socket.AF_INET, s)
for s in ("::1", "::", "1:2:3:4:5:6:7:8", "::ffff:1.2.3.4", "1::2::3", "12345::", ":1", "fe80::1%1", "::1 "): print(s, end=" "); show(socket.inet_pton, socket.AF_INET6, s)
show(socket.inet_ntoa, b"abc"); show(socket.inet_ntop, socket.AF_INET, b"abcde"); show(socket.inet_ntop, 99, b"abcd"); show(socket.htons, 70000); show(socket.htons, -1); show(socket.htonl, 2**32); show(socket.ntohs, 258)
for t in (float("nan"), -1, 1e30, "x", None, 0): show(a.settimeout, t)
c.close(); a.close()
x = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); y = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
print(x.num_tickets, y.num_tickets)
for v in (0, 1, 5, -1, "a"): show(setattr, x, "num_tickets", v)
show(setattr, y, "num_tickets", 1); print(x.num_tickets)
for v in (ssl.TLSVersion.TLSv1_2, ssl.TLSVersion.TLSv1_3, ssl.TLSVersion.MAXIMUM_SUPPORTED, ssl.TLSVersion.MINIMUM_SUPPORTED, 771, 5, "x"):
    show(setattr, x, "maximum_version", v); show(lambda: x.maximum_version); show(setattr, y, "minimum_version", v); show(lambda: y.minimum_version)
cert = os.environ["VIPER_CERT"]; key = os.path.join(os.path.dirname(cert), "key.pem"); pem = open(cert).read()
y = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); show(y.cert_store_stats)
for d in (pem, pem + pem, ssl.PEM_cert_to_DER_cert(pem), ssl.PEM_cert_to_DER_cert(pem) + b"0\x82xx", "nothing", b"", "", "é", 5, pem[:200] + "!!!!" + pem[204:]): y = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); show(y.load_verify_locations, cadata=d); show(y.cert_store_stats)
show(y.load_verify_locations, cadata=pem); show(lambda: [(d["subject"], d["notAfter"], sorted(d)) for d in y.get_ca_certs()]); show(lambda: [len(d) for d in y.get_ca_certs(True)]); show(lambda: y.get_ca_certs(binary_form=True) == [ssl.PEM_cert_to_DER_cert(pem)])
show(y.set_alpn_protocols, ["a" * 256]); show(y.set_alpn_protocols, [""]); show(y.set_ciphers, "nope")
def talk(server, client):
    s = socket.create_server(("127.0.0.1", 0)); got = []
    def serve():
        p, _ = s.accept()
        try:
            with server.wrap_socket(p, server_side=True) as w: w.sendall(w.recv(10)); w.recv(1)
        except (OSError, ssl.SSLError) as e: got.append(type(e).__name__)
    t = threading.Thread(target=serve); t.start(); r = socket.create_connection(s.getsockname())
    try:
        with client.wrap_socket(r, server_hostname="localhost") as w: w.sendall(b"hi"); print(w.version(), w.recv(10))
    except (OSError, ssl.SSLError) as e: print(type(e).__name__)
    t.join(); s.close()
def server(): x = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); x.load_cert_chain(cert, key); return x
x, y = server(), ssl.create_default_context(cafile=cert); x.maximum_version = ssl.TLSVersion.TLSv1_2; talk(x, y); y.minimum_version = ssl.TLSVersion.TLSv1_3; talk(x, y); x = server(); talk(x, y)
with tempfile.TemporaryDirectory() as d:
    log = os.path.join(d, "keys.log"); y = ssl.create_default_context(cafile=cert); print(y.keylog_filename); y.keylog_filename = log; print(y.keylog_filename == log); x.num_tickets = 0; talk(x, y)
    print([z.split(" ")[0] + str(len(z.split(" ")[-1])) for z in open(log).read().splitlines()]); show(setattr, y, "keylog_filename", os.path.join(d, "no", "x")); y.keylog_filename = None; print(y.keylog_filename); show(setattr, y, "keylog_filename", 5); del x, y

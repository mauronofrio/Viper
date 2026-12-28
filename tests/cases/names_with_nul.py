# Names that contain a NUL are refused, never cut at the NUL.
import socket, ssl, sqlite3, os
def show(n, f, *a, **k):
    try: r = f(*a, **k)
    except Exception as e: r = f"{type(e).__name__}: {e}"
    print(n, r)
s = socket.socket()
for h in ("127.0.0.1\0x", b"127.0.0.1\0x", "a\0b"):
    show("connect", s.connect, (h, 1)); show("bind", s.bind, (h, 0)); show("ghbn", socket.gethostbyname, h); show("ghba", socket.gethostbyaddr, h)
show("serv", socket.getservbyname, "http\0x"); show("serv", socket.getservbyname, "http", "tcp\0x")
show("aton", socket.inet_aton, "127.0.0.1\0x"); show("pton", socket.inet_pton, socket.AF_INET, "127.0.0.1\0x"); show("proto", socket.getprotobyname, "tcp\0x")
c = ssl.create_default_context()
show("ciphers", c.set_ciphers, "ALL\0x"); show("wrap", lambda: type(c.wrap_socket(socket.socket(), server_hostname="example.com\0evil", do_handshake_on_connect=False)).__name__); show("cafile", c.load_verify_locations, "a\0b"); show("chain", c.load_cert_chain, "a\0b"); show("oid", ssl._ASN1Object.fromname if hasattr(ssl._ASN1Object, "fromname") else str, "TLS Web Server Authentication\0x")
show("rand", ssl.RAND_bytes, -1); show("rand", ssl.RAND_bytes, 0); show("alpn", c.set_alpn_protocols, ["a\0b"])
show("sqlite", sqlite3.connect, "a\0b.db"); d = sqlite3.connect(":memory:"); show("sql", d.execute, "select 1\0; drop"); show("fn", d.create_function, "f\0g", 0, lambda: 1); show("coll", d.create_collation, "f\0g", lambda a, b: 0); show("bind", lambda: d.execute("select ?, length(?)", ("a\0b", "a\0b")).fetchall())

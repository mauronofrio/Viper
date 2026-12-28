# The server chooses by the name the client asks for.
import json, os, socket, ssl, sys, threading
cert = os.environ["VIPER_CERT"]; key = os.path.join(os.path.dirname(cert), "key.pem")
sys.unraisablehook = lambda u: print("unraisable", type(u.exc_value).__name__, u.exc_value)


def server():
    c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); c.load_cert_chain(cert, key); return c
def meet(ctx, name):
    s = socket.socket(); s.bind(("127.0.0.1", 0)); s.listen(); got = []
    def serve():
        a, _ = s.accept()
        try:
            with ctx.wrap_socket(a, server_side=True) as w: got.append((w.recv(10), w.context is ctx)); w.sendall(b"ok"); w.recv(1)
        except (ssl.SSLError, OSError) as e: got.append("server " + type(e).__name__)
    t = threading.Thread(target=serve); t.start()
    c = ssl.create_default_context(cafile=cert); c.check_hostname = False
    try:
        with socket.create_connection(s.getsockname(), timeout=5) as r, c.wrap_socket(r, server_hostname=name) as w: w.sendall(b"hi"); got.append(f"connected {w.recv(2)}"); w.unwrap()
    except (ssl.SSLError, OSError) as e: got.append((getattr(e, "reason", None) or type(e).__name__).split("ALERT_")[-1])
    t.join(); s.close(); print(name, sorted(map(str, got)))
asked = []
a, b = server(), server()
def choose(sock, name, ctx):
    asked.append((type(sock).__name__, name, ctx is a))
    if name == "other.example": sock.context = b
    if name == "refused.example": return ssl.ALERT_DESCRIPTION_UNRECOGNIZED_NAME
    if name == "broken.example": raise KeyError(name)
    if name == "odd.example": return "text"
a.sni_callback = choose; print(a.sni_callback is choose)
for n in ("localhost", "other.example", "refused.example", "broken.example", "odd.example", None): meet(a, n)
print(asked); a.sni_callback = None; asked.clear(); meet(a, "localhost"); print(asked, a.sni_callback)
print(bool(a.options & ssl.OP_IGNORE_UNEXPECTED_EOF))          # a cut connection is not a clean end
for v in (5, "x"):
    try: a.sni_callback = v
    except TypeError as e: print(e)
for s in ("1" * 4300, "1" * 4301, "[1, -" + "2" * 5000 + "]"):
    try: print(len(str(json.loads(s))))
    except ValueError as e: print(e)

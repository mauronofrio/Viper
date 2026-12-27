import ssl, socket, os, http.client
port, cert = int(os.environ["VIPER_HTTPS"]), os.environ["VIPER_CERT"]
ctx = ssl.create_default_context(cafile=cert); print(ctx.check_hostname, ctx.verify_mode, ctx.minimum_version >= ssl.TLSVersion.TLSv1_2)
with socket.create_connection(("127.0.0.1", port), timeout=5) as s, ctx.wrap_socket(s, server_hostname="localhost") as t:
    print(t.version(), len(t.cipher()), t.getpeercert()["subjectAltName"], t.getpeercert()["subject"], len(t.getpeercert(True)) > 300)
    t.sendall(b"GET /echo HTTP/1.0\r\n\r\n"); d = b""
    while x := t.recv(4096): d += x
    print(d.split(b"\r\n")[0], b"GET" in d)
def attempt(c, host):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=5) as s, c.wrap_socket(s, server_hostname=host) as t: print("connected", host)
    except ssl.SSLCertVerificationError as e: print(type(e).__name__, e.verify_code, e.verify_message, e.reason, isinstance(e, OSError), isinstance(e, ValueError))
attempt(ctx, "localhost"); attempt(ctx, "127.0.0.1"); attempt(ctx, "wrong.example"); attempt(ctx, "127.0.0.2"); attempt(ssl.create_default_context(), "localhost")
n = ssl.create_default_context(); 
try: n.verify_mode = ssl.CERT_NONE
except ValueError as e: print(e)
n.check_hostname = False; n.verify_mode = ssl.CERT_NONE; attempt(n, "whatever")
h = http.client.HTTPSConnection("localhost", port, context=ctx, timeout=5); h.request("GET", "/big"); print(len(h.getresponse().read())); h.close()
try:
    with socket.create_connection(("127.0.0.1", int(os.environ["VIPER_HTTP"])), timeout=5) as s: ctx.wrap_socket(s, server_hostname="localhost")
except ssl.SSLError as e: print("SSLError", e.reason in ("WRONG_VERSION_NUMBER", "RECORD_LAYER_FAILURE"))   # depends on the OpenSSL version

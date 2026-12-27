"""Local HTTP and HTTPS server for the network cases (the certificate is a throwaway one for localhost)."""
import gzip
import http.server
import json
import ssl
import threading
import time
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def reply(self, body, code=200, **headers):
        self.send_response(code)
        headers.setdefault("Content_Type", "text/plain; charset=utf-8")
        for k, v in headers.items():
            self.send_header(k.replace("_", "-"), v)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def handle_any(self):
        path, _, query = self.path.partition("?")
        n = int(self.headers.get("Content-Length") or 0)
        data = self.rfile.read(n)
        if path == "/echo":
            keep = ("Accept", "Authorization", "Content-Type", "Cookie", "X-Test")
            self.reply(json.dumps({"method": self.command, "query": query, "body": data.decode("latin-1"),
                                   "headers": {k: self.headers[k] for k in keep if self.headers[k]}}).encode(),
                       Content_Type="application/json")
        elif path == "/gzip":
            self.reply(gzip.compress(b"compressed " * 50), Content_Encoding="gzip")
        elif path == "/deflate":
            self.reply(zlib.compress(b"deflated " * 50), Content_Encoding="deflate")
        elif path == "/chunked":
            self.send_response(200)
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            for part in (b"uno,", b"due,", "trè".encode()):
                self.wfile.write(b"%x\r\n%s\r\n" % (len(part), part))
            self.wfile.write(b"0\r\n\r\n")
        elif path == "/redirect":
            self.reply(b"", 302, Location="/echo?from=redirect")
        elif path == "/cookie":
            self.reply(b"set", Set_Cookie="k=v; Path=/")
        elif path == "/slow":
            time.sleep(2)
            self.reply(b"late")
        elif path == "/big":
            self.reply(bytes(range(256)) * 4096, Content_Type="application/octet-stream")
        elif path == "/latin":
            self.reply("perché".encode("latin-1"), Content_Type="text/plain; charset=iso-8859-1")
        else:
            self.reply(b"missing", 404)

    do_GET = do_POST = do_PUT = do_DELETE = do_HEAD = do_PATCH = handle_any


def start():
    """Start both servers on free ports; return the environment for the test programs."""
    plain = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    tls = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(HERE / "cert.pem", HERE / "key.pem")
    tls.socket = ctx.wrap_socket(tls.socket, server_side=True)
    plain.handle_error = tls.handle_error = lambda *a: None
    for s in (plain, tls):
        s.daemon_threads = True
        threading.Thread(target=s.serve_forever, daemon=True).start()
    return {"VIPER_HTTP": str(plain.server_port), "VIPER_HTTPS": str(tls.server_port),
            "VIPER_CERT": str(HERE / "cert.pem")}

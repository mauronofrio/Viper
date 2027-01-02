# scrapy over https (twisted's TLS on pyOpenSSL) and a twisted TLS echo with verification, all on 127.0.0.1
import os, tempfile; folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True); os.chdir(folder.name)
import datetime, http.server, os, ssl, sys, threading, tempfile, warnings
warnings.simplefilter("ignore")
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization as s
from cryptography.hazmat.primitives.asymmetric import ec
n = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "localhost")]); k = ec.generate_private_key(ec.SECP256R1()); now = datetime.datetime(2026, 1, 1)
c = x509.CertificateBuilder().subject_name(n).issuer_name(n).public_key(k.public_key()).serial_number(5).not_valid_before(now).not_valid_after(now + datetime.timedelta(9999)).add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost")]), False).add_extension(x509.BasicConstraints(True, None), True).sign(k, hashes.SHA256())
pem = c.public_bytes(s.Encoding.PEM) + k.private_bytes(s.Encoding.PEM, s.PrivateFormat.PKCS8, s.NoEncryption()); open("srv.pem", "wb").write(pem)
class H(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def do_GET(self): b = f"<p>{self.path}</p><a href='/next'>n</a>".encode() * 2000; self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
v = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); x = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); x.load_cert_chain("srv.pem"); v.socket = x.wrap_socket(v.socket, server_side=True); threading.Thread(target=v.serve_forever, daemon=True).start()
B = f"https://localhost:{v.server_address[1]}"; got = []
import scrapy; from scrapy.crawler import CrawlerProcess
class Tls(scrapy.Spider):
    name = "tls"; start_urls = [B + "/"]
    def parse(self, r):
        got.append((r.url.replace(B, ""), r.status, len(r.body), r.css("p::text").get(), r.protocol, r.certificate.getSubject() if r.certificate else None, str(r.ip_address)))
        if r.url.endswith("/"): yield r.follow(r.css("a")[0])
p = CrawlerProcess({"LOG_ENABLED": False, "TELNETCONSOLE_ENABLED": False, "WARN_ON_GENERATOR_RETURN_VALUE": False, "RETRY_ENABLED": False}); cr = p.create_crawler(Tls); d = p.crawl(cr)
from twisted.internet import reactor, ssl as tssl, protocol, endpoints, defer
def second(_):
    done = defer.Deferred(); log = []
    class Echo(protocol.Protocol):
        def dataReceived(self, b): self.transport.write(b.upper())
    class Ask(protocol.Protocol):
        def connectionMade(self): self.transport.write(b"hello")
        def dataReceived(self, b): log.append((b, self.transport.getPeerCertificate().get_subject().CN)); self.transport.loseConnection()
        def connectionLost(self, why): log.append(why.type.__name__); done.callback(log)
    f = protocol.Factory.forProtocol(Echo); port = reactor.listenSSL(0, f, tssl.PrivateCertificate.loadPEM(pem).options(), interface="127.0.0.1")
    def go(trust): return endpoints.wrapClientTLS(tssl.optionsForClientTLS("localhost", trustRoot=trust), endpoints.TCP4ClientEndpoint(reactor, "127.0.0.1", port.getHost().port)).connect(protocol.Factory.forProtocol(Ask))
    go(tssl.Certificate.loadPEM(c.public_bytes(s.Encoding.PEM))); return done.addCallback(lambda l: (got.append(l), port.stopListening())[1])
d.addCallback(second); d.addErrback(lambda f: got.append(f.getTraceback()))
d2 = p.crawl(Tls) if False else None
from scrapy import signals
p.start(stop_after_crawl=False) if False else None
d.addBoth(lambda _: reactor.stop()); p.start(stop_after_crawl=False)
for g in got: print(g)
st = cr.stats.get_stats(); print(st["finish_reason"], st["downloader/response_status_count/200"])

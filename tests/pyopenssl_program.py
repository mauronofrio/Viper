# pyOpenSSL: keys, certificates, stores, chains, TLS over memory and over sockets, callbacks
import datetime, socket, sys, threading, warnings
warnings.simplefilter("ignore")
from OpenSSL import SSL, crypto, __version__
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.x509.oid import NameOID
print(__version__)
def err(f, *a, **k):
    try: r = f(*a, **k)
    except Exception as e: print("  ", type(e).__module__, type(e).__name__, str(e)[:160])
    else: print("  ok", r if isinstance(r, (int, str, bytes, type(None))) else type(r).__name__)
NOW = datetime.datetime(2026, 1, 1)
def cert(cn, issuer=None, ikey=None, ca=False, days=3650, san=()):
    k = ec.generate_private_key(ec.SECP256R1())
    n = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn), x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Viper Ltd")])
    b = x509.CertificateBuilder().subject_name(n).issuer_name(issuer.subject if issuer else n).public_key(k.public_key()).serial_number(1234567890123456789012345 if ca else 77).not_valid_before(NOW).not_valid_after(NOW + datetime.timedelta(days)).add_extension(x509.BasicConstraints(ca, None), True)
    if san: b = b.add_extension(x509.SubjectAlternativeName([x509.DNSName(s) for s in san]), False)
    return b.sign(ikey or k, hashes.SHA256()), k
ca, cakey = cert("Test CA", ca=True)
leaf, leafkey = cert("localhost", ca, cakey, san=["localhost", "a.example"])
client, clientkey = cert("client", ca, cakey)
old, oldkey = cert("old", ca, cakey, days=5)
C = crypto.X509.from_cryptography
c = C(leaf)
print(c.get_subject(), c.get_issuer().CN, c.get_subject().O, c.get_subject().get_components(), c.get_serial_number(), C(ca).get_serial_number())
print(c.get_version(), c.get_notBefore(), c.get_notAfter(), c.has_expired(), C(old).has_expired(), c.get_signature_algorithm(), c.get_extension_count())
print(c.digest("sha256") == ":".join(f"{x:02X}" for x in leaf.fingerprint(hashes.SHA256())).encode(), C(leaf).get_subject().hash() == c.get_subject().hash(), c.get_subject() == C(leaf).get_subject(), c.get_subject() < c.get_issuer())
print(crypto.load_certificate(crypto.FILETYPE_PEM, crypto.dump_certificate(crypto.FILETYPE_PEM, c)).to_cryptography() == leaf, crypto.dump_certificate(crypto.FILETYPE_ASN1, c) == leaf.public_bytes(serialization.Encoding.DER))
print(crypto.dump_certificate(crypto.FILETYPE_TEXT, c).decode().replace("\r", "").split("\n")[0:5])
err(crypto.load_certificate, crypto.FILETYPE_PEM, b"nonsense"); err(crypto.load_certificate, 99, b""); err(c.digest, "nohash")
k = crypto.PKey(); k.generate_key(crypto.TYPE_RSA, 1024); print(k.type() == crypto.TYPE_RSA, k.bits(), k.check())
pem = crypto.dump_privatekey(crypto.FILETYPE_PEM, k, "aes-256-cbc", b"secret"); print(pem.splitlines()[0])
print(crypto.load_privatekey(crypto.FILETYPE_PEM, pem, b"secret").bits(), crypto.load_privatekey(crypto.FILETYPE_PEM, pem, lambda *a: (print("  asked", len(a)), b"secret")[1]).to_cryptography_key().private_numbers() == k.to_cryptography_key().private_numbers())

try: crypto.load_privatekey(crypto.FILETYPE_PEM, pem, b"wrong")
except crypto.Error as e: print("  ", e.args[0][0])
err(crypto.load_privatekey, crypto.FILETYPE_PEM, pem, lambda *a: 1 / 0); err(crypto.load_privatekey, crypto.FILETYPE_PEM, pem, lambda *a: "text")
print(crypto.dump_publickey(crypto.FILETYPE_PEM, k) == k.to_cryptography_key().public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo), crypto.load_publickey(crypto.FILETYPE_PEM, crypto.dump_publickey(crypto.FILETYPE_PEM, k)).bits())
n = crypto.X509(); n.set_version(2); n.set_serial_number(2**70 + 5); s = n.get_subject(); s.CN = "made\u00e9"; s.C = "IT"; s.emailAddress = "a@b"; n.set_issuer(s); n.set_pubkey(k); n.set_notBefore(b"20250101000000Z"); n.set_notAfter(b"20350101000000Z"); n.sign(k, "sha256")
print(n.get_subject(), n.get_serial_number(), n.get_notAfter(), n.has_expired(), n.to_cryptography().subject.rfc4514_string()); err(setattr, s, "C", "ITALY"); err(setattr, s, "nothing", "x"); err(lambda: s.nothing); print(s.L)
print("prime256v1" in {x.name for x in crypto.get_elliptic_curves()}, crypto.get_elliptic_curve("secp384r1")); err(crypto.get_elliptic_curve, "no-curve")
store = crypto.X509Store(); store.add_cert(C(ca)); 
print(crypto.X509StoreContext(store, c).verify_certificate(), [x.get_subject().CN for x in crypto.X509StoreContext(store, c).get_verified_chain()])
for bad in (old, cert("alone")[0]):
    try: crypto.X509StoreContext(store, C(bad)).verify_certificate()
    except crypto.X509StoreContextError as e: print("  refused:", e, e.errors, e.certificate.get_subject().CN)
store.set_time(datetime.datetime(2026, 1, 3)); print(crypto.X509StoreContext(store, C(old)).verify_certificate())

def context(method, cert=None, key=None, **k):
    x = SSL.Context(method)
    if cert: x.use_certificate(cert); x.use_privatekey(key); x.check_privatekey()
    st = x.get_cert_store(); st.add_cert(C(ca))
    return x
log = []
def verify(conn, cert, number, depth, ok): log.append(("verify", cert.get_subject().CN, number, depth, ok)); return bool(ok)
def pump(a, b):
    done = [False, False]
    for _ in range(40):
        for i, (x, y) in enumerate(((a, b), (b, a))):
            if not done[i]:
                try: x.do_handshake(); done[i] = True
                except SSL.WantReadError: pass
            try: y.bio_write(x.bio_read(65536))
            except SSL.WantReadError: pass
        if all(done): return
def pair(sc, cc, name=b"localhost"):
    s = SSL.Connection(sc, None); s.set_accept_state(); k = SSL.Connection(cc, None); k.set_connect_state()
    if name: k.set_tlsext_host_name(name)
    return s, k
sctx = context(SSL.TLS_SERVER_METHOD, leaf, leafkey); cctx = context(SSL.TLS_CLIENT_METHOD, client, clientkey)
cctx.set_verify(SSL.VERIFY_PEER, verify); sctx.set_verify(SSL.VERIFY_PEER | SSL.VERIFY_FAIL_IF_NO_PEER_CERT, verify)
sctx.set_tlsext_servername_callback(lambda c: log.append(("sni", c.get_servername()))); sctx.set_alpn_select_callback(lambda c, ps: (log.append(("alpn", ps)), b"h2")[1]); cctx.set_alpn_protos([b"http/1.1", b"h2"])
states = []; cctx.set_info_callback(lambda c, where, ret: states.append(where)); keys = []; cctx.set_keylog_callback(lambda c, line: keys.append(line.split()[0]))
s, k = pair(sctx, cctx); pump(s, k); print(log, len(states) > 5, sorted(set(keys)))
print(k.get_protocol_version_name(), s.get_cipher_name(), s.get_cipher_bits(), s.get_cipher_version(), k.get_alpn_proto_negotiated(), s.get_servername(), k.get_peer_certificate().get_subject().CN, s.get_peer_certificate().get_subject().CN, [x.get_subject().CN for x in k.get_verified_chain()], k.get_finished() == s.get_peer_finished())
print(k.send(b"hello"), k.send(memoryview(b"mem")), k.sendall(bytearray(b"bytes" * 3000))); s.bio_write(k.bio_read(65536)); print(s.recv(5), s.pending(), s.recv(3, ), len(s.recv(20000))); err(s.recv, 10)
buf = bytearray(8); s.send(b"into buf"); k.bio_write(s.bio_read(9999)); print(k.recv_into(buf), buf, k.export_keying_material(b"label", 16) == s.export_keying_material(b"label", 16)); err(k.send, "text"); err(k.send, 5)
print(k.shutdown()); s.bio_write(k.bio_read(9999)); err(s.recv, 5); print(s.get_shutdown(), s.shutdown()); k.set_app_data({"a": 1}); print(k.get_app_data(), k.get_state_string(), k.want_read(), k.total_renegotiations())
sctx2 = context(SSL.TLS_SERVER_METHOD, old, oldkey); s, k = pair(sctx2, cctx); log.clear()
try: pump(s, k)
except SSL.Error as e: print("  failed:", e.args[0], log)
def boom(*a): raise ValueError("in the callback")
cctx3 = context(SSL.TLS_CLIENT_METHOD); cctx3.set_verify(SSL.VERIFY_PEER, boom); s, k = pair(context(SSL.TLS_SERVER_METHOD, leaf, leafkey), cctx3); err(pump, s, k)
cctx3 = context(SSL.TLS_CLIENT_METHOD); cctx3.set_max_proto_version(SSL.TLS1_2_VERSION); cctx3.set_cipher_list(b"ECDHE+AESGCM"); cctx3.set_options(SSL.OP_NO_TICKET); s, k = pair(context(SSL.TLS_SERVER_METHOD, leaf, leafkey), cctx3); pump(s, k); print(k.get_protocol_version_name(), k.get_cipher_name(), k.get_session() is not None, k.get_cipher_list()[:2], k.get_peer_cert_chain()[0].get_subject().CN)
cctx3 = SSL.Context(SSL.TLS_METHOD); err(cctx3.set_cipher_list, b"NOTHING"); err(cctx3.use_certificate_file, "no such file"); err(cctx3.load_verify_locations, "no such file"); err(SSL.Context, 77); err(cctx3.set_verify, "x")

def serve(l):
    conn = SSL.Connection(sctx, l.accept()[0]); conn.set_accept_state(); conn.do_handshake(); d = conn.recv(100); conn.sendall(d.upper() * 20000); conn.shutdown(); 
    try: conn.recv(1)
    except SSL.Error: pass
    conn.close()
l = socket.create_server(("127.0.0.1", 0)); t = threading.Thread(target=serve, args=(l,)); t.start(); log.clear()
k = SSL.Connection(cctx, socket.create_connection(l.getsockname())); k.set_tlsext_host_name(b"localhost"); k.set_connect_state(); k.do_handshake(); k.sendall(b"over a socket"); got = b""
while True:
    try: got += k.recv(65536)
    except SSL.ZeroReturnError: break
k.shutdown(); k.close(); t.join(); l.close(); print(len(got), got[:13], log[0])
print(SSL.OPENSSL_VERSION_NUMBER > 0, isinstance(SSL.SSLeay_version(SSL.SSLEAY_VERSION), bytes))

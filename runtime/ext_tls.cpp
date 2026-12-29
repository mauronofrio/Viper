// _tls: OpenSSL client and server connections over a socket descriptor. pylib/ssl.py builds the classes.
#include <map>
#include <mutex>
#include "ext_net.hpp"
#ifdef _WIN32
#include <wincrypt.h>          // before OpenSSL, which removes the macros of the same name (X509_NAME)
#endif
#include <openssl/err.h>
#include <openssl/rand.h>
#include <openssl/ssl.h>
#include <openssl/x509v3.h>
#include <set>
#include <csignal>
#ifdef _WIN32
// Windows would look for crypt32.dll in the folder of the program first: these, for this file and for OpenSSL, come from the system's folder.
#define CRYPT32(F) F(CertCloseStore) F(CertEnumCertificatesInStore) F(CertFindCertificateInStore) F(CertFreeCertificateContext) F(CertGetEnhancedKeyUsage) F(CertOpenStore) F(CertOpenSystemStoreA) F(CertOpenSystemStoreW)
#define F(n) extern "C" { void* __imp_##n = nullptr; }
CRYPT32(F)
#undef F
#define F(n) __imp_##n = (void*)GetProcAddress(h, #n);
extern "C" LONG WINAPI BCryptGenRandom(void* a, unsigned char* b, ULONG n, ULONG f) {        // asked by OpenSSL 4, for the same reason
    static const auto g = (LONG(WINAPI*)(void*, unsigned char*, ULONG, ULONG))(void*)GetProcAddress(LoadLibraryExA("bcrypt.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32), "BCryptGenRandom"); return g ? g(a, b, n, f) : -1;
}
static const bool crypt32 = [] { HMODULE h = LoadLibraryExA("crypt32.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32); CRYPT32(F) return true; }();
#undef F
#endif
namespace vp {
using namespace ext;
static std::string bio_text(BIO* b) { char* p; long n = BIO_get_mem_data(b, &p); std::string s(p, n); BIO_free(b); return s; }
// Failures are returned as (kind, library, reason, text, verify code, verify message); pylib raises the right SSLError.
static V failure(const char* kind, SSL* s = nullptr) {
    unsigned long e = ERR_peek_last_error(); ERR_clear_error(); long vr = s ? SSL_get_verify_result(s) : X509_V_OK; const char *l = !e ? nullptr : ERR_GET_LIB(e) == ERR_LIB_ASN1 ? "ASN1" : ERR_lib_error_string(e), *r = e ? ERR_reason_error_string(e) : nullptr;
    return tuple({str(kind), str(l ? l : ""), str(r ? r : ""), V::Int(e ? (int64_t)ERR_GET_REASON(e) : 0), V::Int(vr), str(vr == X509_V_OK ? "" : X509_verify_cert_error_string(vr))});
}
static V name_out(const X509_NAME* n) {
    std::vector<V> all, cur; int set = -1;
    for (int i = 0; i < X509_NAME_entry_count(n); ++i) { auto e = X509_NAME_get_entry(n, i); if (set >= 0 && X509_NAME_ENTRY_set(e) != set) { all.push_back(tuple(cur)); cur.clear(); } set = X509_NAME_ENTRY_set(e); char b[128]; auto o = X509_NAME_ENTRY_get_object(e); int nid = OBJ_obj2nid(o); if (nid != NID_undef) std::snprintf(b, sizeof b, "%s", OBJ_nid2ln(nid)); else OBJ_obj2txt(b, sizeof b, o, 1); unsigned char* u = nullptr; int k = ASN1_STRING_to_UTF8(&u, X509_NAME_ENTRY_get_data(e)); cur.push_back(tuple({str(b), str(std::string((char*)u, k < 0 ? 0 : k))})); OPENSSL_free(u); }
    if (!cur.empty()) all.push_back(tuple(cur)); return tuple(all);
}
#if OPENSSL_VERSION_NUMBER < 0x30300000L           // it came with OpenSSL 3.3
static STACK_OF(X509_OBJECT)* X509_STORE_get1_objects(X509_STORE* s) {
    X509_STORE_lock(s); auto from = X509_STORE_get0_objects(s); auto to = sk_X509_OBJECT_new_null();
    for (int i = 0; i < sk_X509_OBJECT_num(from); ++i) { auto o = sk_X509_OBJECT_value(from, i); auto c = X509_OBJECT_new(); if (X509* x = X509_OBJECT_get0_X509(o)) X509_OBJECT_set1_X509(c, x); else if (auto r = X509_OBJECT_get0_X509_CRL(o)) X509_OBJECT_set1_X509_CRL(c, r); sk_X509_OBJECT_push(to, c); }
    X509_STORE_unlock(s); return to;
}
#endif
static V time_out(const ASN1_TIME* t) { BIO* b = BIO_new(BIO_s_mem()); ASN1_TIME_print(b, t); return str(bio_text(b)); }
static V cert_out(X509* x) {
    V d = dict(); auto put = [&](const char* k, const V& v) { setitem(d, str(k), v); };
    put("subject", name_out(X509_get_subject_name(x))); put("issuer", name_out(X509_get_issuer_name(x))); put("version", V::Int(X509_get_version(x) + 1));
    BIO* b = BIO_new(BIO_s_mem()); i2a_ASN1_INTEGER(b, X509_get0_serialNumber(x)); put("serialNumber", str(bio_text(b))); put("notBefore", time_out(X509_get0_notBefore(x))); put("notAfter", time_out(X509_get0_notAfter(x)));
    if (auto g = (GENERAL_NAMES*)X509_get_ext_d2i(x, NID_subject_alt_name, nullptr, nullptr)) {
        std::vector<V> o; for (int i = 0; i < sk_GENERAL_NAME_num(g); ++i) { auto n = sk_GENERAL_NAME_value(g, i); auto txt = [&](ASN1_STRING* s) { return str(std::string((const char*)ASN1_STRING_get0_data(s), ASN1_STRING_length(s))); };
            if (n->type == GEN_DNS) o.push_back(tuple({str("DNS"), txt(n->d.dNSName)})); else if (n->type == GEN_EMAIL) o.push_back(tuple({str("email"), txt(n->d.rfc822Name)})); else if (n->type == GEN_URI) o.push_back(tuple({str("URI"), txt(n->d.uniformResourceIdentifier)}));
            else if (n->type == GEN_IPADD) { char t[64]; int k = ASN1_STRING_length(n->d.iPAddress); auto p = ASN1_STRING_get0_data(n->d.iPAddress);
                if (k == 4) std::snprintf(t, sizeof t, "%d.%d.%d.%d", p[0], p[1], p[2], p[3]); else if (k == 16) { int w = 0; for (int q = 0; q < 16; q += 2) w += std::snprintf(t + w, sizeof t - w, q ? ":%X" : "%X", p[q] << 8 | p[q + 1]); } else std::snprintf(t, sizeof t, "<invalid length=%d>", k); o.push_back(tuple({str("IP Address"), str(t)})); } }
        put("subjectAltName", tuple(o)); GENERAL_NAMES_free(g); }
    return d;
}
// Drive an SSL call to completion within the timeout. Returns the positive result, or sets `fail`.
// OpenSSL allows one call at a time on a connection: the others wait here.
struct Use { std::mutex m; int n = 0; }; static std::map<SSL*, Use> uses;
struct Using { SSL* s; Use& u; explicit Using(SSL* x) : s(x), u(uses[x]) { ++u.n; } ~Using() { if (!--u.n) uses.erase(s); } };
template <class F> static int drive(SSL* s, const V& timeout, V& fail, F op) {
    Deadline d(timeout); sock_t fd = (sock_t)SSL_get_fd(s); bool nb = SSL_get_fd(s) < 0 || (!timeout.none() && number(timeout) == 0); Using use(s);
    for (;;) {
        int r, se, e; { Away u; std::lock_guard<std::mutex> l(use.u.m); ERR_clear_error(); r = op(); se = sock_err(); e = r > 0 ? 0 : SSL_get_error(s, r); } if (r > 0) return r;
        if (e == SSL_ERROR_WANT_READ || e == SSL_ERROR_WANT_WRITE) { if (nb) { fail = failure(e == SSL_ERROR_WANT_READ ? "want_read" : "want_write"); return -1; } net_wait(fd, e == SSL_ERROR_WANT_WRITE, d); continue; }
        if (e == SSL_ERROR_ZERO_RETURN) { fail = failure("zero"); return -1; }
        if (e == SSL_ERROR_SYSCALL) { if (!ERR_peek_error()) { if (r == 0 || !se) { fail = failure("eof"); return -1; } os_error(se); } fail = failure("syscall"); return -1; }
        if (ERR_GET_REASON(ERR_peek_last_error()) == SSL_R_UNEXPECTED_EOF_WHILE_READING) { fail = failure("eof"); return -1; }
        fail = failure(ERR_GET_REASON(ERR_peek_last_error()) == SSL_R_CERTIFICATE_VERIFY_FAILED ? "verify" : "ssl", s); return -1;
    }
}
static int alpn_pick(SSL*, const unsigned char** out, unsigned char* n, const unsigned char* in, unsigned int k, void* arg) { auto& p = *(std::string*)arg; return SSL_select_next_proto((unsigned char**)out, n, (const unsigned char*)p.data(), (unsigned)p.size(), in, k) == OPENSSL_NPN_NEGOTIATED ? SSL_TLSEXT_ERR_OK : SSL_TLSEXT_ERR_NOACK; }
// The secrets of the connections, for programs that decrypt recorded traffic. Called by any thread, without the global lock.
struct Keylog { FILE* f = nullptr; ~Keylog() { if (f) std::fclose(f); } }; static std::mutex keylog_lock; static std::map<const SSL_CTX*, Keylog*> keylogs;
static void on_keylog(const SSL* s, const char* line) { std::lock_guard<std::mutex> l(keylog_lock); auto i = keylogs.find(SSL_get_SSL_CTX(s)); if (i != keylogs.end()) { std::fprintf(i->second->f, "%s\n", line); std::fflush(i->second->f); } }
// The Python side gets the address of the connection and the name the client asked for; it answers None or a TLS alert.
static int on_sni(SSL* s, int* alert, void* f) {
    Back lock; const char* n = SSL_get_servername(s, TLSEXT_NAMETYPE_host_name); *alert = SSL_AD_INTERNAL_ERROR;
    try { V r = callv(*(V*)f, V::Int((int64_t)(intptr_t)s), n ? str(n) : V::Nil()); if (r.none()) return SSL_TLSEXT_ERR_OK; *alert = (int)integer(r); } catch (const PyExc&) {}
    return SSL_TLSEXT_ERR_ALERT_FATAL;
}
static int no_password(char*, int, int, void*) { return -1; }
#define FN [](const Args& a) -> V
V mod_tls() {
#ifndef _WIN32
    signal(SIGPIPE, SIG_IGN);
#endif
    OPENSSL_init_ssl(OPENSSL_INIT_NO_LOAD_CONFIG, nullptr);      // never read openssl.cnf from a compiled-in path
    V m = new_module("_tls", {});
    def(m, "context", FN { auto c = SSL_CTX_new(integer(a[0]) == 0 ? TLS_client_method() : integer(a[0]) == 1 ? TLS_server_method() : TLS_method()); if (!c) return failure("ssl");
        SSL_CTX_set_verify(c, SSL_VERIFY_PEER, nullptr); SSL_CTX_set_mode(c, SSL_MODE_ACCEPT_MOVING_WRITE_BUFFER | SSL_MODE_AUTO_RETRY); static const unsigned char sid[] = "Viper"; SSL_CTX_set_session_id_context(c, sid, 5); SSL_CTX_set_default_passwd_cb(c, no_password); return handle<SSL_CTX*>(c, SSL_CTX_free); });
    def(m, "set_verify", FN { int k = (int)integer(a[1]); SSL_CTX_set_verify(get<SSL_CTX*>(a[0]), k == 0 ? SSL_VERIFY_NONE : k == 1 ? SSL_VERIFY_PEER : SSL_VERIFY_PEER | SSL_VERIFY_FAIL_IF_NO_PEER_CERT, nullptr); return V::Nil(); });
    def(m, "options", FN { auto c = get<SSL_CTX*>(a[0]); if (!a[1].none()) { uint64_t want = (uint64_t)integer(a[1]), cur = SSL_CTX_get_options(c); SSL_CTX_clear_options(c, cur & ~want); SSL_CTX_set_options(c, want); } return V::Int((int64_t)SSL_CTX_get_options(c)); });
    def(m, "verify_flags", FN { auto p = SSL_CTX_get0_param(get<SSL_CTX*>(a[0])); if (!a[1].none()) { unsigned long w = (unsigned long)integer(a[1]), cur = X509_VERIFY_PARAM_get_flags(p); X509_VERIFY_PARAM_clear_flags(p, cur & ~w); X509_VERIFY_PARAM_set_flags(p, w); } return V::Int((int64_t)X509_VERIFY_PARAM_get_flags(p)); });
    def(m, "versions", FN { auto c = get<SSL_CTX*>(a[0]); if (!SSL_CTX_set_min_proto_version(c, (int)integer(a[1])) || !SSL_CTX_set_max_proto_version(c, (int)integer(a[2]))) return failure("ssl"); return V::Nil(); });
    def(m, "ciphers", FN { if (!SSL_CTX_set_cipher_list(get<SSL_CTX*>(a[0]), text(a[1]).c_str())) { failure("ssl"); return V::Bool(false); } return V::Bool(true); });
    def(m, "alpn", FN { auto c = get<SSL_CTX*>(a[0]); auto p = new std::string(data(a[1])); SSL_CTX_set_alpn_protos(c, (const unsigned char*)p->data(), (unsigned)p->size()); SSL_CTX_set_alpn_select_cb(c, alpn_pick, p); return V::Nil(); });
    def(m, "load_files", FN { std::string f = a[1].none() ? "" : data(a[1]), p = a[2].none() ? "" : data(a[2]); if (!SSL_CTX_load_verify_locations(get<SSL_CTX*>(a[0]), a[1].none() ? nullptr : f.c_str(), a[2].none() ? nullptr : p.c_str())) return failure("ssl"); return V::Nil(); });
    def(m, "load_data", FN {                                            // PEM text or concatenated DER; returns None or what went wrong
        auto st = SSL_CTX_get_cert_store(get<SSL_CTX*>(a[0])); std::string d = data(a[1]); BIO* b = BIO_new_mem_buf(d.data(), (int)d.size()); int64_t n = 0; bool der = truth(a[2]), over = false;
        for (;;) { over = BIO_eof(b); X509* x = der ? d2i_X509_bio(b, nullptr) : PEM_read_bio_X509(b, nullptr, no_password, nullptr); if (!x) break; X509_STORE_add_cert(st, x); X509_free(x); ++n; }
        unsigned long e = ERR_peek_last_error(); bool ended = der ? over : ERR_GET_LIB(e) == ERR_LIB_PEM && ERR_GET_REASON(e) == PEM_R_NO_START_LINE; BIO_free(b);
        if (!n) { ERR_clear_error(); return str("none"); } if (ended || !e) { ERR_clear_error(); return V::Nil(); } return failure("ssl"); });
    def(m, "ca_certs", FN {                                             // (ctx, as DER)
        std::vector<V> o; auto l = X509_STORE_get1_objects(SSL_CTX_get_cert_store(get<SSL_CTX*>(a[0])));
        for (int i = 0; i < sk_X509_OBJECT_num(l); ++i) if (X509* x = X509_OBJECT_get0_X509(sk_X509_OBJECT_value(l, i))) if (X509_check_ca(x)) { if (truth(a[1])) { unsigned char* p = nullptr; int n = i2d_X509(x, &p); o.push_back(bytes(std::string((char*)p, (size_t)n))); OPENSSL_free(p); } else o.push_back(cert_out(x)); }
        sk_X509_OBJECT_pop_free(l, X509_OBJECT_free); ERR_clear_error(); return list(std::move(o)); });
    def(m, "store_stats", FN {
        int64_t n = 0, ca = 0, crl = 0; auto l = X509_STORE_get1_objects(SSL_CTX_get_cert_store(get<SSL_CTX*>(a[0]))); for (int i = 0; i < sk_X509_OBJECT_num(l); ++i) { auto y = sk_X509_OBJECT_value(l, i); if (X509* x = X509_OBJECT_get0_X509(y)) { ++n; ca += X509_check_ca(x) != 0; } else ++crl; }
        sk_X509_OBJECT_pop_free(l, X509_OBJECT_free); ERR_clear_error(); return tuple({V::Int(n), V::Int(crl), V::Int(ca)}); });
    def(m, "tickets", FN { auto c = get<SSL_CTX*>(a[0]); if (a[1].none()) return V::Int((int64_t)SSL_CTX_get_num_tickets(c)); return V::Bool(SSL_CTX_set_num_tickets(c, (size_t)integer(a[1]))); });
    def(m, "keylog", FN {                                               // (ctx, file or None) -> what keeps the file open
        auto c = get<SSL_CTX*>(a[0]); if (a[1].none()) { SSL_CTX_set_keylog_callback(c, nullptr); return V::Nil(); }
        auto k = new Keylog; V r = handle<Keylog*>(k, [](Keylog* x) { std::lock_guard<std::mutex> l(keylog_lock); for (auto i = keylogs.begin(); i != keylogs.end();) i = i->second == x ? keylogs.erase(i) : std::next(i); delete x; });
        std::string s = data(a[1]);
#ifdef _WIN32
        std::wstring w((size_t)MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), nullptr, 0), L'\0'); MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), w.data(), (int)w.size()); k->f = _wfopen(w.c_str(), L"ab");
#else
        k->f = std::fopen(s.c_str(), "ab");
#endif
        if (!k->f) os_error(errno); { std::lock_guard<std::mutex> l(keylog_lock); keylogs[c] = k; } SSL_CTX_set_keylog_callback(c, on_keylog); return r; });
    def(m, "load_default", FN {                                         // paths from the environment; elsewhere than on Windows also the system's
        auto c = get<SSL_CTX*>(a[0]);
#ifdef _WIN32
        // The compiled-in folder of a static OpenSSL may not exist, so that any user could create it and plant certificates.
        const char *f = std::getenv(X509_get_default_cert_file_env()), *d = std::getenv(X509_get_default_cert_dir_env()); if (f) SSL_CTX_load_verify_file(c, f); if (d) SSL_CTX_load_verify_dir(c, d);
#else
        SSL_CTX_set_default_verify_paths(c);
#endif
        ERR_clear_error(); return V::Nil(); });
    def(m, "default_paths", FN { return tuple({str(X509_get_default_cert_file_env()), str(X509_get_default_cert_file()), str(X509_get_default_cert_dir_env()), str(X509_get_default_cert_dir())}); });
    def(m, "enum_store", FN {                                           // Windows system store -> [(DER, True or the purposes it is trusted for)]
        std::vector<V> o;
#ifdef _WIN32
        std::string nm = text(a[0]); HCERTSTORE h = CertOpenStore(CERT_STORE_PROV_SYSTEM_A, 0, 0, CERT_STORE_READONLY_FLAG | CERT_SYSTEM_STORE_LOCAL_MACHINE, nm.c_str());
        std::vector<HCERTSTORE> all; if (h) all.push_back(h); if ((h = CertOpenSystemStoreA(0, nm.c_str()))) all.push_back(h);
        std::set<std::string> seen;
        for (auto st : all) {
            for (PCCERT_CONTEXT c = nullptr; (c = CertEnumCertificatesInStore(st, c));) {
                std::string der((const char*)c->pbCertEncoded, c->cbCertEncoded); if (!(c->dwCertEncodingType & X509_ASN_ENCODING) || !seen.insert(der).second) continue;
                V trust = V::Bool(true); DWORD n = 0; SetLastError(0);
                if (CertGetEnhancedKeyUsage(c, 0, nullptr, &n) && n) { std::vector<char> b(n); auto u = (PCERT_ENHKEY_USAGE)b.data(); if (CertGetEnhancedKeyUsage(c, 0, u, &n) && !(u->cUsageIdentifier == 0 && GetLastError() == (DWORD)CRYPT_E_NOT_FOUND)) { std::vector<V> t; for (DWORD i = 0; i < u->cUsageIdentifier; ++i) t.push_back(str(u->rgpszUsageIdentifier[i])); trust = list(t); } }
                o.push_back(tuple({bytes(der), trust}));
            }
            CertCloseStore(st, 0);
        }
#endif
        return list(o); });
    auto obj = [](ASN1_OBJECT* x) { if (!x) { ERR_clear_error(); return V::Nil(); } int nid = OBJ_obj2nid(x); if (nid == NID_undef) { ASN1_OBJECT_free(x); return V::Nil(); } char b[128]; OBJ_obj2txt(b, sizeof b, x, 1); V r = tuple({V::Int(nid), str(OBJ_nid2sn(nid)), str(OBJ_nid2ln(nid)), str(b)}); ASN1_OBJECT_free(x); return r; }; static auto out = obj;
    def(m, "find_object", FN { return out(OBJ_txt2obj(text(a[0]).c_str(), truth(a[1]) ? 0 : 1)); });
    def(m, "find_nid", FN { return out(OBJ_dup(OBJ_nid2obj((int)integer(a[0])))); });
    def(m, "cert_count", FN { auto o = X509_STORE_get1_objects(SSL_CTX_get_cert_store(get<SSL_CTX*>(a[0]))); int64_t n = 0; for (int i = 0; i < sk_X509_OBJECT_num(o); ++i) n += X509_OBJECT_get_type(sk_X509_OBJECT_value(o, i)) == X509_LU_X509; sk_X509_OBJECT_pop_free(o, X509_OBJECT_free); return V::Int(n); });
    def(m, "load_chain", FN { auto c = get<SSL_CTX*>(a[0]); std::string cf = text(a[1]), kf = a[2].none() ? cf : data(a[2]), pw = a[3].none() ? "" : data(a[3]);
        if (!a[3].none()) { SSL_CTX_set_default_passwd_cb(c, nullptr); SSL_CTX_set_default_passwd_cb_userdata(c, pw.data()); }
        bool ok = SSL_CTX_use_certificate_chain_file(c, cf.c_str()) == 1 && SSL_CTX_use_PrivateKey_file(c, kf.c_str(), SSL_FILETYPE_PEM) == 1 && SSL_CTX_check_private_key(c) == 1; SSL_CTX_set_default_passwd_cb(c, no_password); SSL_CTX_set_default_passwd_cb_userdata(c, nullptr); return ok ? V::Nil() : failure("ssl"); });
    def(m, "bio", FN { BIO* b = BIO_new(BIO_s_mem()); if (!b) return failure("ssl"); BIO_set_mem_eof_return(b, -1); return handle<BIO*>(b, [](BIO* x) { BIO_free(x); }); });      // bytes in memory in place of a socket
    def(m, "bio_pending", FN { return V::Int((int64_t)BIO_ctrl_pending(get<BIO*>(a[0]))); });
    def(m, "bio_read", FN { BIO* b = get<BIO*>(a[0]); int64_t n = integer(a[1]), all = (int64_t)BIO_ctrl_pending(b); if (n < 0 || n > all) n = all; std::string s((size_t)n, 0); if (n) { int k = BIO_read(b, &s[0], (int)n); s.resize(k > 0 ? (size_t)k : 0); } return bytes(s); });
    def(m, "bio_write", FN { std::string s = data(a[1]); if (s.empty()) return V::Int(0); if (s.size() > INT32_MAX) raise(E_OverflowError, "string longer than 2147483647 bytes"); int k = BIO_write(get<BIO*>(a[0]), s.data(), (int)s.size()); return k < 0 ? failure("ssl") : V::Int(k); });
    def(m, "bio_eof", FN { BIO_set_mem_eof_return(get<BIO*>(a[0]), 0); return V::Nil(); });
    def(m, "connection", FN {                                           // (ctx, fd or two bios, server side, host or None, check host, host flags)
        SSL* s = SSL_new(get<SSL_CTX*>(a[0])); if (!s) return failure("ssl"); V r = handle<SSL*>(s, SSL_free); if (a[1].is(K_TUPLE)) { auto b = to_vec(a[1]); BIO *in = get<BIO*>(b[0]), *out = get<BIO*>(b[1]); BIO_up_ref(in); BIO_up_ref(out); SSL_set_bio(s, in, out); } else SSL_set_fd(s, (int)integer(a[1])); if (truth(a[2])) SSL_set_accept_state(s); else SSL_set_connect_state(s);
        if (!a[3].none()) { std::string h = text(a[3]); auto ip = a2i_IPADDRESS(h.c_str()); if (!ip) { ERR_clear_error(); if (!SSL_set_tlsext_host_name(s, h.c_str())) return failure("ssl"); }
            if (truth(a[4])) { auto p = SSL_get0_param(s); X509_VERIFY_PARAM_set_hostflags(p, (unsigned)integer(a[5])); int ok = ip ? X509_VERIFY_PARAM_set1_ip(p, ASN1_STRING_get0_data(ip), ASN1_STRING_length(ip)) : X509_VERIFY_PARAM_set1_host(p, h.data(), h.size()); if (!ok) { ASN1_OCTET_STRING_free(ip); return failure("ssl"); } }
            ASN1_OCTET_STRING_free(ip); }
        else if (truth(a[4])) raise(E_ValueError, "check_hostname requires server_hostname");
        return r; });
    def(m, "on_sni", FN {                                               // (ctx, function or None) -> what keeps the function alive
        auto c = get<SSL_CTX*>(a[0]); if (a[1].none()) { SSL_CTX_set_tlsext_servername_callback(c, nullptr); return V::Nil(); }
        V* f = new V(a[1]); SSL_CTX_set_tlsext_servername_callback(c, on_sni); SSL_CTX_set_tlsext_servername_arg(c, f); return handle<V*>(f, [](V* x) { delete x; }); });
    def(m, "address", FN { return V::Int((int64_t)(intptr_t)get<SSL*>(a[0])); });
    def(m, "set_context", FN { return V::Bool(SSL_set_SSL_CTX(get<SSL*>(a[0]), get<SSL_CTX*>(a[1])) != nullptr); });
    def(m, "handshake", FN { auto s = get<SSL*>(a[0]); V f = V::Nil(); drive(s, a[1], f, [&] { return SSL_do_handshake(s); }); return f; });
    def(m, "read", FN { auto s = get<SSL*>(a[0]); std::string b((size_t)std::min<int64_t>(std::max<int64_t>(integer(a[1]), 0), 1 << 24), '\0'); if (b.empty()) return bytes(""); V f; int n = drive(s, a[2], f, [&] { return SSL_read(s, b.data(), (int)b.size()); }); if (n < 0) return SSL_get_shutdown(s) & SSL_RECEIVED_SHUTDOWN && data(to_vec(f)[0]) == "zero" ? bytes("") : f; b.resize(n); return bytes(b); });
    def(m, "write", FN { auto s = get<SSL*>(a[0]); std::string b = data(a[1]); if (b.empty()) return V::Int(0); V f; int n = drive(s, a[2], f, [&] { return SSL_write(s, b.data(), (int)std::min<size_t>(b.size(), 1 << 30)); }); return n < 0 ? f : V::Int(n); });
    def(m, "shutdown", FN { auto s = get<SSL*>(a[0]); V f = V::Nil(); drive(s, a[1], f, [&] { int r = SSL_shutdown(s); if (!r) r = SSL_shutdown(s); return r ? r : 1; }); return f; });      // the first call sends, the second waits for the answer
    def(m, "pending", FN { return V::Int(SSL_pending(get<SSL*>(a[0]))); });
    def(m, "version", FN { auto s = get<SSL*>(a[0]); return SSL_is_init_finished(s) ? str(SSL_get_version(s)) : V::Nil(); });
    def(m, "cipher", FN { auto c = SSL_get_current_cipher(get<SSL*>(a[0])); return c ? tuple({str(SSL_CIPHER_get_name(c)), str(SSL_CIPHER_get_version(c)), V::Int(SSL_CIPHER_get_bits(c, nullptr))}) : V::Nil(); });
    def(m, "alpn_selected", FN { const unsigned char* p; unsigned n; SSL_get0_alpn_selected(get<SSL*>(a[0]), &p, &n); return n ? str(std::string((const char*)p, n)) : V::Nil(); });
    def(m, "peer_cert", FN { auto s = get<SSL*>(a[0]); X509* x = SSL_get1_peer_certificate(s); if (!x) return V::Nil(); V r; if (truth(a[1])) { unsigned char* p = nullptr; int n = i2d_X509(x, &p); r = bytes(std::string((char*)p, n)); OPENSSL_free(p); } else r = SSL_get_verify_mode(s) & SSL_VERIFY_PEER ? cert_out(x) : dict(); X509_free(x); return r; });
    def(m, "random", FN { std::string b((size_t)integer(a[0]), '\0'); if (RAND_bytes((unsigned char*)b.data(), (int)b.size()) != 1) raise(E_OSError, "no secure random data"); return bytes(b); });
    def(m, "openssl_version", str(OpenSSL_version(OPENSSL_VERSION))); def(m, "openssl_number", V::Int((int64_t)OpenSSL_version_num())); return m;
}
}

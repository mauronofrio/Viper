// _ckeys: the asymmetric keys of OpenSSL under pylib/cryptography/hazmat/bindings/_rust. Numbers are big-endian bytes, None for those that are not there.
#include "ext_crypt.hpp"
#include <openssl/bn.h>
#include <openssl/dh.h>
#include <openssl/dsa.h>
#include <openssl/ec.h>
#include <openssl/objects.h>
#include <openssl/pem.h>
#include <openssl/pkcs12.h>
#include <openssl/pkcs7.h>
#include <openssl/rsa.h>
#include <openssl/x509.h>
#pragma GCC diagnostic ignored "-Wdeprecated-declarations"
namespace vp {
using namespace crypt;
#define FN [](const Args& a) -> V
namespace {
typedef Own<EVP_PKEY, EVP_PKEY_free> Key; typedef Own<EVP_PKEY_CTX, EVP_PKEY_CTX_free> KeyCtx; typedef Own<BIGNUM, BN_free> Bn; typedef Own<BN_CTX, BN_CTX_free> BnCtx;
typedef Own<RSA, RSA_free> Rsa; typedef Own<DSA, DSA_free> Dsa; typedef Own<DH, DH_free> Dh; typedef Own<EC_KEY, EC_KEY_free> Ec; typedef Own<EC_GROUP, EC_GROUP_free> Group; typedef Own<EC_POINT, EC_POINT_free> Point;
void free_certs(STACK_OF(X509)* s) { sk_X509_pop_free(s, X509_free); }
void free_bio(BIO* b) { BIO_free(b); }
typedef Own<PKCS12, PKCS12_free> P12; typedef Own<PKCS7, PKCS7_free> P7; typedef Own<PKCS8_PRIV_KEY_INFO, PKCS8_PRIV_KEY_INFO_free> Pkcs8; typedef Own<X509, X509_free> Cert; typedef Own<STACK_OF(X509), free_certs> Certs; typedef Own<X509_STORE, X509_STORE_free> Trust; typedef Own<BIO, free_bio> Bio;
template <class T, class F> std::string der(F write, T* x) { std::string s(std::max(write(x, nullptr), 0), '\0'); Out p = out(s); ok(write(x, &p)); return s; }
P12 pkcs12(const std::string& d) { In i = in(d); return P12(some(d2i_PKCS12(nullptr, &i, size_of(d)))); }
void free_safes(STACK_OF(PKCS7)* s) { sk_PKCS7_pop_free(s, PKCS7_free); }
void free_bags(STACK_OF(PKCS12_SAFEBAG)* s) { sk_PKCS12_SAFEBAG_pop_free(s, PKCS12_SAFEBAG_free); }
typedef Own<STACK_OF(PKCS7), free_safes> Safes; typedef Own<STACK_OF(PKCS12_SAFEBAG), free_bags> Bags; typedef Own<PBEPARAM, PBEPARAM_free> Pbe;
// The parts under a cipher of old, which OpenSSL would not open, are put in the clear: certificates under RC2, as Windows and Java wrote them for years.
void opened(PKCS12* p, const std::string& password) {
    const char* w = password.empty() ? nullptr : password.c_str(); int wn = (int)password.size(), some_old = 0; bool mac = PKCS12_mac_present(p); if (mac && !PKCS12_verify_mac(p, w, wn)) { if (w || !PKCS12_verify_mac(p, "", 0)) return; w = ""; }
    Safes safes(PKCS12_unpack_authsafes(p)); for (int i = 0; safes && i < sk_PKCS7_num(safes.get()); ++i) {
        PKCS7* s = sk_PKCS7_value(safes.get(), i); if (!PKCS7_type_is_encrypted(s) || !s->d.encrypted) continue; auto e = s->d.encrypted->enc_data; int c = 0, md = 0; if (!e || !e->enc_data || !EVP_PBE_find(EVP_PBE_TYPE_OUTER, OBJ_obj2nid(e->algorithm->algorithm), &c, &md, nullptr) || md != NID_sha1 || c <= 0) continue;
        std::string name = OBJ_nid2sn(c); if (Own<EVP_CIPHER, EVP_CIPHER_free>(EVP_CIPHER_fetch(nullptr, name.c_str(), nullptr))) continue; EVP_CIPHER* old = old_cipher(name); Pbe b((PBEPARAM*)ASN1_TYPE_unpack_sequence(ASN1_ITEM_rptr(PBEPARAM), e->algorithm->parameter)); if (!old || !b) continue;
        std::string k(EVP_CIPHER_get_key_length(old), '\0'), iv(EVP_MAX_IV_LENGTH, '\0'); int times = b->iter ? (int)ASN1_INTEGER_get(b->iter) : 1, ivn = EVP_CIPHER_get_iv_length(old); auto make = [&](std::string& r, int id, int n) { ok(PKCS12_key_gen_utf8(w, wn, const_cast<unsigned char*>(ASN1_STRING_get0_data(b->salt)), ASN1_STRING_length(b->salt), id, times, n, out(r), EVP_sha1())); };
        make(k, PKCS12_KEY_ID, (int)k.size()); if (ivn) make(iv, PKCS12_IV_ID, ivn); CipherCtx x(some(EVP_CIPHER_CTX_new())); ok(EVP_DecryptInit_ex(x.get(), old, nullptr, in(k), in(iv))); std::string r(ASN1_STRING_length(e->enc_data) + EVP_MAX_BLOCK_LENGTH, '\0'); int n = 0, last = 0;
        ok(EVP_DecryptUpdate(x.get(), out(r), &n, ASN1_STRING_get0_data(e->enc_data), ASN1_STRING_length(e->enc_data))); ok(EVP_DecryptFinal_ex(x.get(), out(r) + n, &last)); In at = in(r); Bags bags((STACK_OF(PKCS12_SAFEBAG)*)some(ASN1_item_d2i(nullptr, &at, n + last, ASN1_ITEM_rptr(PKCS12_SAFEBAGS))));
        P7 plain(some(PKCS12_pack_p7data(bags.get()))); sk_PKCS7_set(safes.get(), i, plain.release()); PKCS7_free(s); ++some_old; }
    if (some_old) { ok(PKCS12_pack_authsafes(p, safes.get())); if (mac) ok(PKCS12_set_mac(p, w, wn, nullptr, 0, 1, EVP_sha256())); }
}
EVP_PKEY* key(const V& v) { return get<EVP_PKEY*>(v); }
BIGNUM* bn(const V& v) { if (v.none()) return nullptr; std::string s = data(v); return some(BN_bin2bn(in(s), size_of(s), nullptr)); }
V num(const BIGNUM* b) { if (!b) return V::Nil(); std::string s(BN_num_bytes(b), '\0'); BN_bn2bin(b, out(s)); return bytes(s); }
template <class T, class F> V made(F set, T* k) { Key p(some(EVP_PKEY_new())); ok(set(p.get(), k)); return keep(p); }
Group group(const V& name) { int nid = OBJ_sn2nid(text(name).c_str()); return Group(some(nid == NID_undef ? nullptr : EC_GROUP_new_by_curve_name(nid))); }
Point point(const EC_GROUP* g, const V& v) { std::string s = data(v); Point p(some(EC_POINT_new(g))); ok(EC_POINT_oct2point(g, p.get(), in(s), s.size(), nullptr)); return p; }
std::string octets(const EC_GROUP* g, const EC_POINT* p, bool small) { auto form = small ? POINT_CONVERSION_COMPRESSED : POINT_CONVERSION_UNCOMPRESSED; std::string s(EC_POINT_point2oct(g, p, form, nullptr, 0, nullptr), '\0'); ok(EC_POINT_point2oct(g, p, form, out(s), s.size(), nullptr)); return s; }
const RSA* rsa(const V& v) { return some(EVP_PKEY_get0_RSA(key(v))); }
KeyCtx context(EVP_PKEY* k) { return KeyCtx(some(EVP_PKEY_CTX_new(k, nullptr))); }
// A result whose size is asked first
template <class F> std::string sized(F f) { size_t n = 0; ok(f(nullptr, &n)); std::string r(n, '\0'); ok(f(out(r), &n)); r.resize(n); return r; }
void set(EVP_PKEY_CTX* c, const V& context, bool mu) {
    OSSL_PARAM p[3] = {OSSL_PARAM_END, OSSL_PARAM_END, OSSL_PARAM_END}; int i = 0; std::string s = context.none() ? "" : data(context); unsigned one = 1;
    if (!s.empty()) p[i++] = OSSL_PARAM_construct_octet_string("context-string", s.data(), s.size());
    if (mu) p[i++] = OSSL_PARAM_construct_uint("mu", &one);
    if (i) ok(EVP_PKEY_CTX_set_params(c, p));
}
}
V mod_ckeys() {
    V m = new_module("_ckeys", {});
    def(m, "after", FN {                            // where a mark ends in the data, from a place on, or -1. A first half of the mark hides one that starts inside it, as in the crate pem
        std::string d = data(a[0]), k = data(a[1]); size_t i = (size_t)integer(a[2]), found = 0; while (i < d.size()) { found = d[i++] == k[found] ? found + 1 : 0; if (found == k.size()) return V::Int((int64_t)i); } return V::Int(-1); });
    def(m, "same", FN { ERR_clear_error(); bool r = EVP_PKEY_eq(key(a[0]), key(a[1])) == 1; ERR_clear_error(); return V::Bool(r); });
    // RSA
    def(m, "rsa", FN {                              // n, e and, for a private one, d, p, q, dmp1, dmq1, iqmp
        return guard([&] { Rsa r(some(RSA_new())); Bn n(bn(a[0])), e(bn(a[1])), d(bn(a[2])); ok(RSA_set0_key(r.get(), n.get(), e.get(), d.get())); n.release(); e.release(); bool secret = (bool)d; d.release();
            if (secret) { Bn p(bn(a[3])), q(bn(a[4])); ok(RSA_set0_factors(r.get(), p.get(), q.get())); p.release(); q.release(); Bn x(bn(a[5])), y(bn(a[6])), z(bn(a[7])); ok(RSA_set0_crt_params(r.get(), x.get(), y.get(), z.get())); x.release(); y.release(); z.release(); }
            return made(EVP_PKEY_set1_RSA, r.get()); }); });
    def(m, "rsa_generate", FN { int64_t bits = integer(a[1]); return guard([&] { Rsa r(some(RSA_new())); Bn e(bn(a[0])); { Unlocked u; ok(RSA_generate_key_ex(r.get(), (int)bits, e.get(), nullptr)); } return made(EVP_PKEY_set1_RSA, r.get()); }); });
    def(m, "rsa_check", FN { ERR_clear_error(); auto r = EVP_PKEY_get0_RSA(key(a[0])); bool good; { Unlocked u; good = r && RSA_check_key(r) > 0 && BN_is_odd(RSA_get0_p(r)) && BN_is_odd(RSA_get0_q(r)); } ERR_clear_error(); return V::Bool(good); });
    def(m, "rsa_parts", FN { return guard([&] { auto r = rsa(a[0]); return tuple({num(RSA_get0_n(r)), num(RSA_get0_e(r)), num(RSA_get0_d(r)), num(RSA_get0_p(r)), num(RSA_get0_q(r)), num(RSA_get0_dmp1(r)), num(RSA_get0_dmq1(r)), num(RSA_get0_iqmp(r))}); }); });
    // "sign", "verify", "recover", "encrypt", "decrypt"; key, data, signature, padding ("" "pss" "oaep"), digest or None, digest of the mask, length of the salt, label. None: refused; a name: what cannot be set
    def(m, "rsa_do", FN {
        std::string op = text(a[0]), d = data(a[2]), sig = a[3].none() ? "" : data(a[3]), pad = text(a[4]), label = a[8].none() ? "" : data(a[8]); int salt = (int)integer(a[7]); const char* step = nullptr; bool refused = false; std::string r;
        V v = guard([&] {
            KeyCtx o = context(key(a[1])); auto c = o.get(); bool cipher = op == "encrypt" || op == "decrypt"; if (op == "sign" && EVP_PKEY_sign_init(c) <= 0) { step = "init"; return V::Nil(); }
            if (op != "sign") ok(op == "verify" ? EVP_PKEY_verify_init(c) : op == "recover" ? EVP_PKEY_verify_recover_init(c) : op == "encrypt" ? EVP_PKEY_encrypt_init(c) : EVP_PKEY_decrypt_init(c));
            Md md = a[5].none() ? Md() : digest(a[5]), mgf = a[6].none() ? Md() : digest(a[6]);
            if (md && !cipher && EVP_PKEY_CTX_set_signature_md(c, md.get()) <= 0) { step = "digest"; return V::Nil(); }
            if (EVP_PKEY_CTX_set_rsa_padding(c, pad == "pss" ? RSA_PKCS1_PSS_PADDING : pad == "oaep" ? RSA_PKCS1_OAEP_PADDING : RSA_PKCS1_PADDING) <= 0) { if (cipher) throw Fail(); step = "padding"; return V::Nil(); }
            if (pad == "pss") ok(EVP_PKEY_CTX_set_rsa_pss_saltlen(c, salt)); if (mgf) ok(EVP_PKEY_CTX_set_rsa_mgf1_md(c, mgf.get())); if (pad == "oaep") ok(EVP_PKEY_CTX_set_rsa_oaep_md(c, md.get()));
            if (!label.empty()) { void* l = some(OPENSSL_memdup(label.data(), label.size())); if (EVP_PKEY_CTX_set0_rsa_oaep_label(c, l, (int)label.size()) <= 0) { OPENSSL_free(l); throw Fail(); } }
            Unlocked u; if (op == "verify") { refused = EVP_PKEY_verify(c, in(sig), sig.size(), in(d), d.size()) != 1; return V::Nil(); }
            auto run = [&](Out to, size_t* n) { return op == "sign" ? EVP_PKEY_sign(c, to, n, in(d), d.size()) : op == "recover" ? EVP_PKEY_verify_recover(c, to, n, in(d), d.size()) : op == "encrypt" ? EVP_PKEY_encrypt(c, to, n, in(d), d.size()) : EVP_PKEY_decrypt(c, to, n, in(d), d.size()); };
            size_t n = 0; ok(run(nullptr, &n)); r.assign(n, '\0'); if (run(out(r), &n) <= 0) refused = true; else r.resize(n); return V::Nil(); });
        ERR_clear_error(); return step ? str(step) : refused ? V::Nil() : bytes(r); });
    // Elliptic curves: names are those of OpenSSL, points as octets
    def(m, "ec_curve", FN { return maybe([&] { Group g = group(a[0]); return V::Int(EC_GROUP_order_bits(g.get())); }); });       // None: unknown
    def(m, "ec_domain", FN {                        // p, a, b, base, order, seed
        return guard([&] { Group g = group(a[0]); Bn p(some(BN_new())), x(some(BN_new())), y(some(BN_new())); ok(EC_GROUP_get_curve(g.get(), p.get(), x.get(), y.get(), nullptr)); std::string s((const char*)EC_GROUP_get0_seed(g.get()) ?: "", EC_GROUP_get_seed_len(g.get()));
            return tuple({num(p.get()), num(x.get()), num(y.get()), bytes(octets(g.get(), EC_GROUP_get0_generator(g.get()), false)), num(EC_GROUP_get0_order(g.get())), bytes(s)}); }); });
    def(m, "ec_generate", FN { return guard([&] { Group g = group(a[0]); Ec k(some(EC_KEY_new())); ok(EC_KEY_set_group(k.get(), g.get())); ok(EC_KEY_generate_key(k.get())); return made(EVP_PKEY_set1_EC_KEY, k.get()); }); });
    def(m, "ec_multiply", FN { return maybe([&] { Group g = group(a[0]); Bn n(bn(a[1])); BnCtx c(some(BN_CTX_secure_new())); Point p(some(EC_POINT_new(g.get()))); ok(EC_POINT_mul(g.get(), p.get(), n.get(), nullptr, nullptr, c.get())); return bytes(octets(g.get(), p.get(), false)); }); });
    def(m, "ec_point", FN { return maybe([&] { Group g = group(a[0]); Point p = point(g.get(), a[1]); return bytes(octets(g.get(), p.get(), false)); }); });       // None: not of the curve
    def(m, "ec_at", FN { return maybe([&] { Group g = group(a[0]); Bn x(bn(a[1])), y(bn(a[2])); Point p(some(EC_POINT_new(g.get()))); ok(EC_POINT_set_affine_coordinates(g.get(), p.get(), x.get(), y.get(), nullptr)); return bytes(octets(g.get(), p.get(), false)); }); });
    def(m, "ec", FN {                               // curve, point, private value or None. A name: what is wrong
        return guard([&]() -> V { Group g = group(a[0]); Point p = point(g.get(), a[1]); Ec k(some(EC_KEY_new())); ok(EC_KEY_set_group(k.get(), g.get()));
            if (!a[2].none()) { Bn n(bn(a[2])); if (EC_KEY_set_private_key(k.get(), n.get()) <= 0) { ERR_clear_error(); return str("private"); } }
            if (EC_KEY_set_public_key(k.get(), p.get()) <= 0) { ERR_clear_error(); return str("public"); } if (!a[2].none() && EC_KEY_check_key(k.get()) <= 0) { ERR_clear_error(); return str("check"); } return made(EVP_PKEY_set1_EC_KEY, k.get()); }); });
    def(m, "ec_parts", FN { return guard([&] { auto k = some(EVP_PKEY_get0_EC_KEY(key(a[0]))); auto g = EC_KEY_get0_group(k); return tuple({bytes(octets(g, EC_KEY_get0_public_key(k), truth(a[1]))), num(EC_KEY_get0_private_key(k))}); }); });
    // DSA
    def(m, "dsa", FN {                              // p, q, g, public, private
        return guard([&] { Dsa r(some(DSA_new())); Bn p(bn(a[0])), q(bn(a[1])), g(bn(a[2])); ok(DSA_set0_pqg(r.get(), p.get(), q.get(), g.get())); p.release(); q.release(); g.release(); if (!a[3].none()) { Bn y(bn(a[3])), x(bn(a[4])); ok(DSA_set0_key(r.get(), y.get(), x.get())); y.release(); x.release(); } return made(EVP_PKEY_set1_DSA, r.get()); }); });
    def(m, "dsa_parameters", FN { int64_t bits = integer(a[0]); return guard([&] { Dsa r(some(DSA_new())); { Unlocked u; ok(DSA_generate_parameters_ex(r.get(), (int)bits, nullptr, 0, nullptr, nullptr, nullptr)); } return made(EVP_PKEY_set1_DSA, r.get()); }); });
    def(m, "dsa_generate", FN { return guard([&] { Dsa r(some(DSAparams_dup(some(EVP_PKEY_get0_DSA(key(a[0])))))); ok(DSA_generate_key(r.get())); return made(EVP_PKEY_set1_DSA, r.get()); }); });
    def(m, "dsa_parts", FN { return guard([&] { auto r = some(EVP_PKEY_get0_DSA(key(a[0]))); return tuple({num(DSA_get0_p(r)), num(DSA_get0_q(r)), num(DSA_get0_g(r)), num(DSA_get0_pub_key(r)), num(DSA_get0_priv_key(r))}); }); });
    // Diffie-Hellman
    def(m, "dh", FN {                               // p, q or None, g, public, private. A private one without the public has it computed
        return guard([&] { Dh r(some(DH_new())); Bn p(bn(a[0])), q(bn(a[1])), g(bn(a[2])); ok(DH_set0_pqg(r.get(), p.get(), q.get(), g.get())); p.release(); q.release(); g.release(); Bn y(bn(a[3])), x(bn(a[4])); bool some_key = y || x, only = x && !y;
            if (some_key) { ok(DH_set0_key(r.get(), y.get(), x.get())); y.release(); x.release(); } if (only) ok(DH_generate_key(r.get())); return made(EVP_PKEY_set1_DH, r.get()); }); });
    def(m, "dh_parameters", FN { int64_t g = integer(a[0]), bits = integer(a[1]); return maybe([&] { Dh r(some(DH_new())); { Unlocked u; ok(DH_generate_parameters_ex(r.get(), (int)bits, (int)g, nullptr)); } return made(EVP_PKEY_set1_DH, r.get()); }); });
    def(m, "dh_generate", FN { return guard([&] { Dh r(some(DHparams_dup(some(EVP_PKEY_get0_DH(key(a[0])))))); ok(DH_generate_key(r.get())); return made(EVP_PKEY_set1_DH, r.get()); }); });
    def(m, "dh_check", FN { ERR_clear_error(); int codes = 0; auto r = EVP_PKEY_get0_DH(key(a[0])); int e; { Unlocked u; e = r ? DH_check(r, &codes) : 0; } ERR_clear_error(); return V::Bool(e > 0 && !codes); });
    def(m, "dh_parts", FN { return guard([&] { auto r = some(EVP_PKEY_get0_DH(key(a[0]))); return tuple({num(DH_get0_p(r)), num(DH_get0_q(r)), num(DH_get0_g(r)), num(DH_get0_pub_key(r)), num(DH_get0_priv_key(r))}); }); });
    def(m, "power", FN { return maybe([&] { Bn g(bn(a[0])), x(bn(a[1])), p(bn(a[2])), r(some(BN_new())); BnCtx c(some(BN_CTX_new())); ok(BN_mod_exp(r.get(), g.get(), x.get(), p.get(), c.get())); return num(r.get()); }); });
    // Keys that are octets: name, private, octets
    def(m, "raw", FN { std::string n = text(a[0]), d = data(a[2]); bool secret = truth(a[1]); return maybe([&] { Key k(some(secret ? EVP_PKEY_new_raw_private_key_ex(nullptr, n.c_str(), nullptr, in(d), d.size()) : EVP_PKEY_new_raw_public_key_ex(nullptr, n.c_str(), nullptr, in(d), d.size()))); return keep(k); }); });
    def(m, "raw_generate", FN { std::string n = text(a[0]); return guard([&] { Key k(some(EVP_PKEY_Q_keygen(nullptr, nullptr, n.c_str()))); return keep(k); }); });
    def(m, "raw_bytes", FN { bool secret = truth(a[1]); return guard([&] { auto k = key(a[0]); return bytes(sized([&](Out o, size_t* n) { return secret ? EVP_PKEY_get_raw_private_key(k, o, n) : EVP_PKEY_get_raw_public_key(k, o, n); })); }); });
    def(m, "has", FN { ERR_clear_error(); std::string n = text(a[0]); KeyCtx c(EVP_PKEY_CTX_new_from_name(nullptr, n.c_str(), nullptr)); bool r = c && EVP_PKEY_keygen_init(c.get()) > 0; ERR_clear_error(); return V::Bool(r); });
    def(m, "seed", FN { std::string n = text(a[0]), d = data(a[1]); return maybe([&] { KeyCtx c(some(EVP_PKEY_CTX_new_from_name(nullptr, n.c_str(), nullptr))); ok(EVP_PKEY_fromdata_init(c.get())); OSSL_PARAM p[2] = {OSSL_PARAM_construct_octet_string("seed", d.data(), d.size()), OSSL_PARAM_END}; EVP_PKEY* k = nullptr; ok(EVP_PKEY_fromdata(c.get(), &k, EVP_PKEY_KEYPAIR, p)); Key o(k); return keep(o); }); });
    def(m, "seed_bytes", FN { return guard([&] { std::string s(64, '\0'); OSSL_PARAM p[2] = {OSSL_PARAM_construct_octet_string("seed", s.data(), s.size()), OSSL_PARAM_END}; ok(EVP_PKEY_get_params(key(a[0]), p)); ok(OSSL_PARAM_modified(p)); s.resize(p[0].return_size); return bytes(s); }); });
    // Keys from passwords in the old formats
    def(m, "chain", FN {                            // digest, password, salt, count, length: blocks that are each the hash of the one before, the password and the salt
        std::string p = data(a[1]), s = data(a[2]); uint64_t count = std::stoull(text(a[3])); size_t want = length(a[4]); return guard([&] { Md md = digest(a[0]); MdCtx c(some(EVP_MD_CTX_new())); std::string r, last; if (!count) throw Fail(); Unlocked u;
            while (r.size() < want) { std::string h(EVP_MAX_MD_SIZE, '\0'); unsigned n = 0; last += p + s; for (uint64_t i = 0; i < count; ++i) { ok(EVP_DigestInit_ex2(c.get(), md.get(), nullptr)); ok(EVP_DigestUpdate(c.get(), last.data(), last.size())); ok(EVP_DigestFinal_ex(c.get(), out(h), &n)); last = h.substr(0, n); } r += last; }
            r.resize(want); return bytes(r); }); });
    def(m, "pkcs12", FN {                           // digest, password as UTF-16 with its zero, salt, kind of key, count, length
        std::string p = data(a[1]), s = data(a[2]); int kind = (int)integer(a[3]); uint64_t count = std::max<uint64_t>(std::stoull(text(a[4])), 1); std::string r(length(a[5]), '\0'); return guard([&] {
            Md md = digest(a[0]); MdCtx c(some(EVP_MD_CTX_new())); size_t v = EVP_MD_get_block_size(md.get()); auto fill = [&](const std::string& x) { std::string o; if (!x.empty()) while (o.size() < (x.size() + v - 1) / v * v) o += x[o.size() % x.size()]; return o; };
            std::string d(v, (char)kind), key = fill(s) + fill(p); size_t at = 0; Unlocked u;
            while (true) { unsigned n = 0; std::string h(EVP_MAX_MD_SIZE, '\0'), x = d + key; for (uint64_t i = 0; i < count; ++i) { ok(EVP_DigestInit_ex2(c.get(), md.get(), nullptr)); ok(EVP_DigestUpdate(c.get(), x.data(), x.size())); ok(EVP_DigestFinal_ex(c.get(), out(h), &n)); x = h.substr(0, n); }
                size_t k = std::min<size_t>(n, r.size() - at); std::memcpy(r.data() + at, h.data(), k); at += k; if (at == r.size()) break;
                for (size_t j = 0; j < key.size(); j += v) { unsigned carry = 1; for (size_t i = v; i-- > 0;) { carry += (unsigned char)key[i + j] + (unsigned char)h[i % n]; key[i + j] = (char)carry; carry >>= 8; } } }
            return bytes(r); }); });
    // Signatures of a digest (elliptic curves, DSA): key, digest, name of the hash for a nonce that depends on them, or None. A list: the errors
    def(m, "sign", FN {
        std::string d = data(a[1]); ERR_clear_error(); try { KeyCtx o = context(key(a[0])); auto c = o.get(); ok(EVP_PKEY_sign_init(c));
#if OPENSSL_VERSION_NUMBER >= 0x30200000L
            if (truth(a[2])) { unsigned kind = a[3].none() ? 0 : 1; if (kind) { Md md = digest(a[3]); ok(EVP_PKEY_CTX_set_signature_md(c, md.get())); } OSSL_PARAM p[2] = {OSSL_PARAM_construct_uint("nonce-type", &kind), OSSL_PARAM_END}; ok(EVP_PKEY_CTX_set_params(c, p)); }
#endif
            std::string r; { Unlocked u; r = sized([&](Out to, size_t* n) { return EVP_PKEY_sign(c, to, n, in(d), d.size()); }); } return bytes(r); } catch (Fail&) { return errors(); } });
    def(m, "verify", FN { std::string s = data(a[1]), d = data(a[2]); bool good = false; guard([&] { KeyCtx c = context(key(a[0])); ok(EVP_PKEY_verify_init(c.get())); Unlocked u; good = EVP_PKEY_verify(c.get(), in(s), s.size(), in(d), d.size()) == 1; return V::Nil(); }); ERR_clear_error(); return V::Bool(good); });
    // Signatures of the whole message: key, message, context, whether the message is its representative
    def(m, "sign_message", FN { std::string d = data(a[1]); return guard([&] { MdCtx c(some(EVP_MD_CTX_new())); EVP_PKEY_CTX* k = nullptr; ok(EVP_DigestSignInit(c.get(), &k, nullptr, nullptr, key(a[0]))); set(k, a[2], truth(a[3])); std::string r; { Unlocked u; r = sized([&](Out to, size_t* n) { return EVP_DigestSign(c.get(), to, n, in(d), d.size()); }); } return bytes(r); }); });
    def(m, "verify_message", FN { std::string s = data(a[1]), d = data(a[2]); bool good = false; guard([&] { MdCtx c(some(EVP_MD_CTX_new())); EVP_PKEY_CTX* k = nullptr; ok(EVP_DigestVerifyInit(c.get(), &k, nullptr, nullptr, key(a[0]))); set(k, a[3], truth(a[4])); Unlocked u; good = EVP_DigestVerify(c.get(), in(s), s.size(), in(d), d.size()) == 1; return V::Nil(); }); ERR_clear_error(); return V::Bool(good); });
    // A secret in common: key, the other's, whether to check that, whether to fill to the full size. None: refused
    def(m, "derive", FN {
        bool refused = false; V v = guard([&] { KeyCtx c = context(key(a[0])); ok(EVP_PKEY_derive_init(c.get())); if (EVP_PKEY_derive_set_peer_ex(c.get(), key(a[1]), truth(a[2])) <= 0) { refused = true; return V::Nil(); }
            size_t n = 0; ok(EVP_PKEY_derive(c.get(), nullptr, &n)); std::string r(n, '\0'); size_t full = n; int e; { Unlocked u; e = EVP_PKEY_derive(c.get(), out(r), &n); } if (e <= 0) { refused = true; return V::Nil(); } r.resize(n); return bytes(std::string(full - n, '\0') + r); });
        ERR_clear_error(); return refused ? V::Nil() : v; });
    def(m, "encapsulate", FN { return maybe([&] { KeyCtx c = context(key(a[0])); ok(EVP_PKEY_encapsulate_init(c.get(), nullptr)); size_t n = 0, k = 0; ok(EVP_PKEY_encapsulate(c.get(), nullptr, &n, nullptr, &k)); std::string x(n, '\0'), s(k, '\0'); ok(EVP_PKEY_encapsulate(c.get(), out(x), &n, out(s), &k)); return tuple({bytes(s), bytes(x)}); }); });
    def(m, "decapsulate", FN { std::string x = data(a[1]); return maybe([&] { KeyCtx c = context(key(a[0])); ok(EVP_PKEY_decapsulate_init(c.get(), nullptr)); std::string s(32, '\0'); size_t n = 32; ok(EVP_PKEY_decapsulate(c.get(), out(s), &n, in(x), x.size())); s.resize(n); return bytes(s); }); });
    // Files of PKCS #12 and #7: what OpenSSL makes of them, which reads BER too
    def(m, "pkcs12_good", FN { std::string d = data(a[0]); return V::Bool(!maybe([&] { P12 p = pkcs12(d); return V::Bool(true); }).none()); });
    def(m, "pkcs12_open", FN {                      // the key, the certificate with its name, the others with theirs. None: refused
        std::string d = data(a[0]), password = text(a[1]); return maybe([&] { P12 p = pkcs12(d); EVP_PKEY* k = nullptr; X509* c = nullptr; STACK_OF(X509)* s = nullptr; int e; { Unlocked u; opened(p.get(), password); e = PKCS12_parse(p.get(), password.c_str(), &k, &c, &s); } Key key(k); Cert cert(c); Certs others(s); ok(e);
            auto one = [](X509* x) { int n = 0; auto t = X509_alias_get0(x, &n); return tuple({bytes(der(i2d_X509, x)), t ? bytes(std::string((const char*)t, n)) : V::Nil()}); }; V secret = V::Nil(); if (key) { Pkcs8 i(some(EVP_PKEY2PKCS8(key.get()))); secret = bytes(der(i2d_PKCS8_PRIV_KEY_INFO, i.get())); }
            std::vector<V> r; for (int i = 0; others && i < sk_X509_num(others.get()); ++i) r.push_back(one(sk_X509_value(others.get(), i))); return tuple({secret, cert ? one(cert.get()) : V::Nil(), list(r)}); }); });
    def(m, "pkcs7_certificates", FN {               // the kind, the certificates or None. None: refused
        std::string d = data(a[0]); return maybe([&] { In i = in(d); P7 p(some(d2i_PKCS7(nullptr, &i, size_of(d)))); auto s = PKCS7_type_is_signed(p.get()) && p->d.sign ? p->d.sign->cert : nullptr; std::vector<V> r;
            for (int j = 0; s && j < sk_X509_num(s); ++j) r.push_back(bytes(der(i2d_X509, sk_X509_value(s, j)))); return tuple({V::Int(OBJ_obj2nid(p->type)), s ? list(r) : V::Nil()}); }); });
    def(m, "pkcs7_verify", FN {                     // DER, PEM or SMIME, the signed data, the message or None, trusted certificates, whether it is text
        std::string kind = text(a[0]), d = data(a[1]), t = a[2].none() ? "" : data(a[2]); std::vector<std::string> certs; for (auto& x : to_vec(a[3])) certs.push_back(data(x)); int flags = truth(a[4]) ? PKCS7_TEXT : 0;
        return guard([&] { Bio b(some(BIO_new_mem_buf(d.data(), size_of(d)))); P7 p(some(kind == "DER" ? d2i_PKCS7_bio(b.get(), nullptr) : kind == "PEM" ? PEM_read_bio_PKCS7(b.get(), nullptr, nullptr, nullptr) : SMIME_read_PKCS7(b.get(), nullptr)));
            Trust s(some(X509_STORE_new())); for (auto& x : certs) { In i = in(x); Cert c(some(d2i_X509(nullptr, &i, size_of(x)))); ok(X509_STORE_add_cert(s.get(), c.get())); } Certs none(some(sk_X509_new_null())); Bio given; if (!a[2].none()) given.reset(some(BIO_new_mem_buf(t.data(), size_of(t))));
            ok(PKCS7_verify(p.get(), none.get(), s.get(), given.get(), nullptr, flags)); return V::Nil(); }); });
    return m;
}
}

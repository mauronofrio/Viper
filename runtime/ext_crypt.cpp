// _crypt: the operations of OpenSSL under pylib/cryptography/hazmat/bindings/_rust, which has the classes and their checks.
#include "ext_crypt.hpp"
#if OPENSSL_VERSION_NUMBER >= 0x30200000L
#include <openssl/thread.h>
#endif
#include <map>
#include <set>
#include <thread>
namespace vp {
using namespace crypt;
#define FN [](const Args& a) -> V
#if OPENSSL_VERSION_NUMBER < 0x40000000L
#pragma GCC diagnostic ignored "-Wdeprecated-declarations"
// Blowfish, CAST5, IDEA, SEED, RC2, RC4 and DES are in a module of OpenSSL that is loaded from a file. The library still has their code: a method that is not one of its own runs it.
EVP_CIPHER* crypt::old_cipher(const std::string& name) {
    static std::map<std::string, EVP_CIPHER*> made; if (auto i = made.find(name); i != made.end()) return i->second;
    static const std::set<std::string> known = {"BF", "CAST5", "IDEA", "SEED", "RC2", "RC4", "DES"}; auto from = known.count(name.substr(0, name.find('-'))) ? EVP_get_cipherbyname(name.c_str()) : nullptr; if (!from || !EVP_CIPHER_meth_get_do_cipher(from)) return nullptr;
    EVP_CIPHER* c = EVP_CIPHER_meth_new(EVP_CIPHER_get_nid(from), EVP_CIPHER_get_block_size(from), EVP_CIPHER_get_key_length(from)); EVP_CIPHER_meth_set_iv_length(c, EVP_CIPHER_get_iv_length(from)); EVP_CIPHER_meth_set_flags(c, EVP_CIPHER_get_flags(from)); EVP_CIPHER_meth_set_impl_ctx_size(c, EVP_CIPHER_impl_ctx_size(from));
    EVP_CIPHER_meth_set_init(c, EVP_CIPHER_meth_get_init(from)); EVP_CIPHER_meth_set_do_cipher(c, EVP_CIPHER_meth_get_do_cipher(from)); EVP_CIPHER_meth_set_cleanup(c, EVP_CIPHER_meth_get_cleanup(from)); EVP_CIPHER_meth_set_ctrl(c, EVP_CIPHER_meth_get_ctrl(from)); return made[name] = c;
}
#else
EVP_CIPHER* crypt::old_cipher(const std::string&) { return nullptr; }
#endif
namespace {
struct Cipher {                                    // by name
    Own<EVP_CIPHER, EVP_CIPHER_free> own; EVP_CIPHER* p;
    explicit Cipher(const std::string& name) : own(EVP_CIPHER_fetch(nullptr, name.c_str(), nullptr)), p(own ? own.get() : old_cipher(name)) {}
    EVP_CIPHER* get() const { return p; }
};
Cipher cipher(const V& name) { Cipher c(text(name)); some(c.p); ERR_clear_error(); return c; }
std::string feed(EVP_CIPHER_CTX* c, const std::string& d, size_t extra) {
    std::string o(d.size() + extra, '\0'); size_t at = 0, n = 0;
    do { size_t k = std::min(d.size() - at, (size_t)1 << 29); int w = 0; ok(EVP_CipherUpdate(c, out(o) + n, &w, in(d) + at, (int)k)); at += k; n += w; } while (at < d.size());
    o.resize(n); return o;
}
}
V mod_crypt() {
    V m = new_module("_crypt", {});
#if OPENSSL_VERSION_NUMBER >= 0x30200000L
    OSSL_set_max_threads(nullptr, std::max<uint64_t>(std::thread::hardware_concurrency(), OSSL_get_max_threads(nullptr)));
#endif
    def(m, "on_error", FN { hook = a[0]; return V::Nil(); });
    def(m, "errors", FN { return errors(); });
    def(m, "last", FN { return last.set() ? last : list({}); });
    def(m, "fail", FN { return callv(hook, last.set() ? last : list({})); });
    def(m, "version", FN { return tuple({V::Int((int64_t)OpenSSL_version_num()), str(OpenSSL_version(OPENSSL_VERSION))}); });
    def(m, "random", FN { return guard([&] { std::string r(length(a[0]), '\0'); ok(RAND_bytes(out(r), size_of(r))); return bytes(r); }); });
    def(m, "overlap", FN {                          // whether two memoryviews without gaps have octets in common
        std::uintptr_t p[2], n[2]; for (int i = 0; i < 2; ++i) { auto v = a[i].as<MemObj>(); n[i] = (std::uintptr_t)v->size1; if (v->flat) n[i] *= (std::uintptr_t)v->n; else for (int64_t d : v->dims) n[i] *= (std::uintptr_t)d; if (!n[i]) return V::Bool(false); p[i] = (std::uintptr_t)v->item(0); }
        return V::Bool(p[0] < p[1] + n[1] && p[1] < p[0] + n[0]); });
    def(m, "same", FN { std::string x = data(a[0]), y = data(a[1]); return V::Bool(x.size() == y.size() && !CRYPTO_memcmp(x.data(), y.data(), x.size())); });
    // hashes
    def(m, "has_hash", FN { ERR_clear_error(); Md d(EVP_MD_fetch(nullptr, text(a[0]).c_str(), nullptr)); ERR_clear_error(); return V::Bool((bool)d); });
    def(m, "hash", FN { return guard([&] { Md d = digest(a[0]); MdCtx c(some(EVP_MD_CTX_new())); ok(EVP_DigestInit_ex2(c.get(), d.get(), nullptr)); return keep(c); }); });
    def(m, "hash_update", FN { return guard([&] { std::string d = data(a[1]); ok(EVP_DigestUpdate(get<EVP_MD_CTX*>(a[0]), d.data(), d.size())); return V::Nil(); }); });
    def(m, "hash_copy", FN { return guard([&] { MdCtx c(some(EVP_MD_CTX_new())); ok(EVP_MD_CTX_copy_ex(c.get(), get<EVP_MD_CTX*>(a[0]))); return keep(c); }); });
    def(m, "hash_end", FN {                         // the length, for those that have any
        return guard([&] { auto c = get<EVP_MD_CTX*>(a[0]); if (!a[1].none()) { std::string r(length(a[1]), '\0'); ok(EVP_DigestFinalXOF(c, out(r), r.size())); return bytes(r); } std::string r(EVP_MAX_MD_SIZE, '\0'); unsigned n = 0; ok(EVP_DigestFinal_ex(c, out(r), &n)); r.resize(n); return bytes(r); }); });
#if OPENSSL_VERSION_NUMBER >= 0x30300000L
    def(m, "hash_squeeze", FN { return guard([&] { std::string r(length(a[1]), '\0'); if (!r.empty()) ok(EVP_DigestSqueeze(get<EVP_MD_CTX*>(a[0]), out(r), r.size())); return bytes(r); }); });
#endif
    // message authentication codes: "HMAC", digest / "CMAC", cipher / "POLY1305", None. None: it cannot be
    def(m, "mac", FN {
        std::string who = text(a[0]), sub = a[1].none() ? "" : text(a[1]), key = data(a[2]);
        return maybe([&] { Mac k(some(EVP_MAC_fetch(nullptr, who.c_str(), nullptr))); MacCtx c(some(EVP_MAC_CTX_new(k.get()))); OSSL_PARAM p[2] = {OSSL_PARAM_END, OSSL_PARAM_END}; if (!sub.empty()) p[0] = OSSL_PARAM_construct_utf8_string(who == "HMAC" ? "digest" : "cipher", sub.data(), 0);
            ok(EVP_MAC_init(c.get(), in(key), key.size(), p)); return keep(c); }); });
    def(m, "mac_update", FN { return guard([&] { std::string d = data(a[1]); ok(EVP_MAC_update(get<EVP_MAC_CTX*>(a[0]), in(d), d.size())); return V::Nil(); }); });
    def(m, "mac_copy", FN { return guard([&] { MacCtx c(some(EVP_MAC_CTX_dup(get<EVP_MAC_CTX*>(a[0])))); return keep(c); }); });
    def(m, "mac_end", FN { return guard([&] { std::string r(EVP_MAX_MD_SIZE, '\0'); size_t n = 0; ok(EVP_MAC_final(get<EVP_MAC_CTX*>(a[0]), out(r), &n, r.size())); r.resize(n); return bytes(r); }); });
    // ciphers
    def(m, "has_cipher", FN { ERR_clear_error(); Cipher d(text(a[0])); ERR_clear_error(); return V::Bool(d.p != nullptr); });
    def(m, "cipher", FN {                           // name, encrypt, key, iv or None. None: the key cannot be used
        std::string key = data(a[2]), iv = a[3].none() ? "" : data(a[3]); int enc = truth(a[1]); V r = guard([&] { Cipher e = cipher(a[0]); CipherCtx c(some(EVP_CIPHER_CTX_new())); ok(EVP_CipherInit_ex2(c.get(), e.get(), nullptr, nullptr, enc, nullptr)); ok(EVP_CIPHER_CTX_set_key_length(c.get(), size_of(key)));
            if (int n = EVP_CIPHER_get_iv_length(e.get()); n && !a[3].none() && n != size_of(iv)) ok(EVP_CIPHER_CTX_ctrl(c.get(), EVP_CTRL_AEAD_SET_IVLEN, size_of(iv), nullptr)); return keep(c); });
        auto c = get<EVP_CIPHER_CTX*>(r); return maybe([&] { ok(EVP_CipherInit_ex2(c, nullptr, in(key), a[3].none() ? nullptr : in(iv), enc, nullptr)); EVP_CIPHER_CTX_set_padding(c, 0); return r; }); });
    def(m, "whole", FN {                            // name, encrypt, key, iv or None, data, with the padding of blocks. None: refused, as with a wrong key
        std::string key = data(a[2]), iv = a[3].none() ? "" : data(a[3]), d = data(a[4]); return maybe([&] { Cipher e = cipher(a[0]); CipherCtx c(some(EVP_CIPHER_CTX_new())); ok(EVP_CipherInit_ex2(c.get(), e.get(), in(key), a[3].none() ? nullptr : in(iv), truth(a[1]), nullptr)); if ((int)key.size() != EVP_CIPHER_CTX_get_key_length(c.get())) throw Fail();
            std::string r = feed(c.get(), d, EVP_MAX_BLOCK_LENGTH), z(EVP_MAX_BLOCK_LENGTH, '\0'); int n = 0; ok(EVP_CipherFinal_ex(c.get(), out(z), &n)); return bytes(r + z.substr(0, n)); }); });
    def(m, "cipher_update", FN { std::string d = data(a[1]); return maybe([&] { auto c = get<EVP_CIPHER_CTX*>(a[0]); return bytes(feed(c, d, EVP_CIPHER_CTX_get_block_size(c))); }); });      // None: refused
    def(m, "cipher_aad", FN { return guard([&] { std::string d = data(a[1]); int n = 0; ok(EVP_CipherUpdate(get<EVP_CIPHER_CTX*>(a[0]), nullptr, &n, in(d), size_of(d))); return V::Nil(); }); });
    def(m, "cipher_end", FN { return maybe([&] { std::string r(EVP_MAX_BLOCK_LENGTH, '\0'); int n = 0; ok(EVP_CipherFinal_ex(get<EVP_CIPHER_CTX*>(a[0]), out(r), &n)); r.resize(n); return bytes(r); }); });
    def(m, "cipher_iv", FN { return guard([&] { std::string iv = data(a[1]); ok(EVP_CipherInit_ex2(get<EVP_CIPHER_CTX*>(a[0]), nullptr, nullptr, in(iv), -1, nullptr)); return V::Nil(); }); });
    def(m, "cipher_sizes", FN { auto c = get<EVP_CIPHER_CTX*>(a[0]); return tuple({V::Int(EVP_CIPHER_CTX_get_block_size(c)), V::Int(EVP_CIPHER_CTX_get_iv_length(c))}); });
    def(m, "cipher_tag", FN { return guard([&] { std::string r(16, '\0'); ok(EVP_CIPHER_CTX_ctrl(get<EVP_CIPHER_CTX*>(a[0]), EVP_CTRL_AEAD_GET_TAG, 16, r.data())); return bytes(r); }); });
    def(m, "cipher_set_tag", FN { return guard([&] { std::string t = data(a[1]); ok(EVP_CIPHER_CTX_ctrl(get<EVP_CIPHER_CTX*>(a[0]), EVP_CTRL_AEAD_SET_TAG, size_of(t), t.data())); return V::Nil(); }); });
    // Encryption with a tag, all at once: name, encrypt, key, nonce or None, data, list of associated data, size of the tag, whether it comes first. None: the tag is wrong.
    def(m, "aead", FN {
        std::string key = data(a[2]), iv = a[3].none() ? "" : data(a[3]), d = data(a[4]); std::vector<std::string> aad; for (auto& x : to_vec(a[5])) { aad.push_back(data(x)); size_of(aad.back()); } bool enc = truth(a[1]), nonce = !a[3].none(), first = truth(a[7]); size_t tn = length(a[6]); size_of(d);
        bool wrong = false; std::string r; V v = guard([&] {
            Cipher e = cipher(a[0]); bool ccm = EVP_CIPHER_get_mode(e.get()) == EVP_CIPH_CCM_MODE; Unlocked u; CipherCtx p(some(EVP_CIPHER_CTX_new())); auto c = p.get(); int n = 0; std::string tag; if (!enc) { tag = first ? d.substr(0, tn) : d.substr(d.size() - tn); d = first ? d.substr(tn) : d.substr(0, d.size() - tn); }
            ok(EVP_CipherInit_ex2(c, e.get(), nullptr, nullptr, enc, nullptr)); if (nonce) ok(EVP_CIPHER_CTX_ctrl(c, EVP_CTRL_AEAD_SET_IVLEN, (int)iv.size(), nullptr)); if (!enc) ok(EVP_CIPHER_CTX_ctrl(c, EVP_CTRL_AEAD_SET_TAG, (int)tn, tag.data())); else if (ccm) ok(EVP_CIPHER_CTX_ctrl(c, EVP_CTRL_AEAD_SET_TAG, (int)tn, nullptr));
            ok(EVP_CipherInit_ex2(c, nullptr, in(key), nonce ? in(iv) : nullptr, enc, nullptr)); if (ccm) ok(EVP_CipherUpdate(c, nullptr, &n, nullptr, (int)d.size()));
            for (auto& x : aad) ok(EVP_CipherUpdate(c, nullptr, &n, in(x), (int)x.size()));
            try { r = feed(c, d, 32); if (!ccm) { unsigned char b[32]; ok(EVP_CipherFinal_ex(c, b, &n)); r.append((char*)b, n); } } catch (Fail&) { if (enc) throw; wrong = true; return V::Nil(); }
            if (enc) { tag.assign(tn, '\0'); ok(EVP_CIPHER_CTX_ctrl(c, EVP_CTRL_AEAD_GET_TAG, (int)tn, tag.data())); r = first ? tag + r : r + tag; } return V::Nil(); });
        ERR_clear_error(); return wrong ? V::Nil() : bytes(r); });
    // AES key wrap (RFC 3394): encrypt, key, first 8 bytes, the rest. The new first 8 bytes and the rest, together
    def(m, "wrap", FN { return guard([&] {
        std::string key = data(a[1]), h = data(a[2]), r = data(a[3]); bool enc = truth(a[0]); Cipher e(key.size() == 16 ? "AES-128-ECB" : key.size() == 24 ? "AES-192-ECB" : "AES-256-ECB"); some(e.p); CipherCtx c(some(EVP_CIPHER_CTX_new())); ok(EVP_CipherInit_ex2(c.get(), e.get(), in(key), nullptr, enc, nullptr)); EVP_CIPHER_CTX_set_padding(c.get(), 0);
        uint64_t n = r.size() / 8; unsigned char b[16], o[32]; int w; auto mix = [](unsigned char* p, uint64_t t) { for (int i = 7; t; --i, t >>= 8) p[i] ^= (unsigned char)t; }; std::memcpy(b, h.data(), 8);
        if (n == 1) { std::memcpy(b + 8, r.data(), 8); ok(EVP_CipherUpdate(c.get(), o, &w, b, 16)); return bytes(std::string((char*)o, 16)); }
        for (uint64_t k = 0; k < 6 * n; ++k) { uint64_t t = enc ? k + 1 : 6 * n - k; char* q = r.data() + (t - 1) % n * 8; if (!enc) mix(b, t); std::memcpy(b + 8, q, 8); ok(EVP_CipherUpdate(c.get(), o, &w, b, 16)); std::memcpy(b, o, 8); if (enc) mix(b, t); std::memcpy(q, o + 8, 8); }
        return bytes(std::string((char*)b, 8) + r); }); });
    // keys from passwords. None: not enough memory
    def(m, "pbkdf2", FN { std::string d = text(a[0]), p = data(a[1]), s = data(a[2]), r(length(a[4]), '\0'); int64_t n = integer(a[3]); if (n > INT_MAX) raise(E_OverflowError, "Python int too large to convert to C int");
        return guard([&] { Md k = digest(a[0]); { Unlocked u; ok(PKCS5_PBKDF2_HMAC(p.data(), size_of(p), in(s), size_of(s), (int)n, k.get(), size_of(r), out(r))); } return bytes(r); }); });
    def(m, "scrypt", FN { std::string p = data(a[0]), s = data(a[1]), r(length(a[5]), '\0'); uint64_t n = integer(a[2]), b = integer(a[3]), l = integer(a[4]);
        return maybe([&] { { Unlocked u; ok(EVP_PBE_scrypt(p.data(), p.size(), in(s), s.size(), n, b, l, SIZE_MAX / 2, out(r), r.size())); } return bytes(r); }); });
    def(m, "argon2", FN {                           // variant, password, salt, associated data, secret, iterations, lanes, memory, length
        std::string who = text(a[0]), p = data(a[1]), s = data(a[2]), ad = a[3].none() ? "" : data(a[3]), key = a[4].none() ? "" : data(a[4]), r(length(a[8]), '\0'); uint32_t it = (uint32_t)integer(a[5]), lanes = (uint32_t)integer(a[6]), mem = (uint32_t)integer(a[7]);
        static std::mutex one;                      // the threads of OpenSSL are counted for the whole program
        return maybe([&] { Kdf k(some(EVP_KDF_fetch(nullptr, who.c_str(), nullptr))); KdfCtx c(some(EVP_KDF_CTX_new(k.get()))); uint32_t threads = lanes; std::vector<OSSL_PARAM> q; auto oct = [&](const char* n, std::string& v) { q.push_back(OSSL_PARAM_construct_octet_string(n, v.data(), v.size())); }; auto num = [&](const char* n, uint32_t& v) { q.push_back(OSSL_PARAM_construct_uint32(n, &v)); };
            oct("pass", p); oct("salt", s); if (!a[3].none()) oct("ad", ad); if (!a[4].none()) oct("secret", key); num("iter", it); num("lanes", lanes); num("memcost", mem); if (lanes > 1) num("threads", threads); q.push_back(OSSL_PARAM_END);
            { Unlocked u; std::unique_lock<std::mutex> l(one, std::defer_lock); if (lanes > 1) l.lock(); ok(EVP_KDF_derive(c.get(), out(r), r.size(), q.data())); } return bytes(r); }); });
    return m;
}
}

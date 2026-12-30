// Shared by the extensions over OpenSSL that cryptography uses (ext_crypt.cpp, ext_ckeys.cpp).
#pragma once
#include "ossl_win.hpp"
#include "viper_ext.hpp"
#include <openssl/core_names.h>
#include <openssl/crypto.h>
#include <openssl/err.h>
#include <openssl/evp.h>
#include <openssl/kdf.h>
#include <openssl/params.h>
#include <openssl/rand.h>
#include <climits>
namespace vp::crypt {
using namespace ext;
typedef const unsigned char* In; typedef unsigned char* Out;
inline In in(const std::string& s) { return (In)s.data(); }
inline Out out(std::string& s) { return (Out)s.data(); }
struct Fail {};                                    // OpenSSL refused: its errors are in its queue
inline void ok(int64_t r) { if (r <= 0) throw Fail(); }
template <class T> T* some(T* p) { if (!p) throw Fail(); return p; }
template <class T, void (*F)(T*)> struct Free { void operator()(T* p) const { F(p); } };
template <class T, void (*F)(T*)> using Own = std::unique_ptr<T, Free<T, F>>;
typedef Own<EVP_MD, EVP_MD_free> Md; typedef Own<EVP_MD_CTX, EVP_MD_CTX_free> MdCtx; typedef Own<EVP_MAC, EVP_MAC_free> Mac; typedef Own<EVP_MAC_CTX, EVP_MAC_CTX_free> MacCtx;
typedef Own<EVP_CIPHER_CTX, EVP_CIPHER_CTX_free> CipherCtx; typedef Own<EVP_KDF, EVP_KDF_free> Kdf; typedef Own<EVP_KDF_CTX, EVP_KDF_CTX_free> KdfCtx;
inline V hook;                                            // raises InternalError for a list of (code, library, reason, text, whole text)
inline V errors() {
    std::vector<V> r; const char *file, *func, *d; int line, fl; auto s = [](const char* x) { return std::string(x ? x : ""); };
    while (unsigned long e = ERR_get_error_all(&file, &line, &func, &d, &fl)) { const char* t = ERR_reason_error_string(e); char code[16]; std::snprintf(code, sizeof code, "%08lX", e);
        r.push_back(tuple({V::Int((int64_t)e), V::Int(ERR_GET_LIB(e)), V::Int(ERR_GET_REASON(e)), bytes(s(t)), str("error:" + std::string(code) + ":" + s(ERR_lib_error_string(e)) + ":" + s(func) + ":" + s(t) + ":" + s(file) + ":" + std::to_string(line) + ":" + (fl & ERR_TXT_STRING ? s(d) : ""))})); }
    return list(r);
}
template <class F> V guard(F f) { ERR_clear_error(); try { return f(); } catch (Fail&) { callv(hook, errors()); return V::Nil(); } }
inline V last;                                            // the errors of what was refused last
template <class F> V maybe(F f) { ERR_clear_error(); try { return f(); } catch (Fail&) { last = errors(); return V::Nil(); } }      // None: refused
template <class T, void (*F)(T*)> V keep(Own<T, F>& p) { return handle<T*>(p.release(), F); }
inline int size_of(const std::string& s) { if (s.size() > INT_MAX) raise(E_OverflowError, "Data or associated data too long. Max 2**31 - 1 bytes"); return (int)s.size(); }
inline size_t length(const V& v) { int64_t n = integer(v); if (n < 0) raise(E_OverflowError, "can't convert negative int to unsigned"); if ((uint64_t)n > (uint64_t)1 << 40) raise(E_MemoryError, ""); return (size_t)n; }
EVP_CIPHER* old_cipher(const std::string& name);           // one that OpenSSL has only in its code of old, or null (ext_crypt.cpp)
inline Md digest(const V& name) { return Md(some(EVP_MD_fetch(nullptr, text(name).c_str(), nullptr))); }
}

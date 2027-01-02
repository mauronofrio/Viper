// _ossl: the functions and constants of OpenSSL that cryptography shows to pyOpenSSL, by name, for pylib/_pyopenssl_ffi.py to call as cffi would.
// Made from the declarations in cryptography's sources (Copyright (c) its contributors, Apache-2.0 or BSD-3-Clause).
#include "viper_ext.hpp"
#ifdef _WIN32
#include <winsock2.h>
#else
#include <sys/time.h>
#endif
#include <openssl/asn1.h>
#include <openssl/bio.h>
#include <openssl/bn.h>
#include <openssl/crypto.h>
#include <openssl/dh.h>
#include <openssl/dsa.h>
#include <openssl/ec.h>
#include <openssl/err.h>
#include <openssl/evp.h>
#include <openssl/obj_mac.h>
#include <openssl/objects.h>
#include <openssl/opensslv.h>
#include <openssl/pem.h>
#include <openssl/rand.h>
#include <openssl/rsa.h>
#include <openssl/ssl.h>
#include <openssl/x509.h>
#include <openssl/x509_vfy.h>
#include <openssl/x509v3.h>
#pragma GCC diagnostic ignored "-Wdeprecated-declarations"
#pragma GCC diagnostic ignored "-Wcast-function-type"
namespace vp {
using namespace ext;
namespace {
struct P { void* p; template <class T> operator T*() const { return (T*)p; } };       // any pointer: many of these names are macros, and every OpenSSL has its own idea of const
long Cryptography_DTLSv1_get_timeout(SSL* s, time_t* seconds, long* micro) { struct timeval t = {}; long r = DTLSv1_get_timeout(s, &t); if (r == 1) { *seconds = t.tv_sec; *micro = t.tv_usec; } return r; }
SSL_SESSION* Cryptography_SSL_SESSION_new() { return SSL_SESSION_new(); }
struct Func { const char *name, *type; void* at; };
#define F(type, name, ...) {#name, type, (void*)+__VA_ARGS__},
const Func functions[] = {
    F("const unsigned char * (const ASN1_STRING *)", ASN1_STRING_get0_data, [](P a0) -> const void* { return (const void*)ASN1_STRING_get0_data(a0); })
    F("void (ASN1_INTEGER *)", ASN1_INTEGER_free, [](P a0) -> void { ASN1_INTEGER_free(a0); })
    F("ASN1_TIME * ()", ASN1_TIME_new, []() -> const void* { return (const void*)ASN1_TIME_new(); })
    F("void (ASN1_TIME *)", ASN1_TIME_free, [](P a0) -> void { ASN1_TIME_free(a0); })
    F("int (ASN1_TIME *, const char *)", ASN1_TIME_set_string, [](P a0, P a1) -> int { return (int)ASN1_TIME_set_string(a0, a1); })
    F("void (ASN1_GENERALIZEDTIME *)", ASN1_GENERALIZEDTIME_free, [](P a0) -> void { ASN1_GENERALIZEDTIME_free(a0); })
    F("int (const ASN1_STRING *)", ASN1_STRING_type, [](P a0) -> int { return (int)ASN1_STRING_type(a0); })
    F("int (unsigned char **, const ASN1_STRING *)", ASN1_STRING_to_UTF8, [](P a0, P a1) -> int { return (int)ASN1_STRING_to_UTF8(a0, a1); })
    F("ASN1_GENERALIZEDTIME * (const ASN1_TIME *, ASN1_GENERALIZEDTIME **)", ASN1_TIME_to_generalizedtime, [](P a0, P a1) -> const void* { return (const void*)ASN1_TIME_to_generalizedtime(a0, a1); })
    F("int (ASN1_STRING *)", ASN1_STRING_length, [](P a0) -> int { return (int)ASN1_STRING_length(a0); })
    F("BIGNUM * (ASN1_INTEGER *, BIGNUM *)", ASN1_INTEGER_to_BN, [](P a0, P a1) -> const void* { return (const void*)ASN1_INTEGER_to_BN(a0, a1); })
    F("ASN1_INTEGER * (BIGNUM *, ASN1_INTEGER *)", BN_to_ASN1_INTEGER, [](P a0, P a1) -> const void* { return (const void*)BN_to_ASN1_INTEGER(a0, a1); })
    F("BIGNUM * ()", BN_new, []() -> const void* { return (const void*)BN_new(); })
    F("void (BIGNUM *)", BN_free, [](P a0) -> void { BN_free(a0); })
    F("int (BIGNUM *, const BIGNUM *)", BN_rand_range, [](P a0, P a1) -> int { return (int)BN_rand_range(a0, a1); })
    F("int (BIGNUM *, BN_ULONG)", BN_set_word, [](P a0, BN_ULONG a1) -> int { return (int)BN_set_word(a0, a1); })
    F("char * (const BIGNUM *)", BN_bn2hex, [](P a0) -> const void* { return (const void*)BN_bn2hex(a0); })
    F("int (BIGNUM **, const char *)", BN_hex2bn, [](P a0, P a1) -> int { return (int)BN_hex2bn(a0, a1); })
    F("int (BIGNUM *, int, int, const BIGNUM *, const BIGNUM *, BN_GENCB *)", BN_generate_prime_ex, [](P a0, int a1, int a2, P a3, P a4, P a5) -> int { return (int)BN_generate_prime_ex(a0, a1, a2, a3, a4, a5); })
    F("int (const BIGNUM *, int, BN_CTX *, BN_GENCB *)", BN_is_prime_ex, [](P a0, int a1, P a2, P a3) -> int { return (int)BN_is_prime_ex(a0, a1, a2, a3); })
    F("int (int)", BN_prime_checks_for_size, [](int a0) -> int { return (int)BN_prime_checks_for_size(a0); })
    F("int (BIO *)", BIO_free, [](P a0) -> int { return (int)BIO_free(a0); })
    F("BIO * (const char *, const char *)", BIO_new_file, [](P a0, P a1) -> const void* { return (const void*)BIO_new_file(a0, a1); })
    F("int (BIO *, void *, int)", BIO_read, [](P a0, P a1, int a2) -> int { return (int)BIO_read(a0, a1, a2); })
    F("int (BIO *, const void *, int)", BIO_write, [](P a0, P a1, int a2) -> int { return (int)BIO_write(a0, a1, a2); })
    F("BIO * (BIO_METHOD *)", BIO_new, [](P a0) -> const void* { return (const void*)BIO_new(a0); })
    F("const BIO_METHOD * ()", BIO_s_mem, []() -> const void* { return (const void*)BIO_s_mem(); })
    F("BIO * (const void *, int)", BIO_new_mem_buf, [](P a0, int a1) -> const void* { return (const void*)BIO_new_mem_buf(a0, a1); })
    F("long (BIO *, int)", BIO_set_mem_eof_return, [](P a0, int a1) -> long { return (long)BIO_set_mem_eof_return(a0, a1); })
    F("long (BIO *, char **)", BIO_get_mem_data, [](P a0, P a1) -> long { return (long)BIO_get_mem_data(a0, a1); })
    F("int (BIO *)", BIO_should_read, [](P a0) -> int { return (int)BIO_should_read(a0); })
    F("int (BIO *)", BIO_should_write, [](P a0) -> int { return (int)BIO_should_write(a0); })
    F("int (BIO *)", BIO_should_io_special, [](P a0) -> int { return (int)BIO_should_io_special(a0); })
    F("int (BIO *)", BIO_should_retry, [](P a0) -> int { return (int)BIO_should_retry(a0); })
    F("BIO_ADDR * ()", BIO_ADDR_new, []() -> const void* { return (const void*)BIO_ADDR_new(); })
    F("void (BIO_ADDR *)", BIO_ADDR_free, [](P a0) -> void { BIO_ADDR_free(a0); })
    F("void ()", OPENSSL_cleanup, []() -> void { OPENSSL_cleanup(); })
    F("unsigned long ()", OpenSSL_version_num, []() -> unsigned long { return (unsigned long)OpenSSL_version_num(); })
    F("const char * (int)", OpenSSL_version, [](int a0) -> const void* { return (const void*)OpenSSL_version(a0); })
    F("void (void *)", OPENSSL_free, [](P a0) -> void { OPENSSL_free(a0); })
    F("void (DH *)", DH_free, [](P a0) -> void { DH_free(a0); })
    F("int (DSA *)", DSA_generate_key, [](P a0) -> int { return (int)DSA_generate_key(a0); })
    F("DSA * ()", DSA_new, []() -> const void* { return (const void*)DSA_new(); })
    F("void (DSA *)", DSA_free, [](P a0) -> void { DSA_free(a0); })
    F("int (DSA *, int, unsigned char *, int, int *, unsigned long *, BN_GENCB *)", DSA_generate_parameters_ex, [](P a0, int a1, P a2, int a3, P a4, P a5, P a6) -> int { return (int)DSA_generate_parameters_ex(a0, a1, a2, a3, a4, a5, a6); })
    F("size_t (EC_builtin_curve *, size_t)", EC_get_builtin_curves, [](P a0, size_t a1) -> size_t { return (size_t)EC_get_builtin_curves(a0, a1); })
    F("void (EC_KEY *)", EC_KEY_free, [](P a0) -> void { EC_KEY_free(a0); })
    F("EC_KEY * (int)", EC_KEY_new_by_curve_name, [](int a0) -> const void* { return (const void*)EC_KEY_new_by_curve_name(a0); })
    F("const char * (unsigned long)", ERR_lib_error_string, [](unsigned long a0) -> const void* { return (const void*)ERR_lib_error_string(a0); })
    F("const char * (unsigned long)", ERR_func_error_string, [](unsigned long a0) -> const void* { return (const void*)ERR_func_error_string(a0); })
    F("const char * (unsigned long)", ERR_reason_error_string, [](unsigned long a0) -> const void* { return (const void*)ERR_reason_error_string(a0); })
    F("unsigned long ()", ERR_get_error, []() -> unsigned long { return (unsigned long)ERR_get_error(); })
    F("unsigned long ()", ERR_peek_error, []() -> unsigned long { return (unsigned long)ERR_peek_error(); })
    F("void ()", ERR_clear_error, []() -> void { ERR_clear_error(); })
    F("void (int, int, int, const char *, int)", ERR_put_error, [](int a0, int a1, int a2, P a3, int a4) -> void { ERR_put_error(a0, a1, a2, a3, a4); })
    F("int (unsigned long)", ERR_GET_REASON, [](unsigned long a0) -> int { return (int)ERR_GET_REASON(a0); })
    F("const EVP_CIPHER * (const char *)", EVP_get_cipherbyname, [](P a0) -> const void* { return (const void*)EVP_get_cipherbyname(a0); })
    F("const EVP_MD * (const char *)", EVP_get_digestbyname, [](P a0) -> const void* { return (const void*)EVP_get_digestbyname(a0); })
    F("EVP_PKEY * ()", EVP_PKEY_new, []() -> const void* { return (const void*)EVP_PKEY_new(); })
    F("void (EVP_PKEY *)", EVP_PKEY_free, [](P a0) -> void { EVP_PKEY_free(a0); })
    F("int (int)", EVP_PKEY_type, [](int a0) -> int { return (int)EVP_PKEY_type(a0); })
    F("RSA * (EVP_PKEY *)", EVP_PKEY_get1_RSA, [](P a0) -> const void* { return (const void*)EVP_PKEY_get1_RSA(a0); })
    F("int (EVP_PKEY *, DSA *)", EVP_PKEY_set1_DSA, [](P a0, P a1) -> int { return (int)EVP_PKEY_set1_DSA(a0, a1); })
    F("int (const EVP_PKEY *)", EVP_PKEY_id, [](P a0) -> int { return (int)EVP_PKEY_id(a0); })
    F("int (const EVP_PKEY *)", EVP_PKEY_bits, [](P a0) -> int { return (int)EVP_PKEY_bits(a0); })
    F("int (EVP_PKEY *, RSA *)", EVP_PKEY_assign_RSA, [](P a0, P a1) -> int { return (int)EVP_PKEY_assign_RSA(a0, a1); })
    F("const char * (int)", OBJ_nid2ln, [](int a0) -> const void* { return (const void*)OBJ_nid2ln(a0); })
    F("const char * (int)", OBJ_nid2sn, [](int a0) -> const void* { return (const void*)OBJ_nid2sn(a0); })
    F("int (const ASN1_OBJECT *)", OBJ_obj2nid, [](P a0) -> int { return (int)OBJ_obj2nid(a0); })
    F("int (const char *)", OBJ_txt2nid, [](P a0) -> int { return (int)OBJ_txt2nid(a0); })
    F("X509 * (BIO *, X509 **, pem_password_cb *, void *)", PEM_read_bio_X509, [](P a0, P a1, P a2, P a3) -> const void* { return (const void*)PEM_read_bio_X509(a0, a1, a2, a3); })
    F("int (BIO *, X509 *)", PEM_write_bio_X509, [](P a0, P a1) -> int { return (int)PEM_write_bio_X509(a0, a1); })
    F("int (BIO *, EVP_PKEY *, const EVP_CIPHER *, unsigned char *, int, pem_password_cb *, void *)", PEM_write_bio_PrivateKey, [](P a0, P a1, P a2, P a3, int a4, P a5, P a6) -> int { return (int)PEM_write_bio_PrivateKey(a0, a1, a2, a3, a4, a5, a6); })
    F("EVP_PKEY * (BIO *, EVP_PKEY **, pem_password_cb *, void *)", PEM_read_bio_PrivateKey, [](P a0, P a1, P a2, P a3) -> const void* { return (const void*)PEM_read_bio_PrivateKey(a0, a1, a2, a3); })
    F("DH * (BIO *, DH **, pem_password_cb *, void *)", PEM_read_bio_DHparams, [](P a0, P a1, P a2, P a3) -> const void* { return (const void*)PEM_read_bio_DHparams(a0, a1, a2, a3); })
    F("EVP_PKEY * (BIO *, EVP_PKEY **, pem_password_cb *, void *)", PEM_read_bio_PUBKEY, [](P a0, P a1, P a2, P a3) -> const void* { return (const void*)PEM_read_bio_PUBKEY(a0, a1, a2, a3); })
    F("int (BIO *, EVP_PKEY *)", PEM_write_bio_PUBKEY, [](P a0, P a1) -> int { return (int)PEM_write_bio_PUBKEY(a0, a1); })
    F("void (const void *, int, double)", RAND_add, [](P a0, int a1, double a2) -> void { RAND_add(a0, a1, a2); })
    F("int ()", RAND_status, []() -> int { return (int)RAND_status(); })
    F("RSA * ()", RSA_new, []() -> const void* { return (const void*)RSA_new(); })
    F("void (RSA *)", RSA_free, [](P a0) -> void { RSA_free(a0); })
    F("int (RSA *, int, BIGNUM *, BN_GENCB *)", RSA_generate_key_ex, [](P a0, int a1, P a2, P a3) -> int { return (int)RSA_generate_key_ex(a0, a1, a2, a3); })
    F("int (const RSA *)", RSA_check_key, [](P a0) -> int { return (int)RSA_check_key(a0); })
    F("int (BIO *, const RSA *, int)", RSA_print, [](P a0, P a1, int a2) -> int { return (int)RSA_print(a0, a1, a2); })
    F("const char * (const SSL *)", SSL_state_string_long, [](P a0) -> const void* { return (const void*)SSL_state_string_long(a0); })
    F("SSL_SESSION * (SSL *)", SSL_get1_session, [](P a0) -> const void* { return (const void*)SSL_get1_session(a0); })
    F("int (SSL *, SSL_SESSION *)", SSL_set_session, [](P a0, P a1) -> int { return (int)SSL_set_session(a0, a1); })
    F("int (const SSL *)", SSL_session_reused, [](P a0) -> int { return (int)SSL_session_reused(a0); })
    F("SSL * (SSL_CTX *)", SSL_new, [](P a0) -> const void* { return (const void*)SSL_new(a0); })
    F("void (SSL *)", SSL_free, [](P a0) -> void { SSL_free(a0); })
    F("int (SSL *, int)", SSL_set_fd, [](P a0, int a1) -> int { return (int)SSL_set_fd(a0, a1); })
    F("SSL_CTX * (SSL *, SSL_CTX *)", SSL_set_SSL_CTX, [](P a0, P a1) -> const void* { return (const void*)SSL_set_SSL_CTX(a0, a1); })
    F("void (SSL *, BIO *, BIO *)", SSL_set_bio, [](P a0, P a1, P a2) -> void { SSL_set_bio(a0, a1, a2); })
    F("void (SSL *)", SSL_set_connect_state, [](P a0) -> void { SSL_set_connect_state(a0); })
    F("void (SSL *)", SSL_set_accept_state, [](P a0) -> void { SSL_set_accept_state(a0); })
    F("void (SSL *, int)", SSL_set_shutdown, [](P a0, int a1) -> void { SSL_set_shutdown(a0, a1); })
    F("int (const SSL *)", SSL_get_shutdown, [](P a0) -> int { return (int)SSL_get_shutdown(a0); })
    F("int (const SSL *)", SSL_pending, [](P a0) -> int { return (int)SSL_pending(a0); })
    F("int (SSL *, const void *, int)", SSL_write, [](P a0, P a1, int a2) -> int { return (int)SSL_write(a0, a1, a2); })
    F("int (SSL *, void *, int)", SSL_read, [](P a0, P a1, int a2) -> int { return (int)SSL_read(a0, a1, a2); })
    F("int (SSL *, void *, int)", SSL_peek, [](P a0, P a1, int a2) -> int { return (int)SSL_peek(a0, a1, a2); })
    F("X509 * (const SSL *)", SSL_get_certificate, [](P a0) -> const void* { return (const void*)SSL_get_certificate(a0); })
    F("X509 * (const SSL *)", SSL_get_peer_certificate, [](P a0) -> const void* { return (const void*)SSL_get_peer_certificate(a0); })
    F("int ()", SSL_get_ex_data_X509_STORE_CTX_idx, []() -> int { return (int)SSL_get_ex_data_X509_STORE_CTX_idx(); })
    F("void (SSL *, int, int (*)(int, X509_STORE_CTX *))", SSL_set_verify, [](P a0, int a1, P a2) -> void { SSL_set_verify(a0, a1, a2); })
    F("int (const SSL *)", SSL_get_verify_mode, [](P a0) -> int { return (int)SSL_get_verify_mode(a0); })
    F("long (SSL *)", SSL_get_extms_support, [](P a0) -> long { return (long)SSL_get_extms_support(a0); })
    F("X509_VERIFY_PARAM * (SSL *)", SSL_get0_param, [](P a0) -> const void* { return (const void*)SSL_get0_param(a0); })
    F("X509_VERIFY_PARAM * (SSL_CTX *)", SSL_CTX_get0_param, [](P a0) -> const void* { return (const void*)SSL_CTX_get0_param(a0); })
    F("Cryptography_STACK_OF_X509 * (const SSL *)", SSL_get_peer_cert_chain, [](P a0) -> const void* { return (const void*)SSL_get_peer_cert_chain(a0); })
    F("Cryptography_STACK_OF_X509 * (const SSL *)", SSL_get0_verified_chain, [](P a0) -> const void* { return (const void*)SSL_get0_verified_chain(a0); })
    F("Cryptography_STACK_OF_X509_NAME * (const SSL *)", SSL_get_client_CA_list, [](P a0) -> const void* { return (const void*)SSL_get_client_CA_list(a0); })
    F("int (const SSL *, int)", SSL_get_error, [](P a0, int a1) -> int { return (int)SSL_get_error(a0, a1); })
    F("long (const SSL *)", SSL_get_verify_result, [](P a0) -> long { return (long)SSL_get_verify_result(a0); })
    F("int (SSL *)", SSL_do_handshake, [](P a0) -> int { return (int)SSL_do_handshake(a0); })
    F("int (SSL *)", SSL_shutdown, [](P a0) -> int { return (int)SSL_shutdown(a0); })
    F("int (SSL *)", SSL_renegotiate, [](P a0) -> int { return (int)SSL_renegotiate(a0); })
    F("int (SSL *)", SSL_renegotiate_pending, [](P a0) -> int { return (int)SSL_renegotiate_pending(a0); })
    F("const char * (const SSL *, int)", SSL_get_cipher_list, [](P a0, int a1) -> const void* { return (const void*)SSL_get_cipher_list(a0, a1); })
    F("int (SSL *, X509 *)", SSL_use_certificate, [](P a0, P a1) -> int { return (int)SSL_use_certificate(a0, a1); })
    F("int (SSL *, EVP_PKEY *)", SSL_use_PrivateKey, [](P a0, P a1) -> int { return (int)SSL_use_PrivateKey(a0, a1); })
    F("void (SSL_CTX *)", SSL_CTX_free, [](P a0) -> void { SSL_CTX_free(a0); })
    F("long (SSL_CTX *, long)", SSL_CTX_set_timeout, [](P a0, long a1) -> long { return (long)SSL_CTX_set_timeout(a0, a1); })
    F("int (SSL_CTX *)", SSL_CTX_set_default_verify_paths, [](P a0) -> int { return (int)SSL_CTX_set_default_verify_paths(a0); })
    F("void (SSL_CTX *, int, int (*)(int, X509_STORE_CTX *))", SSL_CTX_set_verify, [](P a0, int a1, P a2) -> void { SSL_CTX_set_verify(a0, a1, a2); })
    F("void (SSL_CTX *, int)", SSL_CTX_set_verify_depth, [](P a0, int a1) -> void { SSL_CTX_set_verify_depth(a0, a1); })
    F("int (const SSL_CTX *)", SSL_CTX_get_verify_mode, [](P a0) -> int { return (int)SSL_CTX_get_verify_mode(a0); })
    F("int (const SSL_CTX *)", SSL_CTX_get_verify_depth, [](P a0) -> int { return (int)SSL_CTX_get_verify_depth(a0); })
    F("int (SSL_CTX *, const char *)", SSL_CTX_set_cipher_list, [](P a0, P a1) -> int { return (int)SSL_CTX_set_cipher_list(a0, a1); })
    F("int (SSL_CTX *, const char *, const char *)", SSL_CTX_load_verify_locations, [](P a0, P a1, P a2) -> int { return (int)SSL_CTX_load_verify_locations(a0, a1, a2); })
    F("void (SSL_CTX *, pem_password_cb *)", SSL_CTX_set_default_passwd_cb, [](P a0, P a1) -> void { SSL_CTX_set_default_passwd_cb(a0, a1); })
    F("int (SSL_CTX *, X509 *)", SSL_CTX_use_certificate, [](P a0, P a1) -> int { return (int)SSL_CTX_use_certificate(a0, a1); })
    F("int (SSL_CTX *, const char *, int)", SSL_CTX_use_certificate_file, [](P a0, P a1, int a2) -> int { return (int)SSL_CTX_use_certificate_file(a0, a1, a2); })
    F("int (SSL_CTX *, const char *)", SSL_CTX_use_certificate_chain_file, [](P a0, P a1) -> int { return (int)SSL_CTX_use_certificate_chain_file(a0, a1); })
    F("int (SSL_CTX *, EVP_PKEY *)", SSL_CTX_use_PrivateKey, [](P a0, P a1) -> int { return (int)SSL_CTX_use_PrivateKey(a0, a1); })
    F("int (SSL_CTX *, const char *, int)", SSL_CTX_use_PrivateKey_file, [](P a0, P a1, int a2) -> int { return (int)SSL_CTX_use_PrivateKey_file(a0, a1, a2); })
    F("int (const SSL_CTX *)", SSL_CTX_check_private_key, [](P a0) -> int { return (int)SSL_CTX_check_private_key(a0); })
    F("void (SSL_CTX *, int (*)(SSL *, unsigned char *, unsigned int *))", SSL_CTX_set_cookie_generate_cb, [](P a0, P a1) -> void { SSL_CTX_set_cookie_generate_cb(a0, a1); })
    F("void (SSL_CTX *, int (*)(SSL *, const unsigned char *, unsigned int))", SSL_CTX_set_cookie_verify_cb, [](P a0, P a1) -> void { SSL_CTX_set_cookie_verify_cb(a0, a1); })
    F("int (SSL_CTX *, const char *)", SSL_CTX_use_psk_identity_hint, [](P a0, P a1) -> int { return (int)SSL_CTX_use_psk_identity_hint(a0, a1); })
    F("void (SSL_CTX *, unsigned int (*)(SSL *, const char *, unsigned char *, unsigned int))", SSL_CTX_set_psk_server_callback, [](P a0, P a1) -> void { SSL_CTX_set_psk_server_callback(a0, a1); })
    F("void (SSL_CTX *, unsigned int (*)(SSL *, const char *, char *, unsigned int, unsigned char *, unsigned int))", SSL_CTX_set_psk_client_callback, [](P a0, P a1) -> void { SSL_CTX_set_psk_client_callback(a0, a1); })
    F("void (SSL_CTX *, int (*)(SSL *, const unsigned char *, size_t, SSL_SESSION **))", SSL_CTX_set_psk_find_session_callback, [](P a0, P a1) -> void { SSL_CTX_set_psk_find_session_callback(a0, a1); })
    F("void (SSL_CTX *, int (*)(SSL *, const EVP_MD *, const unsigned char **, size_t *, SSL_SESSION **))", SSL_CTX_set_psk_use_session_callback, [](P a0, P a1) -> void { SSL_CTX_set_psk_use_session_callback(a0, a1); })
    F("const SSL_CIPHER * (SSL *, const unsigned char *)", SSL_CIPHER_find, [](P a0, P a1) -> const void* { return (const void*)SSL_CIPHER_find(a0, a1); })
    F("SSL_SESSION * ()", Cryptography_SSL_SESSION_new, []() -> const void* { return (const void*)Cryptography_SSL_SESSION_new(); })
    F("int (SSL_SESSION *, const unsigned char *, size_t)", SSL_SESSION_set1_master_key, [](P a0, P a1, size_t a2) -> int { return (int)SSL_SESSION_set1_master_key(a0, a1, a2); })
    F("int (SSL_SESSION *, const SSL_CIPHER *)", SSL_SESSION_set_cipher, [](P a0, P a1) -> int { return (int)SSL_SESSION_set_cipher(a0, a1); })
    F("int (SSL_SESSION *, int)", SSL_SESSION_set_protocol_version, [](P a0, int a1) -> int { return (int)SSL_SESSION_set_protocol_version(a0, a1); })
    F("int (SSL_CTX *, const unsigned char *, unsigned int)", SSL_CTX_set_session_id_context, [](P a0, P a1, unsigned int a2) -> int { return (int)SSL_CTX_set_session_id_context(a0, a1, a2); })
    F("X509_STORE * (const SSL_CTX *)", SSL_CTX_get_cert_store, [](P a0) -> const void* { return (const void*)SSL_CTX_get_cert_store(a0); })
    F("void (SSL_CTX *, X509_STORE *)", SSL_CTX_set_cert_store, [](P a0, P a1) -> void { SSL_CTX_set_cert_store(a0, a1); })
    F("int (SSL_CTX *, X509 *)", SSL_CTX_add_client_CA, [](P a0, P a1) -> int { return (int)SSL_CTX_add_client_CA(a0, a1); })
    F("void (SSL_CTX *, Cryptography_STACK_OF_X509_NAME *)", SSL_CTX_set_client_CA_list, [](P a0, P a1) -> void { SSL_CTX_set_client_CA_list(a0, a1); })
    F("void (SSL_CTX *, void (*)(const SSL *, int, int))", SSL_CTX_set_info_callback, [](P a0, P a1) -> void { SSL_CTX_set_info_callback(a0, a1); })
    F("void (SSL *, void (*)(const SSL *, int, int))", SSL_set_info_callback, [](P a0, P a1) -> void { SSL_set_info_callback(a0, a1); })
    F("void (SSL_CTX *, void (*)(int, int, int, const void *, size_t, SSL *, void *))", SSL_CTX_set_msg_callback, [](P a0, P a1) -> void { SSL_CTX_set_msg_callback(a0, a1); })
    F("void (SSL_CTX *, void *)", SSL_CTX_set_msg_callback_arg, [](P a0, P a1) -> void { SSL_CTX_set_msg_callback_arg(a0, a1); })
    F("void (SSL_CTX *, void (*)(const SSL *, const char *))", SSL_CTX_set_keylog_callback, [](P a0, P a1) -> void { SSL_CTX_set_keylog_callback(a0, a1); })
    F("long (SSL_CTX *, const char *)", SSL_CTX_set1_sigalgs_list, [](P a0, P a1) -> long { return (long)SSL_CTX_set1_sigalgs_list(a0, a1); })
    F("void (SSL_SESSION *)", SSL_SESSION_free, [](P a0) -> void { SSL_SESSION_free(a0); })
    F("const char * (const SSL_CIPHER *)", SSL_CIPHER_get_name, [](P a0) -> const void* { return (const void*)SSL_CIPHER_get_name(a0); })
    F("int (const SSL_CIPHER *, int *)", SSL_CIPHER_get_bits, [](P a0, P a1) -> int { return (int)SSL_CIPHER_get_bits(a0, a1); })
    F("size_t (const SSL *, void *, size_t)", SSL_get_finished, [](P a0, P a1, size_t a2) -> size_t { return (size_t)SSL_get_finished(a0, a1, a2); })
    F("size_t (const SSL *, void *, size_t)", SSL_get_peer_finished, [](P a0, P a1, size_t a2) -> size_t { return (size_t)SSL_get_peer_finished(a0, a1, a2); })
    F("Cryptography_STACK_OF_X509_NAME * (const char *)", SSL_load_client_CA_file, [](P a0) -> const void* { return (const void*)SSL_load_client_CA_file(a0); })
    F("const char * (const SSL *, const int)", SSL_get_servername, [](P a0, int a1) -> const void* { return (const void*)SSL_get_servername(a0, a1); })
    F("const char * (const SSL_CIPHER *)", SSL_CIPHER_get_version, [](P a0) -> const void* { return (const void*)SSL_CIPHER_get_version(a0); })
    F("SSL_SESSION * (const SSL *)", SSL_get_session, [](P a0) -> const void* { return (const void*)SSL_get_session(a0); })
    F("SSL_SESSION * (SSL_SESSION **, const unsigned char **, long)", d2i_SSL_SESSION, [](P a0, P a1, long a2) -> const void* { return (const void*)d2i_SSL_SESSION(a0, a1, a2); })
    F("int (SSL_SESSION *, unsigned char **)", i2d_SSL_SESSION, [](P a0, P a1) -> int { return (int)i2d_SSL_SESSION(a0, a1); })
    F("uint64_t (SSL *, uint64_t)", SSL_set_options, [](P a0, uint64_t a1) -> uint64_t { return (uint64_t)SSL_set_options(a0, a1); })
    F("uint64_t (SSL *)", SSL_get_options, [](P a0) -> uint64_t { return (uint64_t)SSL_get_options(a0); })
    F("int (const SSL *)", SSL_want_read, [](P a0) -> int { return (int)SSL_want_read(a0); })
    F("int (const SSL *)", SSL_want_write, [](P a0) -> int { return (int)SSL_want_write(a0); })
    F("long (SSL *)", SSL_total_renegotiations, [](P a0) -> long { return (long)SSL_total_renegotiations(a0); })
    F("long (SSL_CTX *, int)", SSL_CTX_set_min_proto_version, [](P a0, int a1) -> long { return (long)SSL_CTX_set_min_proto_version(a0, a1); })
    F("long (SSL_CTX *, int)", SSL_CTX_set_max_proto_version, [](P a0, int a1) -> long { return (long)SSL_CTX_set_max_proto_version(a0, a1); })
    F("long (SSL_CTX *, EC_KEY *)", SSL_CTX_set_tmp_ecdh, [](P a0, P a1) -> long { return (long)SSL_CTX_set_tmp_ecdh(a0, a1); })
    F("long (SSL_CTX *, DH *)", SSL_CTX_set_tmp_dh, [](P a0, P a1) -> long { return (long)SSL_CTX_set_tmp_dh(a0, a1); })
    F("long (SSL_CTX *, long)", SSL_CTX_set_session_cache_mode, [](P a0, long a1) -> long { return (long)SSL_CTX_set_session_cache_mode(a0, a1); })
    F("long (SSL_CTX *)", SSL_CTX_get_session_cache_mode, [](P a0) -> long { return (long)SSL_CTX_get_session_cache_mode(a0); })
    F("long (SSL_CTX *, X509 *)", SSL_CTX_add_extra_chain_cert, [](P a0, P a1) -> long { return (long)SSL_CTX_add_extra_chain_cert(a0, a1); })
    F("uint64_t (SSL_CTX *, uint64_t)", SSL_CTX_set_options, [](P a0, uint64_t a1) -> uint64_t { return (uint64_t)SSL_CTX_set_options(a0, a1); })
    F("uint64_t (SSL_CTX *)", SSL_CTX_get_options, [](P a0) -> uint64_t { return (uint64_t)SSL_CTX_get_options(a0); })
    F("long (SSL_CTX *, long)", SSL_CTX_set_mode, [](P a0, long a1) -> long { return (long)SSL_CTX_set_mode(a0, a1); })
    F("long (SSL_CTX *, long)", SSL_CTX_clear_mode, [](P a0, long a1) -> long { return (long)SSL_CTX_clear_mode(a0, a1); })
    F("long (SSL *, long)", SSL_set_mode, [](P a0, long a1) -> long { return (long)SSL_set_mode(a0, a1); })
    F("long (SSL *, long)", SSL_clear_mode, [](P a0, long a1) -> long { return (long)SSL_clear_mode(a0, a1); })
    F("const SSL_METHOD * ()", DTLS_method, []() -> const void* { return (const void*)DTLS_method(); })
    F("const SSL_METHOD * ()", DTLS_server_method, []() -> const void* { return (const void*)DTLS_server_method(); })
    F("const SSL_METHOD * ()", DTLS_client_method, []() -> const void* { return (const void*)DTLS_client_method(); })
    F("const SSL_METHOD * ()", TLS_method, []() -> const void* { return (const void*)TLS_method(); })
    F("const SSL_METHOD * ()", TLS_server_method, []() -> const void* { return (const void*)TLS_server_method(); })
    F("const SSL_METHOD * ()", TLS_client_method, []() -> const void* { return (const void*)TLS_client_method(); })
    F("SSL_CTX * (SSL_METHOD *)", SSL_CTX_new, [](P a0) -> const void* { return (const void*)SSL_CTX_new(a0); })
    F("long (const SSL_CTX *)", SSL_CTX_get_timeout, [](P a0) -> long { return (long)SSL_CTX_get_timeout(a0); })
    F("const SSL_CIPHER * (const SSL *)", SSL_get_current_cipher, [](P a0) -> const void* { return (const void*)SSL_get_current_cipher(a0); })
    F("const char * (const SSL *)", SSL_get_version, [](P a0) -> const void* { return (const void*)SSL_get_version(a0); })
    F("int (const SSL *)", SSL_version, [](P a0) -> int { return (int)SSL_version(a0); })
#if OPENSSL_VERSION_NUMBER >= 0x30200000L
    F("const char * (SSL *)", SSL_get0_group_name, [](P a0) -> const void* { return (const void*)SSL_get0_group_name(a0); })
#endif
    F("long (SSL_CTX *, char *)", SSL_CTX_set1_curves_list, [](P a0, P a1) -> long { return (long)SSL_CTX_set1_curves_list(a0, a1); })
    F("long (SSL *, char *)", SSL_set1_curves_list, [](P a0, P a1) -> long { return (long)SSL_set1_curves_list(a0, a1); })
    F("void (SSL *, char *)", SSL_set_tlsext_host_name, [](P a0, P a1) -> void { SSL_set_tlsext_host_name(a0, a1); })
    F("void (SSL_CTX *, int (*)(SSL *, int *, void *))", SSL_CTX_set_tlsext_servername_callback, [](P a0, P a1) -> void { SSL_CTX_set_tlsext_servername_callback(a0, a1); })
    F("long (SSL *, unsigned char *, int)", SSL_set_tlsext_status_ocsp_resp, [](P a0, P a1, int a2) -> long { return (long)SSL_set_tlsext_status_ocsp_resp(a0, a1, a2); })
    F("long (SSL *, const unsigned char **)", SSL_get_tlsext_status_ocsp_resp, [](P a0, P a1) -> long { return (long)SSL_get_tlsext_status_ocsp_resp(a0, a1); })
    F("long (SSL *, long)", SSL_set_tlsext_status_type, [](P a0, long a1) -> long { return (long)SSL_set_tlsext_status_type(a0, a1); })
    F("long (SSL_CTX *, int(*)(SSL *, void *))", SSL_CTX_set_tlsext_status_cb, [](P a0, P a1) -> long { return (long)SSL_CTX_set_tlsext_status_cb(a0, a1); })
    F("long (SSL_CTX *, void *)", SSL_CTX_set_tlsext_status_arg, [](P a0, P a1) -> long { return (long)SSL_CTX_set_tlsext_status_arg(a0, a1); })
    F("int (SSL_CTX *, const char *)", SSL_CTX_set_tlsext_use_srtp, [](P a0, P a1) -> int { return (int)SSL_CTX_set_tlsext_use_srtp(a0, a1); })
    F("int (SSL *, const char *)", SSL_set_tlsext_use_srtp, [](P a0, P a1) -> int { return (int)SSL_set_tlsext_use_srtp(a0, a1); })
    F("SRTP_PROTECTION_PROFILE * (SSL *)", SSL_get_selected_srtp_profile, [](P a0) -> const void* { return (const void*)SSL_get_selected_srtp_profile(a0); })
    F("int (SSL_CTX *, const unsigned char *, unsigned)", SSL_CTX_set_alpn_protos, [](P a0, P a1, unsigned a2) -> int { return (int)SSL_CTX_set_alpn_protos(a0, a1, a2); })
    F("int (SSL *, const unsigned char *, unsigned)", SSL_set_alpn_protos, [](P a0, P a1, unsigned a2) -> int { return (int)SSL_set_alpn_protos(a0, a1, a2); })
    F("void (SSL_CTX *, int (*)(SSL *, const unsigned char **, unsigned char *, const unsigned char *, unsigned int, void *), void *)", SSL_CTX_set_alpn_select_cb, [](P a0, P a1, P a2) -> void { SSL_CTX_set_alpn_select_cb(a0, a1, a2); })
    F("void (const SSL *, const unsigned char **, unsigned *)", SSL_get0_alpn_selected, [](P a0, P a1, P a2) -> void { SSL_get0_alpn_selected(a0, a1, a2); })
    F("void (SSL_CTX *, int (*)(SSL *, void *), void *)", SSL_CTX_set_cert_cb, [](P a0, P a1, P a2) -> void { SSL_CTX_set_cert_cb(a0, a1, a2); })
    F("void (SSL *, int (*)(SSL *, void *), void *)", SSL_set_cert_cb, [](P a0, P a1, P a2) -> void { SSL_set_cert_cb(a0, a1, a2); })
    F("size_t (const SSL_SESSION *, unsigned char *, size_t)", SSL_SESSION_get_master_key, [](P a0, P a1, size_t a2) -> size_t { return (size_t)SSL_SESSION_get_master_key(a0, a1, a2); })
    F("size_t (const SSL *, unsigned char *, size_t)", SSL_get_client_random, [](P a0, P a1, size_t a2) -> size_t { return (size_t)SSL_get_client_random(a0, a1, a2); })
    F("size_t (const SSL *, unsigned char *, size_t)", SSL_get_server_random, [](P a0, P a1, size_t a2) -> size_t { return (size_t)SSL_get_server_random(a0, a1, a2); })
    F("int (SSL *, unsigned char *, size_t, const char *, size_t, const unsigned char *, size_t, int)", SSL_export_keying_material, [](P a0, P a1, size_t a2, P a3, size_t a4, P a5, size_t a6, int a7) -> int { return (int)SSL_export_keying_material(a0, a1, a2, a3, a4, a5, a6, a7); })
    F("long (SSL *, time_t *, long *)", Cryptography_DTLSv1_get_timeout, [](P a0, P a1, P a2) -> long { return (long)Cryptography_DTLSv1_get_timeout(a0, a1, a2); })
    F("long (SSL *)", DTLSv1_handle_timeout, [](P a0) -> long { return (long)DTLSv1_handle_timeout(a0); })
    F("long (SSL *, long)", SSL_set_mtu, [](P a0, long a1) -> long { return (long)SSL_set_mtu(a0, a1); })
    F("int (SSL *, BIO_ADDR *)", DTLSv1_listen, [](P a0, P a1) -> int { return (int)DTLSv1_listen(a0, a1); })
    F("size_t (SSL *)", DTLS_get_data_mtu, [](P a0) -> size_t { return (size_t)DTLS_get_data_mtu(a0); })
    F("int (unsigned int)", SSL_extension_supported, [](unsigned int a0) -> int { return (int)SSL_extension_supported(a0); })
    F("int (SSL_CTX *, const char *)", SSL_CTX_set_ciphersuites, [](P a0, P a1) -> int { return (int)SSL_CTX_set_ciphersuites(a0, a1); })
    F("int (SSL *)", SSL_verify_client_post_handshake, [](P a0) -> int { return (int)SSL_verify_client_post_handshake(a0); })
    F("void (SSL_CTX *, int)", SSL_CTX_set_post_handshake_auth, [](P a0, int a1) -> void { SSL_CTX_set_post_handshake_auth(a0, a1); })
    F("void (SSL *, int)", SSL_set_post_handshake_auth, [](P a0, int a1) -> void { SSL_set_post_handshake_auth(a0, a1); })
    F("uint32_t (const SSL_SESSION *)", SSL_SESSION_get_max_early_data, [](P a0) -> uint32_t { return (uint32_t)SSL_SESSION_get_max_early_data(a0); })
    F("int (SSL *, const void *, size_t, size_t *)", SSL_write_early_data, [](P a0, P a1, size_t a2, P a3) -> int { return (int)SSL_write_early_data(a0, a1, a2, a3); })
    F("int (SSL *, void *, size_t, size_t *)", SSL_read_early_data, [](P a0, P a1, size_t a2, P a3) -> int { return (int)SSL_read_early_data(a0, a1, a2, a3); })
    F("int (SSL_CTX *, uint32_t)", SSL_CTX_set_max_early_data, [](P a0, uint32_t a1) -> int { return (int)SSL_CTX_set_max_early_data(a0, a1); })
    F("X509 * ()", X509_new, []() -> const void* { return (const void*)X509_new(); })
    F("void (X509 *)", X509_free, [](P a0) -> void { X509_free(a0); })
    F("X509 * (X509 *)", X509_dup, [](P a0) -> const void* { return (const void*)X509_dup(a0); })
    F("int (X509 *)", X509_up_ref, [](P a0) -> int { return (int)X509_up_ref(a0); })
    F("int (BIO *, X509 *, unsigned long, unsigned long)", X509_print_ex, [](P a0, P a1, unsigned long a2, unsigned long a3) -> int { return (int)X509_print_ex(a0, a1, a2, a3); })
    F("int (X509 *, long)", X509_set_version, [](P a0, long a1) -> int { return (int)X509_set_version(a0, a1); })
    F("EVP_PKEY * (X509 *)", X509_get_pubkey, [](P a0) -> const void* { return (const void*)X509_get_pubkey(a0); })
    F("int (X509 *, EVP_PKEY *)", X509_set_pubkey, [](P a0, P a1) -> int { return (int)X509_set_pubkey(a0, a1); })
    F("int (X509 *, EVP_PKEY *, const EVP_MD *)", X509_sign, [](P a0, P a1, P a2) -> int { return (int)X509_sign(a0, a1, a2); })
    F("int (const X509 *, const EVP_MD *, unsigned char *, unsigned int *)", X509_digest, [](P a0, P a1, P a2, P a3) -> int { return (int)X509_digest(a0, a1, a2, a3); })
    F("ASN1_TIME * (ASN1_TIME *, long)", X509_gmtime_adj, [](P a0, long a1) -> const void* { return (const void*)X509_gmtime_adj(a0, a1); })
    F("unsigned long (X509 *)", X509_subject_name_hash, [](P a0) -> unsigned long { return (unsigned long)X509_subject_name_hash(a0); })
    F("int (X509 *, X509_NAME *)", X509_set_subject_name, [](P a0, P a1) -> int { return (int)X509_set_subject_name(a0, a1); })
    F("int (X509 *, X509_NAME *)", X509_set_issuer_name, [](P a0, P a1) -> int { return (int)X509_set_issuer_name(a0, a1); })
    F("X509_CRL * (BIO *, X509_CRL **)", d2i_X509_CRL_bio, [](P a0, P a1) -> const void* { return (const void*)d2i_X509_CRL_bio(a0, a1); })
    F("void (X509_CRL *)", X509_CRL_free, [](P a0) -> void { X509_CRL_free(a0); })
    F("int (BIO *, X509 *)", i2d_X509_bio, [](P a0, P a1) -> int { return (int)i2d_X509_bio(a0, a1); })
    F("X509 * (BIO *, X509 **)", d2i_X509_bio, [](P a0, P a1) -> const void* { return (const void*)d2i_X509_bio(a0, a1); })
    F("int (BIO *, EVP_PKEY *)", i2d_PrivateKey_bio, [](P a0, P a1) -> int { return (int)i2d_PrivateKey_bio(a0, a1); })
    F("EVP_PKEY * (BIO *, EVP_PKEY **)", d2i_PrivateKey_bio, [](P a0, P a1) -> const void* { return (const void*)d2i_PrivateKey_bio(a0, a1); })
    F("int (BIO *, EVP_PKEY *)", i2d_PUBKEY_bio, [](P a0, P a1) -> int { return (int)i2d_PUBKEY_bio(a0, a1); })
    F("EVP_PKEY * (BIO *, EVP_PKEY **)", d2i_PUBKEY_bio, [](P a0, P a1) -> const void* { return (const void*)d2i_PUBKEY_bio(a0, a1); })
    F("ASN1_INTEGER * (X509 *)", X509_get_serialNumber, [](P a0) -> const void* { return (const void*)X509_get_serialNumber(a0); })
    F("int (X509 *, ASN1_INTEGER *)", X509_set_serialNumber, [](P a0, P a1) -> int { return (int)X509_set_serialNumber(a0, a1); })
    F("const char * (long)", X509_verify_cert_error_string, [](long a0) -> const void* { return (const void*)X509_verify_cert_error_string(a0); })
    F("const char * ()", X509_get_default_cert_dir, []() -> const void* { return (const void*)X509_get_default_cert_dir(); })
    F("const char * ()", X509_get_default_cert_file, []() -> const void* { return (const void*)X509_get_default_cert_file(); })
    F("int (const X509 *)", X509_get_ext_count, [](P a0) -> int { return (int)X509_get_ext_count(a0); })
    F("X509_NAME * (const X509 *)", X509_get_subject_name, [](P a0) -> const void* { return (const void*)X509_get_subject_name(a0); })
    F("X509_NAME * (const X509 *)", X509_get_issuer_name, [](P a0) -> const void* { return (const void*)X509_get_issuer_name(a0); })
    F("const X509_ALGOR * (const X509 *)", X509_get0_tbs_sigalg, [](P a0) -> const void* { return (const void*)X509_get0_tbs_sigalg(a0); })
    F("long (X509 *)", X509_get_version, [](P a0) -> long { return (long)X509_get_version(a0); })
    F("ASN1_TIME * (const X509 *)", X509_getm_notBefore, [](P a0) -> const void* { return (const void*)X509_getm_notBefore(a0); })
    F("ASN1_TIME * (const X509 *)", X509_getm_notAfter, [](P a0) -> const void* { return (const void*)X509_getm_notAfter(a0); })
    F("Cryptography_STACK_OF_X509 * ()", sk_X509_new_null, []() -> const void* { return (const void*)sk_X509_new_null(); })
    F("void (Cryptography_STACK_OF_X509 *)", sk_X509_free, [](P a0) -> void { sk_X509_free(a0); })
    F("int (Cryptography_STACK_OF_X509 *)", sk_X509_num, [](P a0) -> int { return (int)sk_X509_num(a0); })
    F("int (Cryptography_STACK_OF_X509 *, X509 *)", sk_X509_push, [](P a0, P a1) -> int { return (int)sk_X509_push(a0, a1); })
    F("X509 * (Cryptography_STACK_OF_X509 *, int)", sk_X509_value, [](P a0, int a1) -> const void* { return (const void*)sk_X509_value(a0, a1); })
    F("void (const ASN1_OBJECT **, int *, const void **, const X509_ALGOR *)", X509_ALGOR_get0, [](P a0, P a1, P a2, P a3) -> void { X509_ALGOR_get0(a0, a1, a2, a3); })
    F("int (X509_STORE_CTX *)", X509_verify_cert, [](P a0) -> int { return (int)X509_verify_cert(a0); })
    F("X509_STORE * ()", X509_STORE_new, []() -> const void* { return (const void*)X509_STORE_new(); })
    F("int (X509_STORE *, X509 *)", X509_STORE_add_cert, [](P a0, P a1) -> int { return (int)X509_STORE_add_cert(a0, a1); })
    F("int (X509_STORE *, X509_CRL *)", X509_STORE_add_crl, [](P a0, P a1) -> int { return (int)X509_STORE_add_crl(a0, a1); })
    F("int (X509_STORE *, const char *, const char *)", X509_STORE_load_locations, [](P a0, P a1, P a2) -> int { return (int)X509_STORE_load_locations(a0, a1, a2); })
    F("int (X509_STORE *, X509_VERIFY_PARAM *)", X509_STORE_set1_param, [](P a0, P a1) -> int { return (int)X509_STORE_set1_param(a0, a1); })
    F("int (X509_STORE *, unsigned long)", X509_STORE_set_flags, [](P a0, unsigned long a1) -> int { return (int)X509_STORE_set_flags(a0, a1); })
    F("int (X509_STORE *, int)", X509_STORE_set_purpose, [](P a0, int a1) -> int { return (int)X509_STORE_set_purpose(a0, a1); })
    F("int (X509_STORE *)", X509_STORE_up_ref, [](P a0) -> int { return (int)X509_STORE_up_ref(a0); })
    F("void (X509_STORE *)", X509_STORE_free, [](P a0) -> void { X509_STORE_free(a0); })
    F("X509_STORE_CTX * ()", X509_STORE_CTX_new, []() -> const void* { return (const void*)X509_STORE_CTX_new(); })
    F("void (X509_STORE_CTX *)", X509_STORE_CTX_free, [](P a0) -> void { X509_STORE_CTX_free(a0); })
    F("int (X509_STORE_CTX *, X509_STORE *, X509 *, Cryptography_STACK_OF_X509 *)", X509_STORE_CTX_init, [](P a0, P a1, P a2, P a3) -> int { return (int)X509_STORE_CTX_init(a0, a1, a2, a3); })
    F("Cryptography_STACK_OF_X509 * (X509_STORE_CTX *)", X509_STORE_CTX_get1_chain, [](P a0) -> const void* { return (const void*)X509_STORE_CTX_get1_chain(a0); })
    F("int (X509_STORE_CTX *)", X509_STORE_CTX_get_error, [](P a0) -> int { return (int)X509_STORE_CTX_get_error(a0); })
    F("void (X509_STORE_CTX *, int)", X509_STORE_CTX_set_error, [](P a0, int a1) -> void { X509_STORE_CTX_set_error(a0, a1); })
    F("int (X509_STORE_CTX *)", X509_STORE_CTX_get_error_depth, [](P a0) -> int { return (int)X509_STORE_CTX_get_error_depth(a0); })
    F("X509 * (X509_STORE_CTX *)", X509_STORE_CTX_get_current_cert, [](P a0) -> const void* { return (const void*)X509_STORE_CTX_get_current_cert(a0); })
    F("void * (X509_STORE_CTX *, int)", X509_STORE_CTX_get_ex_data, [](P a0, int a1) -> const void* { return (const void*)X509_STORE_CTX_get_ex_data(a0, a1); })
    F("X509_VERIFY_PARAM * ()", X509_VERIFY_PARAM_new, []() -> const void* { return (const void*)X509_VERIFY_PARAM_new(); })
    F("int (X509_VERIFY_PARAM *, unsigned long)", X509_VERIFY_PARAM_set_flags, [](P a0, unsigned long a1) -> int { return (int)X509_VERIFY_PARAM_set_flags(a0, a1); })
    F("void (X509_VERIFY_PARAM *, time_t)", X509_VERIFY_PARAM_set_time, [](P a0, time_t a1) -> void { X509_VERIFY_PARAM_set_time(a0, a1); })
    F("void (X509_VERIFY_PARAM *)", X509_VERIFY_PARAM_free, [](P a0) -> void { X509_VERIFY_PARAM_free(a0); })
    F("int (X509_VERIFY_PARAM *, const char *, size_t)", X509_VERIFY_PARAM_set1_host, [](P a0, P a1, size_t a2) -> int { return (int)X509_VERIFY_PARAM_set1_host(a0, a1, a2); })
    F("void (X509_VERIFY_PARAM *, unsigned int)", X509_VERIFY_PARAM_set_hostflags, [](P a0, unsigned int a1) -> void { X509_VERIFY_PARAM_set_hostflags(a0, a1); })
    F("int (X509_VERIFY_PARAM *, const unsigned char *, size_t)", X509_VERIFY_PARAM_set1_ip, [](P a0, P a1, size_t a2) -> int { return (int)X509_VERIFY_PARAM_set1_ip(a0, a1, a2); })
    F("int (Cryptography_STACK_OF_X509_OBJECT *)", sk_X509_OBJECT_num, [](P a0) -> int { return (int)sk_X509_OBJECT_num(a0); })
    F("Cryptography_STACK_OF_X509_OBJECT * (X509_STORE *)", X509_STORE_get0_objects, [](P a0) -> const void* { return (const void*)X509_STORE_get0_objects(a0); })
    F("X509 * (X509_STORE_CTX *)", X509_STORE_CTX_get0_cert, [](P a0) -> const void* { return (const void*)X509_STORE_CTX_get0_cert(a0); })
    F("void (X509_NAME *)", X509_NAME_free, [](P a0) -> void { X509_NAME_free(a0); })
    F("unsigned long (X509_NAME *)", X509_NAME_hash, [](P a0) -> unsigned long { return (unsigned long)X509_NAME_hash(a0); })
    F("int (X509_NAME *, unsigned char **)", i2d_X509_NAME, [](P a0, P a1) -> int { return (int)i2d_X509_NAME(a0, a1); })
    F("X509_NAME * (X509_NAME **, const unsigned char **, long)", d2i_X509_NAME, [](P a0, P a1, long a2) -> const void* { return (const void*)d2i_X509_NAME(a0, a1, a2); })
    F("X509_NAME_ENTRY * (X509_NAME *, int)", X509_NAME_delete_entry, [](P a0, int a1) -> const void* { return (const void*)X509_NAME_delete_entry(a0, a1); })
    F("void (X509_NAME_ENTRY *)", X509_NAME_ENTRY_free, [](P a0) -> void { X509_NAME_ENTRY_free(a0); })
    F("int (X509_NAME *, int, int)", X509_NAME_get_index_by_NID, [](P a0, int a1, int a2) -> int { return (int)X509_NAME_get_index_by_NID(a0, a1, a2); })
    F("int (const X509_NAME *, const X509_NAME *)", X509_NAME_cmp, [](P a0, P a1) -> int { return (int)X509_NAME_cmp(a0, a1); })
    F("X509_NAME * (X509_NAME *)", X509_NAME_dup, [](P a0) -> const void* { return (const void*)X509_NAME_dup(a0); })
    F("int (const X509_NAME *)", X509_NAME_entry_count, [](P a0) -> int { return (int)X509_NAME_entry_count(a0); })
    F("X509_NAME_ENTRY * (const X509_NAME *, int)", X509_NAME_get_entry, [](P a0, int a1) -> const void* { return (const void*)X509_NAME_get_entry(a0, a1); })
    F("char * (const X509_NAME *, char *, int)", X509_NAME_oneline, [](P a0, P a1, int a2) -> const void* { return (const void*)X509_NAME_oneline(a0, a1, a2); })
    F("ASN1_OBJECT * (const X509_NAME_ENTRY *)", X509_NAME_ENTRY_get_object, [](P a0) -> const void* { return (const void*)X509_NAME_ENTRY_get_object(a0); })
    F("ASN1_STRING * (const X509_NAME_ENTRY *)", X509_NAME_ENTRY_get_data, [](P a0) -> const void* { return (const void*)X509_NAME_ENTRY_get_data(a0); })
    F("int (X509_NAME *, int, int, const unsigned char *, int, int, int)", X509_NAME_add_entry_by_NID, [](P a0, int a1, int a2, P a3, int a4, int a5, int a6) -> int { return (int)X509_NAME_add_entry_by_NID(a0, a1, a2, a3, a4, a5, a6); })
    F("Cryptography_STACK_OF_X509_NAME * ()", sk_X509_NAME_new_null, []() -> const void* { return (const void*)sk_X509_NAME_new_null(); })
    F("int (Cryptography_STACK_OF_X509_NAME *)", sk_X509_NAME_num, [](P a0) -> int { return (int)sk_X509_NAME_num(a0); })
    F("int (Cryptography_STACK_OF_X509_NAME *, X509_NAME *)", sk_X509_NAME_push, [](P a0, P a1) -> int { return (int)sk_X509_NAME_push(a0, a1); })
    F("X509_NAME * (Cryptography_STACK_OF_X509_NAME *, int)", sk_X509_NAME_value, [](P a0, int a1) -> const void* { return (const void*)sk_X509_NAME_value(a0, a1); })
    F("void (Cryptography_STACK_OF_X509_NAME *)", sk_X509_NAME_free, [](P a0) -> void { sk_X509_NAME_free(a0); })
};
#undef F
struct Const { const char* name; int64_t value; };
#define C(name) {#name, (int64_t)name},
const Const constants[] = {
#ifdef V_ASN1_GENERALIZEDTIME
    C(V_ASN1_GENERALIZEDTIME)
#endif
#ifdef MBSTRING_UTF8
    C(MBSTRING_UTF8)
#endif
#ifdef OPENSSL_VERSION
    C(OPENSSL_VERSION)
#endif
#ifdef OPENSSL_CFLAGS
    C(OPENSSL_CFLAGS)
#endif
#ifdef OPENSSL_BUILT_ON
    C(OPENSSL_BUILT_ON)
#endif
#ifdef OPENSSL_PLATFORM
    C(OPENSSL_PLATFORM)
#endif
#ifdef OPENSSL_DIR
    C(OPENSSL_DIR)
#endif
#ifdef EVP_F_EVP_ENCRYPTFINAL_EX
    C(EVP_F_EVP_ENCRYPTFINAL_EX)
#endif
#ifdef EVP_R_DATA_NOT_MULTIPLE_OF_BLOCK_LENGTH
    C(EVP_R_DATA_NOT_MULTIPLE_OF_BLOCK_LENGTH)
#endif
#ifdef ERR_LIB_EVP
    C(ERR_LIB_EVP)
#endif
#ifdef SSL_TLSEXT_ERR_OK
    C(SSL_TLSEXT_ERR_OK)
#endif
#ifdef SSL_TLSEXT_ERR_ALERT_FATAL
    C(SSL_TLSEXT_ERR_ALERT_FATAL)
#endif
#ifdef SSL_TLSEXT_ERR_NOACK
    C(SSL_TLSEXT_ERR_NOACK)
#endif
#ifdef SSL_R_UNEXPECTED_EOF_WHILE_READING
    C(SSL_R_UNEXPECTED_EOF_WHILE_READING)
#endif
#ifdef EVP_PKEY_RSA
    C(EVP_PKEY_RSA)
#endif
#ifdef EVP_PKEY_DSA
    C(EVP_PKEY_DSA)
#endif
#ifdef EVP_PKEY_DH
    C(EVP_PKEY_DH)
#endif
#ifdef EVP_PKEY_EC
    C(EVP_PKEY_EC)
#endif
#ifdef EVP_MAX_MD_SIZE
    C(EVP_MAX_MD_SIZE)
#endif
#ifdef NID_undef
    C(NID_undef)
#endif
#ifdef OPENSSL_VERSION_NUMBER
    C(OPENSSL_VERSION_NUMBER)
#endif
#ifdef RSA_F4
    C(RSA_F4)
#endif
#ifdef SSL_FILETYPE_PEM
    C(SSL_FILETYPE_PEM)
#endif
#ifdef SSL_FILETYPE_ASN1
    C(SSL_FILETYPE_ASN1)
#endif
#ifdef SSL_ERROR_NONE
    C(SSL_ERROR_NONE)
#endif
#ifdef SSL_ERROR_ZERO_RETURN
    C(SSL_ERROR_ZERO_RETURN)
#endif
#ifdef SSL_ERROR_WANT_READ
    C(SSL_ERROR_WANT_READ)
#endif
#ifdef SSL_ERROR_WANT_WRITE
    C(SSL_ERROR_WANT_WRITE)
#endif
#ifdef SSL_ERROR_WANT_X509_LOOKUP
    C(SSL_ERROR_WANT_X509_LOOKUP)
#endif
#ifdef SSL_ERROR_SYSCALL
    C(SSL_ERROR_SYSCALL)
#endif
#ifdef SSL_ERROR_SSL
    C(SSL_ERROR_SSL)
#endif
#ifdef SSL_SENT_SHUTDOWN
    C(SSL_SENT_SHUTDOWN)
#endif
#ifdef SSL_RECEIVED_SHUTDOWN
    C(SSL_RECEIVED_SHUTDOWN)
#endif
#ifdef SSL_OP_NO_SSLv2
    C(SSL_OP_NO_SSLv2)
#endif
#ifdef SSL_OP_NO_SSLv3
    C(SSL_OP_NO_SSLv3)
#endif
#ifdef SSL_OP_NO_TLSv1
    C(SSL_OP_NO_TLSv1)
#endif
#ifdef SSL_OP_NO_TLSv1_1
    C(SSL_OP_NO_TLSv1_1)
#endif
#ifdef SSL_OP_NO_TLSv1_2
    C(SSL_OP_NO_TLSv1_2)
#endif
#ifdef SSL_OP_NO_TLSv1_3
    C(SSL_OP_NO_TLSv1_3)
#endif
#ifdef SSL_OP_NO_RENEGOTIATION
    C(SSL_OP_NO_RENEGOTIATION)
#endif
#ifdef SSL_OP_NO_COMPRESSION
    C(SSL_OP_NO_COMPRESSION)
#endif
#ifdef SSL_OP_SINGLE_DH_USE
    C(SSL_OP_SINGLE_DH_USE)
#endif
#ifdef SSL_OP_EPHEMERAL_RSA
    C(SSL_OP_EPHEMERAL_RSA)
#endif
#ifdef SSL_OP_MICROSOFT_SESS_ID_BUG
    C(SSL_OP_MICROSOFT_SESS_ID_BUG)
#endif
#ifdef SSL_OP_NETSCAPE_CHALLENGE_BUG
    C(SSL_OP_NETSCAPE_CHALLENGE_BUG)
#endif
#ifdef SSL_OP_NETSCAPE_REUSE_CIPHER_CHANGE_BUG
    C(SSL_OP_NETSCAPE_REUSE_CIPHER_CHANGE_BUG)
#endif
#ifdef SSL_OP_SSLREF2_REUSE_CERT_TYPE_BUG
    C(SSL_OP_SSLREF2_REUSE_CERT_TYPE_BUG)
#endif
#ifdef SSL_OP_MICROSOFT_BIG_SSLV3_BUFFER
    C(SSL_OP_MICROSOFT_BIG_SSLV3_BUFFER)
#endif
#ifdef SSL_OP_MSIE_SSLV2_RSA_PADDING
    C(SSL_OP_MSIE_SSLV2_RSA_PADDING)
#endif
#ifdef SSL_OP_SSLEAY_080_CLIENT_DH_BUG
    C(SSL_OP_SSLEAY_080_CLIENT_DH_BUG)
#endif
#ifdef SSL_OP_TLS_D5_BUG
    C(SSL_OP_TLS_D5_BUG)
#endif
#ifdef SSL_OP_TLS_BLOCK_PADDING_BUG
    C(SSL_OP_TLS_BLOCK_PADDING_BUG)
#endif
#ifdef SSL_OP_DONT_INSERT_EMPTY_FRAGMENTS
    C(SSL_OP_DONT_INSERT_EMPTY_FRAGMENTS)
#endif
#ifdef SSL_OP_CIPHER_SERVER_PREFERENCE
    C(SSL_OP_CIPHER_SERVER_PREFERENCE)
#endif
#ifdef SSL_OP_TLS_ROLLBACK_BUG
    C(SSL_OP_TLS_ROLLBACK_BUG)
#endif
#ifdef SSL_OP_PKCS1_CHECK_1
    C(SSL_OP_PKCS1_CHECK_1)
#endif
#ifdef SSL_OP_PKCS1_CHECK_2
    C(SSL_OP_PKCS1_CHECK_2)
#endif
#ifdef SSL_OP_NETSCAPE_CA_DN_BUG
    C(SSL_OP_NETSCAPE_CA_DN_BUG)
#endif
#ifdef SSL_OP_NETSCAPE_DEMO_CIPHER_CHANGE_BUG
    C(SSL_OP_NETSCAPE_DEMO_CIPHER_CHANGE_BUG)
#endif
#ifdef SSL_OP_NO_QUERY_MTU
    C(SSL_OP_NO_QUERY_MTU)
#endif
#ifdef SSL_OP_COOKIE_EXCHANGE
    C(SSL_OP_COOKIE_EXCHANGE)
#endif
#ifdef DTLS1_COOKIE_LENGTH
    C(DTLS1_COOKIE_LENGTH)
#endif
#ifdef SSL_OP_NO_TICKET
    C(SSL_OP_NO_TICKET)
#endif
#ifdef SSL_OP_ALL
    C(SSL_OP_ALL)
#endif
#ifdef SSL_OP_SINGLE_ECDH_USE
    C(SSL_OP_SINGLE_ECDH_USE)
#endif
#ifdef SSL_OP_IGNORE_UNEXPECTED_EOF
    C(SSL_OP_IGNORE_UNEXPECTED_EOF)
#endif
#ifdef SSL_OP_LEGACY_SERVER_CONNECT
    C(SSL_OP_LEGACY_SERVER_CONNECT)
#endif
#ifdef SSL_VERIFY_PEER
    C(SSL_VERIFY_PEER)
#endif
#ifdef SSL_VERIFY_FAIL_IF_NO_PEER_CERT
    C(SSL_VERIFY_FAIL_IF_NO_PEER_CERT)
#endif
#ifdef SSL_VERIFY_CLIENT_ONCE
    C(SSL_VERIFY_CLIENT_ONCE)
#endif
#ifdef SSL_VERIFY_NONE
    C(SSL_VERIFY_NONE)
#endif
#ifdef SSL_VERIFY_POST_HANDSHAKE
    C(SSL_VERIFY_POST_HANDSHAKE)
#endif
#ifdef SSL_SESS_CACHE_OFF
    C(SSL_SESS_CACHE_OFF)
#endif
#ifdef SSL_SESS_CACHE_CLIENT
    C(SSL_SESS_CACHE_CLIENT)
#endif
#ifdef SSL_SESS_CACHE_SERVER
    C(SSL_SESS_CACHE_SERVER)
#endif
#ifdef SSL_SESS_CACHE_BOTH
    C(SSL_SESS_CACHE_BOTH)
#endif
#ifdef SSL_SESS_CACHE_NO_AUTO_CLEAR
    C(SSL_SESS_CACHE_NO_AUTO_CLEAR)
#endif
#ifdef SSL_SESS_CACHE_NO_INTERNAL_LOOKUP
    C(SSL_SESS_CACHE_NO_INTERNAL_LOOKUP)
#endif
#ifdef SSL_SESS_CACHE_NO_INTERNAL_STORE
    C(SSL_SESS_CACHE_NO_INTERNAL_STORE)
#endif
#ifdef SSL_SESS_CACHE_NO_INTERNAL
    C(SSL_SESS_CACHE_NO_INTERNAL)
#endif
#ifdef SSL_ST_CONNECT
    C(SSL_ST_CONNECT)
#endif
#ifdef SSL_ST_ACCEPT
    C(SSL_ST_ACCEPT)
#endif
#ifdef SSL_ST_MASK
    C(SSL_ST_MASK)
#endif
#ifdef SSL_ST_INIT
    C(SSL_ST_INIT)
#endif
#ifdef SSL_ST_BEFORE
    C(SSL_ST_BEFORE)
#endif
#ifdef SSL_ST_OK
    C(SSL_ST_OK)
#endif
#ifdef SSL_ST_RENEGOTIATE
    C(SSL_ST_RENEGOTIATE)
#endif
#ifdef SSL_CB_LOOP
    C(SSL_CB_LOOP)
#endif
#ifdef SSL_CB_EXIT
    C(SSL_CB_EXIT)
#endif
#ifdef SSL_CB_READ
    C(SSL_CB_READ)
#endif
#ifdef SSL_CB_WRITE
    C(SSL_CB_WRITE)
#endif
#ifdef SSL_CB_ALERT
    C(SSL_CB_ALERT)
#endif
#ifdef SSL_CB_READ_ALERT
    C(SSL_CB_READ_ALERT)
#endif
#ifdef SSL_CB_WRITE_ALERT
    C(SSL_CB_WRITE_ALERT)
#endif
#ifdef SSL_CB_ACCEPT_LOOP
    C(SSL_CB_ACCEPT_LOOP)
#endif
#ifdef SSL_CB_ACCEPT_EXIT
    C(SSL_CB_ACCEPT_EXIT)
#endif
#ifdef SSL_CB_CONNECT_LOOP
    C(SSL_CB_CONNECT_LOOP)
#endif
#ifdef SSL_CB_CONNECT_EXIT
    C(SSL_CB_CONNECT_EXIT)
#endif
#ifdef SSL_CB_HANDSHAKE_START
    C(SSL_CB_HANDSHAKE_START)
#endif
#ifdef SSL_CB_HANDSHAKE_DONE
    C(SSL_CB_HANDSHAKE_DONE)
#endif
#ifdef SSL_MODE_RELEASE_BUFFERS
    C(SSL_MODE_RELEASE_BUFFERS)
#endif
#ifdef SSL_MODE_ENABLE_PARTIAL_WRITE
    C(SSL_MODE_ENABLE_PARTIAL_WRITE)
#endif
#ifdef SSL_MODE_ACCEPT_MOVING_WRITE_BUFFER
    C(SSL_MODE_ACCEPT_MOVING_WRITE_BUFFER)
#endif
#ifdef SSL_MODE_AUTO_RETRY
    C(SSL_MODE_AUTO_RETRY)
#endif
    C(TLS_ST_BEFORE)
    C(TLS_ST_OK)
#ifdef SSL3_VERSION
    C(SSL3_VERSION)
#endif
#ifdef TLS1_VERSION
    C(TLS1_VERSION)
#endif
#ifdef TLS1_1_VERSION
    C(TLS1_1_VERSION)
#endif
#ifdef TLS1_2_VERSION
    C(TLS1_2_VERSION)
#endif
#ifdef TLS1_3_VERSION
    C(TLS1_3_VERSION)
#endif
#ifdef TLSEXT_NAMETYPE_host_name
    C(TLSEXT_NAMETYPE_host_name)
#endif
#ifdef TLSEXT_STATUSTYPE_ocsp
    C(TLSEXT_STATUSTYPE_ocsp)
#endif
#ifdef X509_V_OK
    C(X509_V_OK)
#endif
#ifdef X509_V_ERR_UNABLE_TO_GET_ISSUER_CERT
    C(X509_V_ERR_UNABLE_TO_GET_ISSUER_CERT)
#endif
#ifdef X509_V_ERR_UNABLE_TO_GET_CRL
    C(X509_V_ERR_UNABLE_TO_GET_CRL)
#endif
#ifdef X509_V_ERR_UNABLE_TO_DECRYPT_CERT_SIGNATURE
    C(X509_V_ERR_UNABLE_TO_DECRYPT_CERT_SIGNATURE)
#endif
#ifdef X509_V_ERR_UNABLE_TO_DECRYPT_CRL_SIGNATURE
    C(X509_V_ERR_UNABLE_TO_DECRYPT_CRL_SIGNATURE)
#endif
#ifdef X509_V_ERR_UNABLE_TO_DECODE_ISSUER_PUBLIC_KEY
    C(X509_V_ERR_UNABLE_TO_DECODE_ISSUER_PUBLIC_KEY)
#endif
#ifdef X509_V_ERR_CERT_SIGNATURE_FAILURE
    C(X509_V_ERR_CERT_SIGNATURE_FAILURE)
#endif
#ifdef X509_V_ERR_CRL_SIGNATURE_FAILURE
    C(X509_V_ERR_CRL_SIGNATURE_FAILURE)
#endif
#ifdef X509_V_ERR_CERT_NOT_YET_VALID
    C(X509_V_ERR_CERT_NOT_YET_VALID)
#endif
#ifdef X509_V_ERR_CERT_HAS_EXPIRED
    C(X509_V_ERR_CERT_HAS_EXPIRED)
#endif
#ifdef X509_V_ERR_CRL_NOT_YET_VALID
    C(X509_V_ERR_CRL_NOT_YET_VALID)
#endif
#ifdef X509_V_ERR_CRL_HAS_EXPIRED
    C(X509_V_ERR_CRL_HAS_EXPIRED)
#endif
#ifdef X509_V_ERR_ERROR_IN_CERT_NOT_BEFORE_FIELD
    C(X509_V_ERR_ERROR_IN_CERT_NOT_BEFORE_FIELD)
#endif
#ifdef X509_V_ERR_ERROR_IN_CERT_NOT_AFTER_FIELD
    C(X509_V_ERR_ERROR_IN_CERT_NOT_AFTER_FIELD)
#endif
#ifdef X509_V_ERR_ERROR_IN_CRL_LAST_UPDATE_FIELD
    C(X509_V_ERR_ERROR_IN_CRL_LAST_UPDATE_FIELD)
#endif
#ifdef X509_V_ERR_ERROR_IN_CRL_NEXT_UPDATE_FIELD
    C(X509_V_ERR_ERROR_IN_CRL_NEXT_UPDATE_FIELD)
#endif
#ifdef X509_V_ERR_OUT_OF_MEM
    C(X509_V_ERR_OUT_OF_MEM)
#endif
#ifdef X509_V_ERR_DEPTH_ZERO_SELF_SIGNED_CERT
    C(X509_V_ERR_DEPTH_ZERO_SELF_SIGNED_CERT)
#endif
#ifdef X509_V_ERR_SELF_SIGNED_CERT_IN_CHAIN
    C(X509_V_ERR_SELF_SIGNED_CERT_IN_CHAIN)
#endif
#ifdef X509_V_ERR_UNABLE_TO_GET_ISSUER_CERT_LOCALLY
    C(X509_V_ERR_UNABLE_TO_GET_ISSUER_CERT_LOCALLY)
#endif
#ifdef X509_V_ERR_UNABLE_TO_VERIFY_LEAF_SIGNATURE
    C(X509_V_ERR_UNABLE_TO_VERIFY_LEAF_SIGNATURE)
#endif
#ifdef X509_V_ERR_CERT_CHAIN_TOO_LONG
    C(X509_V_ERR_CERT_CHAIN_TOO_LONG)
#endif
#ifdef X509_V_ERR_CERT_REVOKED
    C(X509_V_ERR_CERT_REVOKED)
#endif
#ifdef X509_V_ERR_INVALID_CA
    C(X509_V_ERR_INVALID_CA)
#endif
#ifdef X509_V_ERR_PATH_LENGTH_EXCEEDED
    C(X509_V_ERR_PATH_LENGTH_EXCEEDED)
#endif
#ifdef X509_V_ERR_INVALID_PURPOSE
    C(X509_V_ERR_INVALID_PURPOSE)
#endif
#ifdef X509_V_ERR_CERT_UNTRUSTED
    C(X509_V_ERR_CERT_UNTRUSTED)
#endif
#ifdef X509_V_ERR_CERT_REJECTED
    C(X509_V_ERR_CERT_REJECTED)
#endif
#ifdef X509_V_ERR_SUBJECT_ISSUER_MISMATCH
    C(X509_V_ERR_SUBJECT_ISSUER_MISMATCH)
#endif
#ifdef X509_V_ERR_AKID_SKID_MISMATCH
    C(X509_V_ERR_AKID_SKID_MISMATCH)
#endif
#ifdef X509_V_ERR_AKID_ISSUER_SERIAL_MISMATCH
    C(X509_V_ERR_AKID_ISSUER_SERIAL_MISMATCH)
#endif
#ifdef X509_V_ERR_KEYUSAGE_NO_CERTSIGN
    C(X509_V_ERR_KEYUSAGE_NO_CERTSIGN)
#endif
#ifdef X509_V_ERR_UNABLE_TO_GET_CRL_ISSUER
    C(X509_V_ERR_UNABLE_TO_GET_CRL_ISSUER)
#endif
#ifdef X509_V_ERR_UNHANDLED_CRITICAL_EXTENSION
    C(X509_V_ERR_UNHANDLED_CRITICAL_EXTENSION)
#endif
#ifdef X509_V_ERR_KEYUSAGE_NO_CRL_SIGN
    C(X509_V_ERR_KEYUSAGE_NO_CRL_SIGN)
#endif
#ifdef X509_V_ERR_UNHANDLED_CRITICAL_CRL_EXTENSION
    C(X509_V_ERR_UNHANDLED_CRITICAL_CRL_EXTENSION)
#endif
#ifdef X509_V_ERR_INVALID_NON_CA
    C(X509_V_ERR_INVALID_NON_CA)
#endif
#ifdef X509_V_ERR_PROXY_PATH_LENGTH_EXCEEDED
    C(X509_V_ERR_PROXY_PATH_LENGTH_EXCEEDED)
#endif
#ifdef X509_V_ERR_KEYUSAGE_NO_DIGITAL_SIGNATURE
    C(X509_V_ERR_KEYUSAGE_NO_DIGITAL_SIGNATURE)
#endif
#ifdef X509_V_ERR_PROXY_CERTIFICATES_NOT_ALLOWED
    C(X509_V_ERR_PROXY_CERTIFICATES_NOT_ALLOWED)
#endif
#ifdef X509_V_ERR_INVALID_EXTENSION
    C(X509_V_ERR_INVALID_EXTENSION)
#endif
#ifdef X509_V_ERR_INVALID_POLICY_EXTENSION
    C(X509_V_ERR_INVALID_POLICY_EXTENSION)
#endif
#ifdef X509_V_ERR_NO_EXPLICIT_POLICY
    C(X509_V_ERR_NO_EXPLICIT_POLICY)
#endif
#ifdef X509_V_ERR_DIFFERENT_CRL_SCOPE
    C(X509_V_ERR_DIFFERENT_CRL_SCOPE)
#endif
#ifdef X509_V_ERR_UNSUPPORTED_EXTENSION_FEATURE
    C(X509_V_ERR_UNSUPPORTED_EXTENSION_FEATURE)
#endif
#ifdef X509_V_ERR_UNNESTED_RESOURCE
    C(X509_V_ERR_UNNESTED_RESOURCE)
#endif
#ifdef X509_V_ERR_PERMITTED_VIOLATION
    C(X509_V_ERR_PERMITTED_VIOLATION)
#endif
#ifdef X509_V_ERR_EXCLUDED_VIOLATION
    C(X509_V_ERR_EXCLUDED_VIOLATION)
#endif
#ifdef X509_V_ERR_SUBTREE_MINMAX
    C(X509_V_ERR_SUBTREE_MINMAX)
#endif
#ifdef X509_V_ERR_UNSUPPORTED_CONSTRAINT_TYPE
    C(X509_V_ERR_UNSUPPORTED_CONSTRAINT_TYPE)
#endif
#ifdef X509_V_ERR_UNSUPPORTED_CONSTRAINT_SYNTAX
    C(X509_V_ERR_UNSUPPORTED_CONSTRAINT_SYNTAX)
#endif
#ifdef X509_V_ERR_UNSUPPORTED_NAME_SYNTAX
    C(X509_V_ERR_UNSUPPORTED_NAME_SYNTAX)
#endif
#ifdef X509_V_ERR_CRL_PATH_VALIDATION_ERROR
    C(X509_V_ERR_CRL_PATH_VALIDATION_ERROR)
#endif
#ifdef X509_V_ERR_HOSTNAME_MISMATCH
    C(X509_V_ERR_HOSTNAME_MISMATCH)
#endif
#ifdef X509_V_ERR_EMAIL_MISMATCH
    C(X509_V_ERR_EMAIL_MISMATCH)
#endif
#ifdef X509_V_ERR_IP_ADDRESS_MISMATCH
    C(X509_V_ERR_IP_ADDRESS_MISMATCH)
#endif
#ifdef X509_V_ERR_APPLICATION_VERIFICATION
    C(X509_V_ERR_APPLICATION_VERIFICATION)
#endif
#ifdef X509_V_FLAG_CRL_CHECK
    C(X509_V_FLAG_CRL_CHECK)
#endif
#ifdef X509_V_FLAG_CRL_CHECK_ALL
    C(X509_V_FLAG_CRL_CHECK_ALL)
#endif
#ifdef X509_V_FLAG_IGNORE_CRITICAL
    C(X509_V_FLAG_IGNORE_CRITICAL)
#endif
#ifdef X509_V_FLAG_X509_STRICT
    C(X509_V_FLAG_X509_STRICT)
#endif
#ifdef X509_V_FLAG_ALLOW_PROXY_CERTS
    C(X509_V_FLAG_ALLOW_PROXY_CERTS)
#endif
#ifdef X509_V_FLAG_POLICY_CHECK
    C(X509_V_FLAG_POLICY_CHECK)
#endif
#ifdef X509_V_FLAG_EXPLICIT_POLICY
    C(X509_V_FLAG_EXPLICIT_POLICY)
#endif
#ifdef X509_V_FLAG_INHIBIT_MAP
    C(X509_V_FLAG_INHIBIT_MAP)
#endif
#ifdef X509_V_FLAG_CHECK_SS_SIGNATURE
    C(X509_V_FLAG_CHECK_SS_SIGNATURE)
#endif
#ifdef X509_V_FLAG_PARTIAL_CHAIN
    C(X509_V_FLAG_PARTIAL_CHAIN)
#endif
#ifdef X509_V_FLAG_EXTENDED_CRL_SUPPORT
    C(X509_V_FLAG_EXTENDED_CRL_SUPPORT)
#endif
#ifdef X509_CHECK_FLAG_ALWAYS_CHECK_SUBJECT
    C(X509_CHECK_FLAG_ALWAYS_CHECK_SUBJECT)
#endif
#ifdef X509_CHECK_FLAG_NO_WILDCARDS
    C(X509_CHECK_FLAG_NO_WILDCARDS)
#endif
#ifdef X509_CHECK_FLAG_NO_PARTIAL_WILDCARDS
    C(X509_CHECK_FLAG_NO_PARTIAL_WILDCARDS)
#endif
#ifdef X509_CHECK_FLAG_MULTI_LABEL_WILDCARDS
    C(X509_CHECK_FLAG_MULTI_LABEL_WILDCARDS)
#endif
#ifdef X509_CHECK_FLAG_SINGLE_LABEL_SUBDOMAINS
    C(X509_CHECK_FLAG_SINGLE_LABEL_SUBDOMAINS)
#endif
#ifdef X509_CHECK_FLAG_NEVER_CHECK_SUBJECT
    C(X509_CHECK_FLAG_NEVER_CHECK_SUBJECT)
#endif
#ifdef X509_PURPOSE_SSL_CLIENT
    C(X509_PURPOSE_SSL_CLIENT)
#endif
#ifdef X509_PURPOSE_SSL_SERVER
    C(X509_PURPOSE_SSL_SERVER)
#endif
#ifdef X509_PURPOSE_NS_SSL_SERVER
    C(X509_PURPOSE_NS_SSL_SERVER)
#endif
#ifdef X509_PURPOSE_SMIME_SIGN
    C(X509_PURPOSE_SMIME_SIGN)
#endif
#ifdef X509_PURPOSE_SMIME_ENCRYPT
    C(X509_PURPOSE_SMIME_ENCRYPT)
#endif
#ifdef X509_PURPOSE_CRL_SIGN
    C(X509_PURPOSE_CRL_SIGN)
#endif
#ifdef X509_PURPOSE_ANY
    C(X509_PURPOSE_ANY)
#endif
#ifdef X509_PURPOSE_OCSP_HELPER
    C(X509_PURPOSE_OCSP_HELPER)
#endif
#ifdef X509_PURPOSE_TIMESTAMP_SIGN
    C(X509_PURPOSE_TIMESTAMP_SIGN)
#endif
};
}
V mod_ossl() {
    V m = new_module("_ossl", {});
    def(m, "function", [](const Args& a) -> V { const std::string& s = a[0].as<StrObj>()->s; for (auto& f : functions) if (s == f.name) return tuple({str(f.type), V::Int((int64_t)(intptr_t)f.at)}); return V::Nil(); });
    def(m, "constant", [](const Args& a) -> V { const std::string& s = a[0].as<StrObj>()->s; for (auto& c : constants) if (s == c.name) return V::Int(c.value); return V::Nil(); });
    def(m, "names", [](const Args&) -> V { std::vector<V> r; for (auto& f : functions) r.push_back(str(f.name)); for (auto& c : constants) r.push_back(str(c.name)); return list(std::move(r)); });
    return m;
}
}

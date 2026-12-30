"""What the package itself reads from its C bindings of OpenSSL. The functions of OpenSSL are not here: only pyOpenSSL calls them."""
import cryptography


class _Lib:
    def __getattr__(self, name): raise AttributeError(f"OpenSSL's {name} cannot be called from Python code translated by Viper")


class _FFI:
    def string(self, data, maxlen=-1): return data if maxlen < 0 else data[:maxlen]

    def __getattr__(self, name): raise AttributeError(f"cffi's {name} is not available in Python code translated by Viper")


def _version():
    from cryptography.hazmat.bindings._rust import openssl
    return openssl.openssl_version()


ffi, lib = _FFI(), _Lib()
lib.CRYPTOGRAPHY_PACKAGE_VERSION = cryptography.__version__.encode()
lib.OpenSSL_version_num = _version
for _n in ("SET_CERT_CB", "TLS_ST", "SIGALGS", "PSK", "PSK_TLSv1_3", "CUSTOM_EXT", "TLSv1_3_FUNCTIONS", "TLSv1_3_HS_FUNCTIONS", "SSL_VERIFY_CLIENT_POST_HANDSHAKE", "VERIFIED_CHAIN", "SRTP", "DTLS_GET_DATA_MTU", "SSL_COOKIE", "PRIME_CHECKS", "UNEXPECTED_EOF_WHILE_READING",
           "SSL_OP_IGNORE_UNEXPECTED_EOF", "GET_EXTMS_SUPPORT", "SSL_GET0_GROUP_NAME", "EVP_PKEY_DHX", "IMPLICIT_RSA_REJECTION", "KEYLOG", "NEXTPROTONEG"):
    setattr(lib, "Cryptography_HAS_" + _n, 1)
lib.Cryptography_HAS_SSL_ST = lib.Cryptography_HAS_ENGINE = 0

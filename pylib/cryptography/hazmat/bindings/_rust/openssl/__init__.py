import _crypt
from cryptography.hazmat.bindings._rust._args import OpenSSLError, openssl_failed

_version = _crypt.version()
CRYPTOGRAPHY_IS_LIBRESSL = CRYPTOGRAPHY_IS_BORINGSSL = CRYPTOGRAPHY_IS_AWSLC = False
CRYPTOGRAPHY_OPENSSL_309_OR_GREATER = _version[0] >= 0x30000090
CRYPTOGRAPHY_OPENSSL_320_OR_GREATER = _version[0] >= 0x30200000
CRYPTOGRAPHY_OPENSSL_330_OR_GREATER = _version[0] >= 0x30300000
CRYPTOGRAPHY_OPENSSL_350_OR_GREATER = _version[0] >= 0x30500000


class Providers:
    __module__ = "cryptography.hazmat.bindings._rust"


_providers = Providers()
_legacy_provider_loaded = _crypt.has_cipher("BF-CBC")


def openssl_version(): return _version[0]


def openssl_version_text(): return _version[1]


def raise_openssl_error(): openssl_failed(_crypt.errors())


def capture_error_stack(): return [OpenSSLError(e) for e in _crypt.errors()]


def is_fips_enabled(): return False


def enable_fips(providers): raise NotImplementedError("Viper has no FIPS provider of OpenSSL")


from cryptography.hazmat.bindings._rust.openssl import aead, ciphers, cmac, dh, dsa, ec, ed25519, ed448, hashes, hmac, hpke, kdf, keys, keywrap, mldsa, mlkem, poly1305, rsa, x25519, x448

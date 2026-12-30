from cryptography.hazmat.bindings._rust._args import Enum, enum


class Encoding(Enum):
    __module__ = "cryptography.hazmat.primitives._serialization"
    __slots__ = ()


class PrivateFormat(Enum):
    __module__ = "cryptography.hazmat.primitives._serialization"
    __slots__ = ()

    def encryption_builder(self):
        if self is not PrivateFormat.OpenSSH and self is not PrivateFormat.PKCS12:
            raise ValueError("encryption_builder only supported with PrivateFormat.OpenSSH and PrivateFormat.PKCS12")
        from cryptography.hazmat.primitives._serialization import KeySerializationEncryptionBuilder
        return KeySerializationEncryptionBuilder(self)


class PublicFormat(Enum):
    __module__ = "cryptography.hazmat.primitives._serialization"
    __slots__ = ()


class ParameterFormat(Enum):
    __module__ = "cryptography.hazmat.primitives._serialization"
    __slots__ = ()


enum(Encoding, "PEM DER OpenSSH Raw X962 SMIME")
enum(PrivateFormat, "PKCS8 TraditionalOpenSSL Raw OpenSSH PKCS12")
enum(PublicFormat, "SubjectPublicKeyInfo PKCS1 OpenSSH Raw CompressedPoint UncompressedPoint")
enum(ParameterFormat, "PKCS3")

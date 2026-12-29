"""The types behind the standard ssl.py, on top of the native _tls module (OpenSSL)."""
import os as _os
import re as _re
import weakref as _weakref
import _tls

ALERT_DESCRIPTION_ACCESS_DENIED = 49
ALERT_DESCRIPTION_BAD_CERTIFICATE = 42
ALERT_DESCRIPTION_BAD_CERTIFICATE_HASH_VALUE = 114
ALERT_DESCRIPTION_BAD_CERTIFICATE_STATUS_RESPONSE = 113
ALERT_DESCRIPTION_BAD_RECORD_MAC = 20
ALERT_DESCRIPTION_CERTIFICATE_EXPIRED = 45
ALERT_DESCRIPTION_CERTIFICATE_REVOKED = 44
ALERT_DESCRIPTION_CERTIFICATE_UNKNOWN = 46
ALERT_DESCRIPTION_CERTIFICATE_UNOBTAINABLE = 111
ALERT_DESCRIPTION_CLOSE_NOTIFY = 0
ALERT_DESCRIPTION_DECODE_ERROR = 50
ALERT_DESCRIPTION_DECOMPRESSION_FAILURE = 30
ALERT_DESCRIPTION_DECRYPT_ERROR = 51
ALERT_DESCRIPTION_HANDSHAKE_FAILURE = 40
ALERT_DESCRIPTION_ILLEGAL_PARAMETER = 47
ALERT_DESCRIPTION_INSUFFICIENT_SECURITY = 71
ALERT_DESCRIPTION_INTERNAL_ERROR = 80
ALERT_DESCRIPTION_NO_RENEGOTIATION = 100
ALERT_DESCRIPTION_PROTOCOL_VERSION = 70
ALERT_DESCRIPTION_RECORD_OVERFLOW = 22
ALERT_DESCRIPTION_UNEXPECTED_MESSAGE = 10
ALERT_DESCRIPTION_UNKNOWN_CA = 48
ALERT_DESCRIPTION_UNKNOWN_PSK_IDENTITY = 115
ALERT_DESCRIPTION_UNRECOGNIZED_NAME = 112
ALERT_DESCRIPTION_UNSUPPORTED_CERTIFICATE = 43
ALERT_DESCRIPTION_UNSUPPORTED_EXTENSION = 110
ALERT_DESCRIPTION_USER_CANCELLED = 90
CERT_NONE = 0
CERT_OPTIONAL = 1
CERT_REQUIRED = 2
ENCODING_DER = 2
ENCODING_PEM = 1
HAS_ALPN = True
HAS_ECDH = True
HAS_NPN = False
HAS_PSK = False
HAS_SNI = True
HAS_SSLv2 = False
HAS_SSLv3 = False
HAS_TLS_UNIQUE = False
HAS_TLSv1 = True
HAS_TLSv1_1 = True
HAS_TLSv1_2 = True
HAS_TLSv1_3 = True
HOSTFLAG_ALWAYS_CHECK_SUBJECT = 1
HOSTFLAG_MULTI_LABEL_WILDCARDS = 8
HOSTFLAG_NEVER_CHECK_SUBJECT = 32
HOSTFLAG_NO_PARTIAL_WILDCARDS = 4
HOSTFLAG_NO_WILDCARDS = 2
HOSTFLAG_SINGLE_LABEL_SUBDOMAINS = 16
OP_ALL = 2147483728
OP_CIPHER_SERVER_PREFERENCE = 4194304
OP_ENABLE_KTLS = 8
OP_ENABLE_MIDDLEBOX_COMPAT = 1048576
OP_IGNORE_UNEXPECTED_EOF = 128
OP_LEGACY_SERVER_CONNECT = 4
OP_NO_COMPRESSION = 131072
OP_NO_RENEGOTIATION = 1073741824
OP_NO_SSLv2 = 0
OP_NO_SSLv3 = 33554432
OP_NO_TICKET = 16384
OP_NO_TLSv1 = 67108864
OP_NO_TLSv1_1 = 268435456
OP_NO_TLSv1_2 = 134217728
OP_NO_TLSv1_3 = 536870912
OP_SINGLE_DH_USE = 0
OP_SINGLE_ECDH_USE = 0
PROTOCOL_SSLv23 = 2
PROTOCOL_TLS = 2
PROTOCOL_TLS_CLIENT = 16
PROTOCOL_TLS_SERVER = 17
PROTOCOL_TLSv1 = 3
PROTOCOL_TLSv1_1 = 4
PROTOCOL_TLSv1_2 = 5
PROTO_MAXIMUM_SUPPORTED = -1
PROTO_MINIMUM_SUPPORTED = -2
PROTO_SSLv3 = 768
PROTO_TLSv1 = 769
PROTO_TLSv1_1 = 770
PROTO_TLSv1_2 = 771
PROTO_TLSv1_3 = 772
SSL_ERROR_EOF = 8
SSL_ERROR_INVALID_ERROR_CODE = 10
SSL_ERROR_SSL = 1
SSL_ERROR_SYSCALL = 5
SSL_ERROR_WANT_CONNECT = 7
SSL_ERROR_WANT_READ = 2
SSL_ERROR_WANT_WRITE = 3
SSL_ERROR_WANT_X509_LOOKUP = 4
SSL_ERROR_ZERO_RETURN = 6
VERIFY_ALLOW_PROXY_CERTS = 64
VERIFY_CRL_CHECK_CHAIN = 12
VERIFY_CRL_CHECK_LEAF = 4
VERIFY_DEFAULT = 0
VERIFY_X509_PARTIAL_CHAIN = 524288
VERIFY_X509_STRICT = 32
VERIFY_X509_TRUSTED_FIRST = 32768
_DEFAULT_CIPHERS = '@SECLEVEL=2:ECDH+AESGCM:ECDH+CHACHA20:ECDH+AES:DHE+AES:!aNULL:!eNULL:!aDSS:!SHA1:!AESCCM'
OPENSSL_VERSION, OPENSSL_VERSION_NUMBER = _tls.openssl_version, _tls.openssl_number
OPENSSL_VERSION_INFO = _OPENSSL_API_VERSION = (OPENSSL_VERSION_NUMBER >> 28, OPENSSL_VERSION_NUMBER >> 20 & 255, 0,
                                               OPENSSL_VERSION_NUMBER >> 4 & 255, 0)


class SSLError(OSError):
    library = reason = None

    def __str__(self):
        return self.strerror if isinstance(self.strerror, str) else str(self.args)


class SSLZeroReturnError(SSLError): pass
class SSLWantReadError(SSLError): pass
class SSLWantWriteError(SSLError): pass
class SSLSyscallError(SSLError): pass
class SSLEOFError(SSLError): pass
class SSLCertVerificationError(SSLError, ValueError): pass


def _error(f, host=None):
    """Exception for a failure tuple of _tls: (kind, library, reason, code, verify code, verify message)."""
    kind, lib, text, code, vcode, vmsg = f
    simple = {"want_read": (SSLWantReadError, 2, "The operation did not complete (read)"),
              "want_write": (SSLWantWriteError, 3, "The operation did not complete (write)"),
              "zero": (SSLZeroReturnError, 6, "TLS/SSL connection has been closed (EOF)"),
              "eof": (SSLEOFError, 8, "EOF occurred in violation of protocol"),
              "syscall": (SSLSyscallError, 5, "Some I/O error occurred")}
    if kind in simple and not (kind == "eof" and text):
        cls, no, msg = simple[kind]
        return cls(no, msg + " (_ssl.c)")
    cls = {"verify": SSLCertVerificationError, "eof": SSLEOFError}.get(kind, SSLError)
    library = {"SSL routines": "SSL", "x509 certificate routines": "X509"}.get(lib, lib.replace(" routines", "").upper() or None)
    reason = _re.sub(r"[^A-Z0-9]+", "_", text.upper()).strip("_") or None
    if kind == "verify":
        if vcode == 62:
            vmsg = f"Hostname mismatch, certificate is not valid for '{host}'."
        elif vcode == 64:
            vmsg = f"IP address mismatch, certificate is not valid for '{host}'."
        text += ": " + vmsg
    head = f"[{library}: {reason}] " if library and reason else f"[{library}] " if library else ""
    e = cls(8 if kind == "eof" else 1, f"{head}{text or 'unknown error'} (_ssl.c)")
    e.library, e.reason = library, reason
    if kind == "verify":
        e.verify_code, e.verify_message = vcode, vmsg
    return e


def _check(r, host=None):
    if isinstance(r, tuple) and len(r) == 6:
        raise _error(r, host)
    return r


def _data(b):
    if isinstance(b, str):
        raise TypeError("a bytes-like object is required, not 'str'")
    return bytes(b)


class SSLSession: pass


class MemoryBIO:
    def __init__(self):
        self._bio, self._ended = _check(_tls.bio()), False

    def read(self, size=-1, /): return _tls.bio_read(self._bio, _whole(size))

    def write(self, b, /):
        if isinstance(b, str) or not isinstance(b, (bytes, bytearray, memoryview)) and not hasattr(type(b), "__buffer__"):
            raise TypeError(f"a bytes-like object is required, not '{type(b).__name__}'")
        if self._ended:
            raise SSLError("cannot write() after write_eof()")
        return _check(_tls.bio_write(self._bio, memoryview(b).tobytes()))

    def write_eof(self):
        self._ended = True
        _tls.bio_eof(self._bio)

    @property
    def pending(self): return _tls.bio_pending(self._bio)

    @property
    def eof(self): return self._ended and not self.pending


class _SSLContext:
    def __new__(cls, protocol):
        self = object.__new__(cls)
        if protocol not in (PROTOCOL_TLS, PROTOCOL_TLS_CLIENT, PROTOCOL_TLS_SERVER, 3, 4, 5):
            raise ValueError("invalid or unsupported protocol version")
        self._protocol, self._keep = protocol, None
        self._ctx = _check(_tls.context(0 if protocol == PROTOCOL_TLS_CLIENT else 1 if protocol == PROTOCOL_TLS_SERVER else 2))
        self._check, self._mode = False, CERT_NONE
        self._host_flags = HOSTFLAG_NO_PARTIAL_WILDCARDS
        self._alpn = None
        self._keylog = self._keylog_keep = self._callback = self._sni = self._sni_keep = None
        self.post_handshake_auth = False
        _tls.options(self._ctx, OP_ALL | OP_NO_SSLv3 | OP_CIPHER_SERVER_PREFERENCE | OP_NO_COMPRESSION
                     | OP_ENABLE_MIDDLEBOX_COMPAT)
        _tls.verify_flags(self._ctx, VERIFY_X509_TRUSTED_FIRST)
        self._min, self._max = (768 + protocol - 2,) * 2 if protocol in (3, 4, 5) else (PROTO_TLSv1_2, PROTO_MAXIMUM_SUPPORTED)
        self._versions()
        if not _tls.ciphers(self._ctx, _DEFAULT_CIPHERS):
            raise SSLError("No cipher can be selected.")
        _tls.set_verify(self._ctx, CERT_NONE)
        if protocol == PROTOCOL_TLS_CLIENT:
            self._mode, self._check = CERT_REQUIRED, True
            _tls.set_verify(self._ctx, CERT_REQUIRED)
        return self

    def __init__(self, *a, **k): pass

    @property
    def keylog_filename(self): return self._keylog

    @keylog_filename.setter
    def keylog_filename(self, name):
        if name is not None:
            if not isinstance(name, (str, bytes)) and not hasattr(type(name), "__fspath__"):
                raise TypeError(f"str file path expected under Windows, got {type(name)}" if _os.name == "nt" else f"expected str, bytes or os.PathLike object, not {type(name).__name__}")
            path = _os.fsdecode(name)
            with open(path, "ab") as f:
                if not f.tell():
                    f.write(b"# TLS secrets log file, generated by OpenSSL / Python\n")
        self._keylog_keep = _tls.keylog(self._ctx, None if name is None else path)
        self._keylog = name

    @property
    def num_tickets(self): return _tls.tickets(self._ctx, None)

    @num_tickets.setter
    def num_tickets(self, n):
        n = _whole(n)
        if n < 0:
            raise ValueError("value must be non-negative")
        if self._protocol != PROTOCOL_TLS_SERVER:
            raise ValueError("SSLContext is not a server context.")
        _tls.tickets(self._ctx, n)

    @property
    def sni_callback(self): return self._sni

    @sni_callback.setter
    def sni_callback(self, f):
        if f is not None and not callable(f):
            raise TypeError("not a callable object")
        if self._protocol == PROTOCOL_TLS_CLIENT:
            raise ValueError("sni_callback cannot be set on TLS_CLIENT context")
        me = _weakref.ref(self)
        keep = _tls.on_sni(self._ctx, None if f is None else lambda key, name: _asked(me, key, name))
        self._sni, self._sni_keep = f, keep

    def _versions(self):
        _check(_tls.versions(self._ctx, max(self._min, 0), max(self._max, 0)))

    @property
    def protocol(self): return self._protocol

    @property
    def check_hostname(self): return self._check

    @check_hostname.setter
    def check_hostname(self, value):
        self._check = bool(value)
        if value and self._mode == CERT_NONE:
            self._set_mode(CERT_REQUIRED)

    def _set_mode(self, value):
        self._mode = int(value)
        _tls.set_verify(self._ctx, self._mode)

    @property
    def verify_mode(self): return self._mode

    @verify_mode.setter
    def verify_mode(self, value):
        if value not in (CERT_NONE, CERT_OPTIONAL, CERT_REQUIRED):
            raise ValueError("invalid value for verify_mode")
        if value == CERT_NONE and self._check:
            raise ValueError("Cannot set verify_mode to CERT_NONE when check_hostname is enabled.")
        self._set_mode(value)

    @property
    def verify_flags(self): return _tls.verify_flags(self._ctx, None)

    @verify_flags.setter
    def verify_flags(self, value): _tls.verify_flags(self._ctx, int(value))

    @property
    def options(self): return _tls.options(self._ctx, None)

    @options.setter
    def options(self, value): _tls.options(self._ctx, int(value))

    @property
    def minimum_version(self): return self._min

    @minimum_version.setter
    def minimum_version(self, value):
        value = _version(value)
        self._min = PROTO_TLSv1_3 if value == PROTO_MAXIMUM_SUPPORTED else value
        self._versions()

    @property
    def maximum_version(self): return self._max

    @maximum_version.setter
    def maximum_version(self, value):
        value = _version(value)
        self._max = PROTO_TLSv1 if value == PROTO_MINIMUM_SUPPORTED else value
        self._versions()

    @property
    def _msg_callback(self): return self._callback

    @_msg_callback.setter
    def _msg_callback(self, value):
        if value is not None:
            raise NotImplementedError("SSLContext._msg_callback is not supported by Viper")

    def set_ciphers(self, ciphers):
        if not _tls.ciphers(self._ctx, ciphers):
            raise SSLError("No cipher can be selected.")

    def _set_alpn_protocols(self, protos): _tls.alpn(self._ctx, bytes(protos))
    def set_default_verify_paths(self): _tls.load_default(self._ctx)

    def load_verify_locations(self, cafile=None, capath=None, cadata=None):
        if cafile is None and capath is None and cadata is None:
            raise TypeError("cafile, capath and cadata cannot be all omitted")
        _paths(cafile, capath)
        if cafile is not None and not _os.path.exists(cafile):
            raise FileNotFoundError(2, "No such file or directory")
        if cafile is not None or capath is not None:
            _check(_tls.load_files(self._ctx, None if cafile is None else _os.fspath(cafile),
                                   None if capath is None else _os.fspath(capath)))
        if cadata is not None:
            text = isinstance(cadata, str)
            if text and not cadata.isascii() or not text and not isinstance(cadata, (bytes, bytearray, memoryview)):
                raise TypeError("cadata should be an ASCII string or a bytes-like object")
            if not cadata:
                raise ValueError("Empty certificate data")
            r = _tls.load_data(self._ctx, cadata if text else bytes(cadata), not text)
            if r != "none":
                _check(r)
            else:
                raise SSLError(0, "no start line: cadata does not contain a certificate (_ssl.c)" if text
                               else "not enough data: cadata does not contain a certificate (_ssl.c)")

    def load_cert_chain(self, certfile, keyfile=None, password=None):
        _paths(certfile, keyfile)
        for f in (certfile, keyfile):
            if f is not None and not _os.path.exists(f):
                raise FileNotFoundError(2, "No such file or directory")
        if callable(password):
            password = password()
        _check(_tls.load_chain(self._ctx, _os.fspath(certfile), None if keyfile is None else _os.fspath(keyfile), password))

    def cert_store_stats(self):
        x509, crl, ca = _tls.store_stats(self._ctx)
        return {"x509": x509, "crl": crl, "x509_ca": ca}

    def get_ca_certs(self, binary_form=False): return _tls.ca_certs(self._ctx, binary_form)

    def _wrap_socket(self, sock, server_side, server_hostname=None, *, owner=None, session=None):
        return _SSLSocket(self, sock, server_side, server_hostname)

    def _wrap_bio(self, incoming, outgoing, server_side, server_hostname=None, *, owner=None, session=None):
        for b in (incoming, outgoing):
            if not isinstance(b, MemoryBIO):
                raise TypeError(f"_wrap_bio() argument must be _ssl.MemoryBIO, not {type(b).__name__}")
        return _SSLSocket(self, owner, server_side, server_hostname, (incoming, outgoing))


def _whole(n):
    if not hasattr(type(n), "__index__"):
        raise TypeError(f"'{type(n).__name__}' object cannot be interpreted as an integer")
    return n.__index__()


def _version(v):
    v = _whole(v)
    if v not in (PROTO_MINIMUM_SUPPORTED, PROTO_MAXIMUM_SUPPORTED, 768, 769, 770, 771, 772):
        raise ValueError(f"Unsupported TLS/SSL version 0x{v:x}")
    return v


_live = _weakref.WeakValueDictionary()          # connections by the address of their native object


def _asked(context, key, name):
    context, s = context(), _live.get(key)
    if context is None or s is None or context._sni is None:
        return None
    sock = s._sock()
    if sock is None:
        return 40                                   # handshake failure, as when the callback raises
    try:
        r = context._sni(sock, name, context)
    except BaseException as e:
        _unraisable(e, context._sni)
        return 40
    if r is None or isinstance(r, int):
        return r
    _unraisable(TypeError(f"'{type(r).__name__}' object cannot be interpreted as an integer"), r)
    return 80


def _unraisable(e, what):
    import sys
    import types
    sys.unraisablehook(types.SimpleNamespace(exc_type=type(e), exc_value=e, exc_traceback=e.__traceback__, err_msg=None, object=what))


class _SSLSocket:
    session = None
    session_reused = False

    def __init__(self, context, sock, server_side, server_hostname, bios=None):
        if server_hostname is not None:
            if ("\0" if isinstance(server_hostname, str) else b"\0") in server_hostname:
                raise TypeError(f"argument must be encoded string without null bytes, not {type(server_hostname).__name__}")
            if isinstance(server_hostname, bytes):
                server_hostname = server_hostname.decode("ascii")
            if not server_hostname or server_hostname.startswith("."):
                raise ValueError("server_hostname cannot be an empty string or start with a leading dot.")
            if not server_hostname.isascii():
                server_hostname = server_hostname.encode("idna").decode("ascii")
        self._context, self._first = context, context
        self.server_side, self.server_hostname = server_side, server_hostname
        self._sock, self._done, self._bios = (lambda: None) if sock is None else _weakref.ref(sock), False, bios
        self._ssl = _check(_tls.connection(context._ctx, (bios[0]._bio, bios[1]._bio) if bios else sock.fileno(), server_side, server_hostname,
                                           context._check and not server_side, context._host_flags))

        _live[_tls.address(self._ssl)] = self

    @property
    def context(self): return self._context

    @context.setter
    def context(self, c):
        if not isinstance(c, _SSLContext):
            raise TypeError("The value must be a SSLContext")
        _tls.set_context(self._ssl, c._ctx)
        self._context = c

    @property
    def owner(self): return self._sock()

    @owner.setter
    def owner(self, sock): self._sock = _weakref.ref(sock)

    def _run(self, what, f, *a):
        if self._bios:
            return _check(f(self._ssl, *a, 0), self.server_hostname)
        sock = self._sock()
        if sock is None or sock.fileno() < 0:
            raise OSError(9, "Bad file descriptor")
        try:
            return _check(f(self._ssl, *a, sock.gettimeout()), self.server_hostname)
        except TimeoutError as e:
            if e.errno is not None:
                raise
            raise TimeoutError(f"The {what} operation timed out") from None

    def do_handshake(self):
        self._run("handshake", _tls.handshake)
        self._done = True

    def read(self, size=1024, buffer=None):
        if buffer is not None and (size <= 0 or size > len(buffer)):
            size = len(buffer)
        if size < 0:
            raise ValueError("size should not be negative")
        data = self._run("read", _tls.read, size)
        if buffer is None:
            return data
        memoryview(buffer)[:len(data)] = data
        return len(data)

    def write(self, data): return self._run("write", _tls.write, _data(data))

    def shutdown(self):
        self._run("shutdown", _tls.shutdown)
        return None if self._bios else self._sock()

    def getpeercert(self, binary_form=False):
        if not self._done:
            raise ValueError("handshake not done yet")
        return _tls.peer_cert(self._ssl, binary_form)

    def pending(self): return _tls.pending(self._ssl)
    def version(self): return _tls.version(self._ssl)
    def cipher(self): return _tls.cipher(self._ssl)
    def selected_alpn_protocol(self): return _tls.alpn_selected(self._ssl)
    def compression(self): return None
    def shared_ciphers(self): return None


def enum_certificates(store_name): return [(der, "x509_asn", trust) for der, trust in _tls.enum_store(store_name)]
def enum_crls(store_name): return []
def get_default_verify_paths(): return _tls.default_paths()


def _paths(*names):
    for f in names:
        if f is not None and "\0" in _os.fsdecode(f):
            raise ValueError("embedded null byte")


def txt2obj(txt, name=False):
    r = _tls.find_object(txt, name)
    if r is None:
        raise ValueError(f"unknown object '{txt[:100]}'")
    return r


def nid2obj(nid):
    r = _tls.find_nid(nid)
    if r is None:
        raise ValueError(f"unknown NID {nid}")
    return r


def RAND_bytes(n):
    if n < 0:
        raise ValueError("num must be positive")
    return _tls.random(n)


def RAND_status(): return True
def RAND_add(string, entropy): pass

"""What the compiled half of cryptography does with its arguments: conversions, enumerations and errors."""
import _crypt


def _note(e, name):
    if name is not None:
        e.add_note(f"while processing '{name}'")
    return e


def buf(x, name="data"):
    """The bytes of any buffer."""
    if type(x) is bytes:
        return x
    try:
        m = memoryview(x)
        if m.format not in ("B", "b", "c"):
            raise TypeError
    except TypeError:
        more = "\nDid you mean to pass a bytestring instead?" if isinstance(x, str) else ""
        raise _note(TypeError(f'Cannot convert "{type(x)}" instance to a buffer.{more}'), name) from None
    if not m.c_contiguous:
        raise _note(BufferError("Buffer is not contiguous."), name)
    return m.tobytes()


def room(x, name="buf"):
    """A buffer to write into."""
    try:
        m = memoryview(x)
    except TypeError:
        raise _note(TypeError(f'Cannot convert "{type(x)}" instance to a buffer.'), name) from None
    if m.readonly:
        raise _note(TypeError("Buffer is not writable."), name)
    if not m.c_contiguous:
        raise _note(BufferError("Buffer is not contiguous."), name)
    return m.cast("B")


def fill(m, r, size):
    """Writes a result of a known size."""
    m[:] = r
    return size


def fits(m, size, data=b""):
    if len(m) != size:
        raise ValueError(f"buffer must be {size} bytes")
    apart(data, m)


def apart(data, m):
    """The results must not go over what they are made from."""
    if type(data) is not bytes and _crypt.overlap(memoryview(data), m):
        raise ValueError("data and buf must not overlap")


def exact(x, name, kind=bytes, none=False):
    if x is None and none or isinstance(x, kind):
        return x
    raise _note(TypeError(f"'{type(x).__name__}' object is not an instance of '{kind.__name__}'"), name)


def number(x, name, bits=64, signed=False):
    if not hasattr(type(x), "__index__"):
        raise _note(TypeError(f"'{type(x).__name__}' object cannot be interpreted as an integer"), name)
    n = x.__index__()
    if signed:
        if not -1 << bits - 1 <= n < 1 << bits - 1:
            raise _note(OverflowError("Python int too large to convert to C long"), name)
    elif n < 0:
        raise _note(OverflowError("can't convert negative int to unsigned"), name)
    elif n >> bits:
        raise _note(OverflowError("int too big to convert" if bits == 64 else "out of range integral type conversion attempted"), name)
    return n


def enum(cls, names):
    """The values of an enumeration of Rust: attributes of its class, which makes no others."""
    for i, n in enumerate(names.split()):
        x = object.__new__(cls)
        x._name, x._value = n, i
        setattr(cls, n, x)
    return cls


class Enum:
    __slots__ = ("_name", "_value")

    def __new__(cls, *args, **kwargs):
        raise TypeError(f"cannot create '{cls.__module__}.{cls.__qualname__}' instances")

    def __repr__(self): return f"{type(self).__name__}.{self._name}"

    def __int__(self): return self._value

    def __eq__(self, other): return self is other if type(other) is type(self) else NotImplemented

    def __hash__(self): return hash((type(self).__name__, self._value))

    def __copy__(self): return self

    def __deepcopy__(self, memo): return self


def finalized():
    from cryptography.exceptions import AlreadyFinalized
    return AlreadyFinalized("Context was already finalized.")


def unsupported(message, reason=None):
    from cryptography.exceptions import UnsupportedAlgorithm, _Reasons
    return UnsupportedAlgorithm(message) if reason is None else UnsupportedAlgorithm(message, getattr(_Reasons, reason))


class OpenSSLError:
    __module__ = "cryptography.hazmat.bindings._rust.openssl"
    __slots__ = ("_e",)

    def __init__(self, e): self._e = e

    @property
    def lib(self): return self._e[1]

    @property
    def reason(self): return self._e[2]

    @property
    def reason_text(self): return self._e[3]

    def __repr__(self): return f"<OpenSSLError(code={self._e[0]}, lib={self._e[1]}, reason={self._e[2]}, reason_text={self._e[3].decode()})>"


def openssl_failed(errors):
    from cryptography.exceptions import InternalError
    s = " " * 20
    raise InternalError("Unknown OpenSSL error. This error is commonly encountered\n" + s + "when another library is not cleaning up the OpenSSL error\n" + s + "stack. If you are using cryptography with another library\n"
                        + s + "that uses OpenSSL try disabling it before reporting a bug.\n" + s + "Otherwise please file an issue at\n" + s + "https://github.com/pyca/cryptography/issues with\n"
                        + s + f"information on how to reproduce this. ({', '.join(e[4] for e in errors) or 'OpenSSL error'})", [OpenSSLError(e) for e in errors])


_crypt.on_error(openssl_failed)

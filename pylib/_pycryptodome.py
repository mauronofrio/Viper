"""Crypto.Util._raw_api of pycryptodome (and pycryptodomex) for Viper: the C functions are inside the program and take only integers and pointers.

Buffers for C code are bytearrays, a pointer to a pointer is the bytearray that holds it. Neither ctypes nor cffi is there."""
import _rawcall

backend = "viper"
null_pointer = None


class _Library:
    def __init__(self, name, cdecl):
        try:
            self._at = _rawcall.module(name)._functions
        except ImportError:
            raise OSError(f"Cannot load native module '{name}'") from None
        self._cdecl = cdecl

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        at = self._at.get(name)
        if at is None:
            raise AttributeError(f"function '{name}' not found")
        text, i = self._cdecl, 0
        while (i := text.find(name, i)) >= 0:                    # what stands before "name("
            if text[i + len(name):].lstrip().startswith("(") and not (text[i - 1:i].isalnum() or text[i - 1:i] == "_"):
                break
            i += 1
        before = text[:i].rstrip() if i > 0 else "int"
        kind = "v" if before.endswith("void") else "i" if before.endswith("int") else "l"
        f = self.__dict__[name] = _rawcall.function(at, kind)
        return f


def load_lib(name, cdecl):
    raise OSError(f"Cannot load library '{name}'")


def load_pycryptodome_raw_lib(name, cdecl):
    """Load a shared library and return a handle to it."""
    return _Library(name, cdecl)


def _number(bits):
    def convert(x):
        if not isinstance(x, int):
            raise TypeError(f"an integer is required (got type {type(x).__name__})")
        return x & ((1 << bits) - 1)
    return convert


c_size_t = c_ulonglong = _number(64)
c_uint = c_ulong = _number(32)


def c_ubyte(c):
    if not 0 <= c < 256:
        raise OverflowError()
    return c


def create_string_buffer(init_or_size, size=None):
    """Allocate the given amount of bytes (initially set to 0)"""
    if isinstance(init_or_size, bytes):
        r = bytearray(max(len(init_or_size) + 1, size or 0))
        r[:len(init_or_size)] = init_or_size
        return r
    if size:
        raise ValueError("Size must be specified once only")
    return bytearray(init_or_size)


create_output_buffer = bytearray
_MIN_BYTES_OUTPUT = 64 * 1024
_is_pypy = False


def get_c_string(c_string):
    """Convert a C string into a Python byte sequence"""
    return bytes(c_string).partition(b"\0")[0]


def get_raw_buffer(buf):
    """Convert a C buffer into a Python byte sequence"""
    return bytes(buf)


def c_uint8_ptr(data):
    """Pass data to C code"""
    if isinstance(data, memoryview):
        return memoryview(data) if data.format == "B" and data.ndim == 1 else data.cast("B")
    if isinstance(data, bytes):
        return data
    if isinstance(data, bytearray):
        return memoryview(data)                     # its size cannot change as long as this is there, and its length is the true one
    raise TypeError(f"Object type {type(data)} cannot be passed to C code")


def c_uint8_ptr_len(data):
    ptr = c_uint8_ptr(data)
    return ptr, bytes.__len__(ptr) if isinstance(ptr, bytes) else len(ptr)


class c_uint8_ptr_out:
    """Pass a buffer to C code that writes into it"""
    def __init__(self, data): self._data = data
    def __enter__(self): return c_uint8_ptr(self._data)
    def __exit__(self, *exc): pass


class _VoidPointer:
    """Model a newly allocated pointer to void"""
    def __init__(self): self._p = bytearray(8)
    def get(self): return int.from_bytes(self._p, "little")
    def address_of(self): return self._p


def VoidPointer(): return _VoidPointer()


class SmartPointer:
    """Class to hold a non-managed piece of memory"""
    def __init__(self, raw_pointer, destructor):
        self._raw_pointer = raw_pointer
        self._destructor = destructor

    def get(self): return self._raw_pointer

    def release(self):
        rp, self._raw_pointer = self._raw_pointer, None
        return rp

    def __del__(self):
        try:
            if self._raw_pointer is not None:
                self._destructor(self._raw_pointer)
                self._raw_pointer = None
        except AttributeError:
            pass


def is_buffer(x):
    """Return True if object x supports the buffer interface"""
    return isinstance(x, (bytes, bytearray, memoryview))


def is_writeable_buffer(x):
    return isinstance(x, bytearray) or (isinstance(x, memoryview) and not x.readonly)

"""What _pickle gives to pickle.py: protocols 4 and 5 are written and all are read by runtime/ext_pickle.cpp."""
import codecs
import io
import sys
import _picklert
import pickle
from copyreg import _extension_registry, dispatch_table

_Old, _OldReader = pickle._Pickler, pickle._Unpickler
for _c in (pickle.PickleError, pickle.PicklingError, pickle.UnpicklingError):
    _c.__module__ = "_pickle"


class _Native:
    """What the engine leaves to Python."""
    Pickling, Unpickling, table = pickle.PicklingError, pickle.UnpicklingError, dispatch_table

    @staticmethod
    def encode_long(x): return pickle.encode_long(x)

    @staticmethod
    def decode_long(x): return pickle.decode_long(x)

    @staticmethod
    def entry(table, t):
        try:
            return table[t]
        except KeyError:
            return NotImplemented

    @staticmethod
    def odd_class(c):
        """The value whose type c is, for classes without a name in a module."""
        return (None,) if c is type(None) else (NotImplemented,) if c is type(NotImplemented) else (...,) if c is type(...) else None

    @staticmethod
    def reduce(o, proto):
        f = getattr(o, "__reduce_ex__", _Last)
        if f is not _Last:
            return f(proto)
        f = getattr(o, "__reduce__", _Last)
        if f is _Last:
            raise pickle.PicklingError(f"can't pickle '{type(o).__name__}' object: {o!r}")
        return f()

    @staticmethod
    def where(o, name):
        """(module, name) of a global, or (extension code,)."""
        if name is None:
            name = getattr(o, "__qualname__", None)
            if name is None:
                name = o.__name__
        module_name = pickle.whichmodule(o, name)
        module = sys.modules.get(module_name)
        if module is None:
            try:
                __import__(module_name, level=0)
                module = sys.modules.get(module_name)
            except ImportError:
                pass
        if module is None:
            raise pickle.PicklingError(f"Can't pickle {o!r}: import of module {module_name!r} failed")
        found, parts = module, name.split(".")
        if "<locals>" in parts:
            raise AttributeError(f"Can't get local object {name!r}")
        for part in parts:
            parent = found
            found = getattr(found, part, _Last)
            if found is _Last:
                raise pickle.PicklingError(f"Can't pickle {o!r}: attribute lookup {name} on {module_name} failed")
        if found is not o:
            raise pickle.PicklingError(f"Can't pickle {o!r}: it's not the same object as {module_name}.{name}")
        code = _extension_registry.get((module_name, name))
        if code is not None:
            return (code,)
        return sys.intern(module_name), parts[-1] if parent is module else name

    @staticmethod
    def text(b): return str(b, "utf-8", "surrogatepass")

    @staticmethod
    def utf8(b): return b.decode("utf-8")

    @staticmethod
    def line(u, op, data):
        """The opcodes of protocol 0 that read a line."""
        op = chr(op)
        if op == "I":
            return False if data == b"00" else True if data == b"01" else int(data, 0)
        if op == "L":
            return int(data[:-1] if data[-1:] == b"L" else data, 0)
        if op == "F":
            return float(data)
        if op == "V":
            return str(data, "raw-unicode-escape")
        if op == "P":
            try:
                pid = data.decode("ascii")
            except UnicodeDecodeError:
                raise pickle.UnpicklingError("persistent IDs in protocol 0 must be ASCII strings")
            return u.persistent_load(pid)
        if len(data) < 2 or data[0] != data[-1] or data[0] not in b"\"'":
            raise pickle.UnpicklingError("the STRING opcode argument must be quoted")
        return _Native.old_text(u, codecs.escape_decode(data[1:-1])[0])

    @staticmethod
    def old_text(u, data): return data if u.encoding == "bytes" else data.decode(u.encoding, u.errors)

    @staticmethod
    def extension(u, code):
        u.append = got = _Last()
        try:
            u.get_extension(code)
        finally:
            del u.append
        return got.v

    @staticmethod
    def instance(cls, args):
        if args or not isinstance(cls, type) or hasattr(cls, "__getinitargs__"):
            return cls(*args)
        return cls.__new__(cls)

    @staticmethod
    def next_buffer(u):
        if u._buffers is None:
            raise pickle.UnpicklingError("pickle stream refers to out-of-band data but no *buffers* argument was given")
        try:
            return next(u._buffers)
        except StopIteration:
            raise pickle.UnpicklingError("not enough out-of-band buffers") from None

    @staticmethod
    def readonly(b):
        with memoryview(b) as m:
            return b if m.readonly else m.toreadonly()

    @staticmethod
    def build(o, state):
        f = getattr(o, "__setstate__", _Last)
        if f is not _Last:
            f(state)
            return
        slots = None
        if isinstance(state, tuple) and len(state) == 2:
            state, slots = state
        if state is not None:
            if not isinstance(state, dict):
                raise pickle.UnpicklingError("state is not a dictionary")
            d = o.__dict__
            for k, v in state.items():
                d[k] = v
        if slots is not None:
            if not isinstance(slots, dict):
                raise pickle.UnpicklingError("slot state is not a dictionary")
            for k, v in slots.items():
                setattr(o, k, v)


def _no_persistent(pid):
    raise pickle.UnpicklingError("A load persistent id instruction was encountered, but no persistent_load function was specified.")


class _Last:
    def __call__(self, v): self.v = v


# The second argument only keeps the compiler from leaving these out: C++ looks them up by name.
_picklert.setup(_Native, (_Native.encode_long, _Native.decode_long, _Native.entry, _Native.odd_class, _Native.reduce, _Native.where, _Native.text, _Native.utf8, _Native.line, _Native.old_text, _Native.extension, _Native.instance, _Native.next_buffer, _Native.readonly, _Native.build))


class Pickler(_Old):
    __module__ = "_pickle"

    def __init__(self, file, protocol=None, fix_imports=True, buffer_callback=None):
        if not hasattr(file, "write"):
            raise TypeError("file must have a 'write' attribute")
        _Old.__init__(self, file, protocol, fix_imports=fix_imports, buffer_callback=buffer_callback)
        self._seen = _picklert.memo()

    def dump(self, obj, /):
        if self.__dict__.get("_seen") is None:
            raise pickle.PicklingError(f"Pickler.__init__() was not called by {type(self).__name__}.__init__()")
        if self.proto < 4 or self.fast or self._buffer_callback is not None:
            _Old.dump(self, obj)
            return
        pid = self.persistent_id if type(self).persistent_id is not _Old.persistent_id or "persistent_id" in self.__dict__ else None
        self._file_write(_picklert.dump(self._seen, obj, self.proto, pid, getattr(self, "reducer_override", NotImplemented), getattr(self, "dispatch_table", None)))

    def save_reduce(self, func, args, state=None, listitems=None, dictitems=None, state_setter=None, *, obj=None):
        if not callable(func):
            raise pickle.PicklingError("first item of the tuple returned by __reduce__ must be callable")
        if not isinstance(args, tuple):
            raise pickle.PicklingError("second item of the tuple returned by __reduce__ must be a tuple")
        for what, x in ("fourth", listitems), ("fifth", dictitems):
            if x is not None and not hasattr(type(x), "__next__"):
                raise pickle.PicklingError(f"{what} element of the tuple returned by __reduce__ must be an iterator, not {type(x).__name__}")
        if state_setter is not None and not callable(state_setter):
            raise pickle.PicklingError(f"sixth element of the tuple returned by __reduce__ must be a function, not {type(state_setter).__name__}")
        _Old.save_reduce(self, func, args, state, listitems, dictitems, state_setter, obj=obj)

    def clear_memo(self):
        _Old.clear_memo(self)
        _picklert.clear(self._seen)


class Unpickler(_OldReader):
    __module__ = "_pickle"

    def __init__(self, file, *, fix_imports=True, encoding="ASCII", errors="strict", buffers=None):
        if not hasattr(file, "read") or not hasattr(file, "readline"):
            raise TypeError("file must have 'read' and 'readline' attributes")
        _OldReader.__init__(self, file, fix_imports=fix_imports, encoding=encoding, errors=errors, buffers=buffers)
        self.proto = 0
        self._seen = _picklert.seen()

    def persistent_load(self, pid, /): _no_persistent(pid)

    def load(self):
        if self.__dict__.get("_seen") is None:
            raise pickle.UnpicklingError(f"Unpickler.__init__() was not called by {type(self).__name__}.__init__()")
        return _picklert.load(self, self._seen, self._file_read, self._file_readline)


class _FromBytes(_OldReader):
    def __init__(self, fix_imports, encoding, errors, buffers):
        self.fix_imports, self.encoding, self.errors, self.proto = fix_imports, encoding, errors, 0
        self._buffers = iter(buffers) if buffers is not None else None

    def persistent_load(self, pid, /): _no_persistent(pid)


def _version(protocol):
    if protocol is None:
        return pickle.DEFAULT_PROTOCOL
    if protocol < 0:
        return pickle.HIGHEST_PROTOCOL
    if protocol > pickle.HIGHEST_PROTOCOL:
        raise ValueError(f"pickle protocol must be <= {pickle.HIGHEST_PROTOCOL}")
    return protocol


def dumps(obj, protocol=None, *, fix_imports=True, buffer_callback=None):
    p = _version(protocol)
    if p < 4 or buffer_callback is not None:
        f = io.BytesIO()
        Pickler(f, p, fix_imports, buffer_callback).dump(obj)
        return f.getvalue()
    return _picklert.dump(_picklert.memo(), obj, p, None, NotImplemented, None)


def dump(obj, file, protocol=None, *, fix_imports=True, buffer_callback=None):
    Pickler(file, protocol, fix_imports, buffer_callback).dump(obj)


def loads(data, /, *, fix_imports=True, encoding="ASCII", errors="strict", buffers=None):
    if isinstance(data, str):
        raise TypeError("a bytes-like object is required, not 'str'")
    return _picklert.load(_FromBytes(fix_imports, encoding, errors, buffers), _picklert.seen(), data)


def load(file, *, fix_imports=True, encoding="ASCII", errors="strict", buffers=None):
    return Unpickler(file, fix_imports=fix_imports, encoding=encoding, errors=errors, buffers=buffers).load()

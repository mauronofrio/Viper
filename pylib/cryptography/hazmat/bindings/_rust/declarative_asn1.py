"""ASN.1 described by classes (cryptography.hazmat.asn1): their types, and values read and written by them."""
import datetime
import types

from cryptography.hazmat.bindings._rust import ObjectIdentifier, _der, _names
from cryptography.hazmat.bindings._rust._args import exact, number
from cryptography.hazmat.bindings._rust._names import failed
from cryptography.hazmat.bindings._rust._pkey import cannot_make


def _tuple(cls, args, *kinds):
    if len(args) != len(kinds):
        raise TypeError(f"{cls.__qualname__}.__new__() takes {len(kinds)} positional arguments but {len(args)} were given")
    r = object.__new__(cls)
    r._v = tuple([exact(x, f"_{i}", k) if k is not int else number(x, f"_{i}", 32) for i, (x, k) in enumerate(zip(args, kinds))])
    return r


class _Variants:
    """An enumeration of Rust whose variants have values: a class for each, with _0, _1..."""
    __slots__ = ("_v",)
    __new__ = cannot_make

    @property
    def _0(self): return self._field(0)

    @property
    def _1(self): return self._field(1)

    @property
    def _2(self): return self._field(2)

    def _field(self, i):
        if i >= len(self._v):
            raise AttributeError(f"'{type(self).__qualname__}' object has no attribute '_{i}'")
        return self._v[i]

    def __len__(self): return len(self._v)

    def __getitem__(self, i): return self._v[i]


class Type(_Variants):
    __module__ = "cryptography.hazmat.bindings._rust.asn1"
    __slots__ = ()


class Encoding(_Variants):
    __module__ = "cryptography.hazmat.bindings._rust.asn1"
    __slots__ = ()


class Encoding_Implicit(Encoding):
    __module__ = "cryptography.hazmat.bindings._rust.asn1"
    __slots__ = ()

    def __new__(cls, *args): return _tuple(cls, args, int)


class Encoding_Explicit(Encoding):
    __module__ = "cryptography.hazmat.bindings._rust.asn1"
    __slots__ = ()

    def __new__(cls, *args): return _tuple(cls, args, int)


Encoding.Implicit, Encoding.Explicit = Encoding_Implicit, Encoding_Explicit


class Size:
    __module__ = "cryptography.hazmat.bindings._rust.asn1"
    __slots__ = ("_min", "_max")

    def __init__(self, min, max): self._min, self._max = number(min, "min"), None if max is None else number(max, "max")

    @staticmethod
    def exact(n): return Size(n, n)


class Annotation:
    __module__ = "cryptography.hazmat.bindings._rust.asn1"
    __slots__ = ("_default", "_encoding", "_size")

    def __init__(self, default=None, encoding=None, size=None):
        self._default, self._encoding, self._size = default, exact(encoding, "encoding", Encoding, True), exact(size, "size", Size, True)

    @property
    def default(self): return self._default

    @property
    def encoding(self): return self._encoding

    @property
    def size(self): return self._size

    def is_empty(self): return self._default is None and self._encoding is None and self._size is None


class AnnotatedType:
    __module__ = "cryptography.hazmat.bindings._rust.asn1"
    __slots__ = ("_inner", "_annotation")

    def __init__(self, inner, annotation): self._inner, self._annotation = exact(inner, "inner", Type), exact(annotation, "annotation", Annotation)

    @property
    def inner(self): return self._inner

    @property
    def annotation(self): return self._annotation


class Variant:
    __module__ = "cryptography.hazmat.bindings._rust.asn1"
    __slots__ = ("_class", "_type", "_tag")

    def __init__(self, python_class, ann_type, tag_name): self._class, self._type, self._tag = exact(python_class, "python_class", type), exact(ann_type, "ann_type", AnnotatedType), exact(tag_name, "tag_name", str, True)

    @property
    def python_class(self): return self._class

    @property
    def ann_type(self): return self._type

    @property
    def tag_name(self): return self._tag


# Values
class Tlv:
    __module__ = "cryptography.hazmat.bindings._rust.asn1"
    __slots__ = ("_tag", "_data", "_full")
    __new__ = cannot_make

    @property
    def tag_bytes(self): return self._tag

    @property
    def data(self): return memoryview(self._full)[len(self._full) - len(self._data):]

    def parse(self, cls): return decode_der(_annotated(exact(cls, "class", type)), self._full)


class _Text:
    __slots__ = ("_s",)

    def __init__(self, inner):
        if not self._of.good(exact(inner, "inner", str).encode("utf-8", "surrogatepass")):
            raise ValueError(f"invalid {type(self).__name__}: {inner}")
        self._s = inner

    def as_str(self): return self._s

    def __eq__(self, other): return self._s == other._s if type(other) is type(self) else NotImplemented

    def __hash__(self): return hash(self._s)

    def __repr__(self): return f"{type(self).__name__}({self._s!r})"


class PrintableString(_Text):
    __module__ = "cryptography.hazmat.bindings._rust.asn1"
    __slots__ = ()
    _of = _der.PRINTABLE


class IA5String(_Text):
    __module__ = "cryptography.hazmat.bindings._rust.asn1"
    __slots__ = ()
    _of = _der.IA5


class _Time:
    __slots__ = ("_t",)

    def as_datetime(self): return self._t

    def __eq__(self, other): return self._t == other._t if type(other) is type(self) else NotImplemented

    def __hash__(self): return hash(self._t)

    def __repr__(self): return f"{type(self).__name__}({self._t!r})"


def _dated(t, name):
    if exact(t, "inner", datetime.datetime).tzinfo is None:
        raise ValueError(f"invalid {name}: cannot initialize with naive datetime object")
    return t


class UTCTime(_Time):
    __module__ = "cryptography.hazmat.bindings._rust.asn1"
    __slots__ = ()

    def __init__(self, inner):
        self._t = _dated(inner, "UTCTime")
        if inner.microsecond:
            raise ValueError("invalid UTCTime: fractional seconds are not supported")
        if not 1950 <= _names.date(inner)[0] < 2050:
            raise ValueError("invalid UTCTime: ASN.1 parsing error: invalid value")


class GeneralizedTime(_Time):
    __module__ = "cryptography.hazmat.bindings._rust.asn1"
    __slots__ = ()

    def __init__(self, inner): self._t = _dated(inner, "GeneralizedTime")


class BitString:
    __module__ = "cryptography.hazmat.bindings._rust.asn1"
    __slots__ = ("_v",)

    def __init__(self, data, padding_bits):
        b, n = exact(data, "data"), number(padding_bits, "padding_bits", 8)
        if n > 7 or n and (not b or b[-1] & (1 << n) - 1):
            raise ValueError(f"invalid BIT STRING: data: {b}, padding_bits: {n}")
        self._v = b, n

    def as_bytes(self): return self._v[0]

    def padding_bits(self): return self._v[1]

    def __eq__(self, other): return self._v == other._v if type(other) is BitString else NotImplemented

    def __hash__(self): return hash(self._v)

    def __repr__(self): return f"BitString(data={self._v[0]}, padding_bits={self._v[1]})"


class Null:
    __module__ = "cryptography.hazmat.bindings._rust.asn1"
    __slots__ = ()
    __hash__ = None

    def __eq__(self, other): return True if type(other) is Null else NotImplemented

    def __repr__(self): return "Null()"


class SetOf:
    __module__ = "cryptography.hazmat.bindings._rust.asn1"
    __slots__ = ("_list",)
    __hash__ = None

    def __init__(self, inner): self._list = exact(inner, "inner", list)

    def __class_getitem__(cls, item): return types.GenericAlias(cls, item)

    def as_list(self): return self._list

    def __eq__(self, other):
        if type(other) is not SetOf:
            return NotImplemented
        left = list(other._list)
        if len(left) != len(self._list):
            return False
        for x in self._list:
            for i, y in enumerate(left):
                if x == y:
                    break
            else:
                return False
            left[i] = left[-1]
            left.pop()
        return True

    def __repr__(self): return f"SetOf({self._list!r})"


# The variants of Type. The simple ones have how their value is read and written, and what it is called when it has a wrong size
def _variant(name, *kinds):
    def new(cls, *args): return _tuple(cls, args, *kinds)
    c = type("Type_" + name, (Type,), {"__slots__": (), "__new__": new, "__module__": Type.__module__})
    setattr(Type, name, c)
    return c


_Sequence, _SequenceOf, _Set, _SetOf = _variant("Sequence", type, dict), _variant("SequenceOf", AnnotatedType), _variant("Set", type, dict), _variant("SetOf", AnnotatedType)
_Option, _Choice, _ValueSet = _variant("Option", AnnotatedType), _variant("Choice", list), _variant("ValueSet", type, AnnotatedType, dict)
_CERTIFICATES = {"Certificate": "load_der_x509_certificate", "CertificateSigningRequest": "load_der_x509_csr", "CertificateRevocationList": "load_der_x509_crl"}
_simple = {"PyBool": _der.BOOL, "PyInt": _der.INT, "PyBytes": _der.OCTETS, "PyStr": _der.UTF8, "PrintableString": _der.PRINTABLE, "IA5String": _der.IA5, "ObjectIdentifier": _der.OID, "UtcTime": _der.UTC_TIME, "GeneralizedTime": _der.TIME, "BitString": _der.BITS, "Tlv": _der.TLV, "Null": _der.NULL,
           "Name": _names.NAME, **dict.fromkeys(_CERTIFICATES, _der.TLV)}
_kinds = {_variant(n): n for n in _simple}


def _class_of(name):
    from cryptography.hazmat.bindings._rust import x509
    from cryptography.x509 import Name
    return Name if name == "Name" else getattr(x509, name)


def non_root_python_to_rust(cls):
    exact(cls, "class", type)
    for c, name in ((int, "PyInt"), (bool, "PyBool"), (str, "PyStr"), (bytes, "PyBytes"), (PrintableString, "PrintableString"), (IA5String, "IA5String"), (ObjectIdentifier, "ObjectIdentifier"), (UTCTime, "UtcTime"), (GeneralizedTime, "GeneralizedTime"),
                    (BitString, "BitString"), (Tlv, "Tlv"), (Null, "Null")):
        if cls is c:
            return getattr(Type, name)()
    for name in (*_CERTIFICATES, "Name"):
        if cls is _class_of(name):
            return getattr(Type, name)()
    raise TypeError(f"cannot handle type: {cls!r}")


def _annotated(cls):
    root = getattr(cls, "__asn1_root__", None)
    return AnnotatedType(non_root_python_to_rust(cls) if root is None else exact(root, None, Type), Annotation())


# Tags
def _tag(first, n): return first | n if n < 31 else first | 31 | n << 8


def _with(encoding, t):
    if encoding is None:
        return t
    n = encoding._v[0]
    return _tag(0x80 | t & 32, n) if type(encoding) is Encoding_Implicit else _tag(0xa0, n)


def _fits(t, of, encoding):
    """Whether a tag can begin a value of a type."""
    k = type(of)
    if k is _Option or k is _ValueSet:
        return _fits(t, of._v[k is _ValueSet]._inner, encoding)
    if k is _Choice:
        return any(_fits_variant(t, v, encoding) for v in of._v[0])
    if k in _kinds:
        name = _kinds[k]
        if name == "Tlv":
            return encoding is None or type(encoding) is Encoding_Explicit and t == _with(encoding, 0)
        base = 0x30 if name in _CERTIFICATES else _simple[name].tag
    else:
        base = 0x31 if k is _Set or k is _SetOf else 0x30
    return t == _with(encoding, base)


def _fits_variant(t, v, encoding):
    v = v._type
    return _fits(t, v._inner, encoding if type(encoding) is Encoding_Explicit else v._annotation._encoding)


def _sized(size, n, what):
    if size is not None:
        high = (1 << 64) - 1 if size._max is None else size._max
        if not size._min <= n <= high:
            raise ValueError(f"{what} has size {n}, expected size in [{size._min}, {high}]")


# Read
def _read(p, of, encoding):
    if encoding is None:
        return of.read(p)
    t, i = p.tlv()
    if type(encoding) is Encoding_Implicit:
        if t != _with(encoding, of.tag):
            raise _der.unexpected(t)
        return of.value(p.d, i, p.i, p.depth)
    if t != _with(encoding, 0):
        raise _der.unexpected(t)
    return _der.inside(of, p.d, i, p.i, p.depth)


class _Open(_der.Type):
    """What is inside a sequence or a set, still to be read."""

    def __init__(self, tag): self.tag = tag

    def value(self, d, i, end, depth):
        if self.tag == _der.SET:
            _ordered.value(d, i, end, depth)
        return _der.Parser(d, i, end, _der.nested(depth))


_ordered = _der.SetOf(_der.TLV)


_open_sequence, _open_set = _Open(_der.SEQUENCE), _Open(_der.SET)


def _value(p, a):
    of, note = a._inner, a._annotation
    if note._default is not None:
        t = p.peek()
        if t is None or not _fits(t, of, note._encoding):
            return note._default
    r = _read_type(p, a, of, note)
    if note._default is not None and r == note._default:
        raise ValueError("invalid DER: DEFAULT value was explicitly encoded")
    return r


def _read_type(p, a, of, note):
    k, encoding = type(of), note._encoding
    if k in _kinds:
        return _read_simple(p, _kinds[k], encoding, note._size)
    if k is _Sequence or k is _Set:
        q = _read(p, _open_sequence if k is _Sequence else _open_set, encoding)
        r = of._v[0](**{name: _value(q, exact(t, None, AnnotatedType)) for name, t in of._v[1].items()})
        q.finish()
        return r
    if k is _SequenceOf or k is _SetOf:
        q, r = _read(p, _open_sequence if k is _SequenceOf else _open_set, encoding), []
        while q.i < q.end:
            r.append(_value(q, of._v[0]))
        _sized(note._size, len(r), "SEQUENCE OF" if k is _SequenceOf else "SET OF")
        return r if k is _SequenceOf else SetOf(r)
    if k is _Option:
        t, inner = p.peek(), of._v[0]._inner
        return _value(p, AnnotatedType(inner, note)) if t is not None and _fits(t, inner, encoding) else None
    if k is _ValueSet:
        cls, inner, members = of._v
        r = _value(p, AnnotatedType(inner._inner, Annotation(None, encoding, note._size)))
        if r not in members:
            raise ValueError(f"{r!r} is not a valid value for {cls.__name__}")
        return members[r]
    if encoding is not None:
        if type(encoding) is Encoding_Implicit:
            raise ValueError("invalid type definition: CHOICE fields cannot be implicitly encoded")
        b = _read(p, _der.TLV, encoding).full
        q = _der.Parser(b, 0, len(b), 0)
        r = _value(q, AnnotatedType(of, Annotation()))
        q.finish()
        return r
    t = p.peek()
    for v in of._v[0]:
        if t is not None and _fits_variant(t, v, None):
            r = _value(p, v._type)
            return r if v._tag is None else v._class(r, v._tag)
    raise ValueError("could not find matching variant when parsing CHOICE field")


def _new(cls, field, v):
    r = object.__new__(cls)
    setattr(r, field, v)
    return r


def _read_simple(p, name, encoding, size):
    if type(encoding) is Encoding_Implicit and (name == "Tlv" or name in _CERTIFICATES):
        raise ValueError(f"invalid type definition: {'TLV/ANY' if name == 'Tlv' else 'X.509'} fields cannot be implicitly encoded")
    v = _read(p, _simple[name], encoding)
    if name == "PyInt":
        return int.from_bytes(v, "big", signed=True)
    if name == "PyBytes":
        _sized(size, len(v), "OCTET STRING")
        return v
    if name == "PyStr":
        _sized(size, len(v), "UTF8String")
        return v
    if name == "PyBool":
        return v
    if name == "PrintableString" or name == "IA5String":
        _sized(size, len(v), name)
        return _new(PrintableString if name == "PrintableString" else IA5String, "_s", v)
    if name == "ObjectIdentifier":
        return _names.oid(v)
    if name == "UtcTime":
        return _new(UTCTime, "_t", _names.aware(v))
    if name == "GeneralizedTime":
        nano = v[6] or 0
        if nano % 1000:
            raise ValueError("decoded GeneralizedTime data has higher precision than supported")
        return _new(GeneralizedTime, "_t", _names.aware(v).replace(microsecond=nano // 1000))
    if name == "BitString":
        _sized(size, len(v[0]) * 8 - v[1], "BIT STRING")
        return _new(BitString, "_v", v)
    if name == "Tlv":
        r = object.__new__(Tlv)
        n = 1
        if v.tag > 255:
            while v.full[n] > 127:
                n += 1
            n += 1
        r._tag, r._data, r._full = v.full[:n], v.data, v.full
        return r
    if name == "Null":
        return Null()
    if name == "Name":
        return _names.name_in(v)
    from cryptography.hazmat.bindings._rust import x509
    return getattr(x509, _CERTIFICATES[name])(v.full)


def decode_der(annotated_type, value):
    exact(annotated_type, "annotated_type", AnnotatedType)
    b = exact(value, "value")
    p = _der.Parser(b, 0, len(b), 0)
    try:
        r = _value(p, annotated_type)
        p.finish()
        return r
    except _der.Bad as e:
        raise failed(e) from None


# Written
def _wrapped(tag, body, encoding):
    if encoding is None:
        return _der.wrap(tag, body)
    t = _with(encoding, tag)
    return _der.wrap(t, body if type(encoding) is Encoding_Implicit else _der.wrap(tag, body))


def _write(v, a):
    of, note = a._inner, a._annotation
    if note._default is not None and v == note._default:
        return b""
    k, encoding = type(of), note._encoding
    if k in _kinds:
        return _write_simple(v, _kinds[k], encoding, note._size)
    if k is _Sequence or k is _Set:
        every = [_write(getattr(v, name), exact(t, None, AnnotatedType)) for name, t in of._v[1].items()]
        if k is _Set:
            there = [x for x in every if x]
            if any(b < a for a, b in zip(there, there[1:])):
                raise ValueError("invalid SET ordering while performing ASN.1 serialization")
        return _wrapped(0x30 if k is _Sequence else 0x31, b"".join(every), encoding)
    if k is _SequenceOf:
        _sized(note._size, len(exact(v, None, list)), "SEQUENCE OF")
        return _wrapped(0x30, b"".join([_write(x, of._v[0]) for x in v]), encoding)
    if k is _SetOf:
        every = exact(v, None, SetOf)._list
        _sized(note._size, len(every), "SET OF")
        return _wrapped(0x31, b"".join(sorted([_write(x, of._v[0]) for x in every])), encoding)
    if k is _Option:
        return b"" if v is None else _write(v, AnnotatedType(of._v[0]._inner, note))
    if k is _ValueSet:
        cls, inner, _ = of._v
        if not isinstance(v, cls):
            raise TypeError(f"value set field must be an instance of {cls.__name__}, got: {type(v).__name__}")
        return _write(v.value, AnnotatedType(inner._inner, Annotation(None, encoding, note._size)))
    for x in of._v[0]:
        if type(v) is x._class and (x._tag is None or exact(v.tag, None, str) == x._tag):
            if type(encoding) is Encoding_Implicit:
                raise ValueError("CHOICE fields cannot be IMPLICIT")
            r = _write(v if x._tag is None else v.value, x._type)
            return r if encoding is None else _der.wrap(_with(encoding, 0), r)
    raise ValueError("value for CHOICE field does not correspond to any of the variant types")


def _write_simple(v, name, encoding, size):
    of = _simple[name]
    if name == "PyBool":
        return _wrapped(1, of.body(exact(v, None, bool)), encoding)
    if name == "PyInt":
        n = int(exact(v, None, int))
        return _wrapped(2, n.to_bytes((n if n >= 0 else ~n).bit_length() // 8 + 1, "big", signed=True), encoding)
    if name == "PyBytes":
        _sized(size, len(exact(v, None)), "OCTET STRING")
        return _wrapped(4, v, encoding)
    if name == "PyStr":
        _sized(size, len(exact(v, None, str)), "UTF8String")
        return _wrapped(12, v.encode(), encoding)
    if name == "PrintableString" or name == "IA5String":
        s = exact(v, None, PrintableString if name == "PrintableString" else IA5String)._s
        _sized(size, len(s), name)
        return _wrapped(of.tag, s.encode(), encoding)
    if name == "ObjectIdentifier":
        return _wrapped(6, of.body(_names.oid_of(v)), encoding)
    if name == "UtcTime":
        return _wrapped(23, of.body(_names.date(exact(v, None, UTCTime)._t)), encoding)
    if name == "GeneralizedTime":
        t = exact(v, None, GeneralizedTime)._t
        return _wrapped(24, of.body((*_names.date(t), t.microsecond * 1000 or None)), encoding)
    if name == "BitString":
        b = exact(v, None, BitString)._v
        _sized(size, len(b[0]) * 8 - b[1], "BIT STRING")
        return _wrapped(3, of.body(b), encoding)
    if name == "Null":
        return _wrapped(5, b"", encoding)
    if name == "Name":
        from cryptography.x509 import Name
        if not isinstance(v, Name):
            raise TypeError(f"Name field must be an instance of x509.Name, got: {type(v).__name__}")
        return _wrapped(0x30, of.body(_names.name_out(v)), encoding)
    if name == "Tlv":
        b = exact(v, None, Tlv)._full
        if type(encoding) is Encoding_Implicit:
            raise ValueError("invalid type definition: TLV/ANY fields cannot be implicitly encoded")
    else:
        b = exact(v, None, _class_of(name))._raw
        if type(encoding) is Encoding_Implicit:
            return _der.wrap(_with(encoding, 0x30), _der.parse(_der.TLV, b).data)
    return b if encoding is None else _der.wrap(_with(encoding, 0), b)


def encode_der(value):
    if type(value) is SetOf:
        a = AnnotatedType(Type.SetOf(_annotated(type(value._list[0]) if value._list else Tlv)), Annotation())
    else:
        a = _annotated(type(value))
    return _write(value, a)

"""ASN.1 in DER, as the crate rust-asn1 reads and writes it: the same values refused, with the same words.

Tags are the byte that has them; a long one has its number above that byte. Big integers are the bytes of their
value, object identifiers are dotted strings, structures are records, choices are pairs (variant, value)."""

SEQUENCE, SET = 0x30, 0x31
_CLASSES = "Universal", "Application", "ContextSpecific", "Private"


class Bad(Exception):
    """A value that cannot be read, and where: at most four places, the innermost first."""

    def __init__(self, kind, text):
        self.kind, self.text, self.where = kind, text, []

    def at(self, place):
        if len(self.where) < 4:
            self.where.append(place)
        return self

    def debug(self):
        r = "ParseError { kind: " + self.kind
        if self.where:
            r += ", location: [" + ", ".join(str(x) if isinstance(x, int) else f'"{x}"' for x in reversed(self.where)) + "]"
        return r + " }"

    def __str__(self): return "ASN.1 parsing error: " + self.text


def invalid(): return Bad("InvalidValue", "invalid value")


def _length(): return Bad("InvalidLength", "invalid length")


def short(n): return Bad(f"ShortData {{ needed: {n} }}", f"short data (needed at least {n} additional bytes)")


def unexpected(t):
    s = f"Tag {{ value: {t >> 8 or t & 31}, constructed: {'true' if t & 32 else 'false'}, class: {_CLASSES[(t & 255) >> 6]} }}"
    return Bad(f"UnexpectedTag {{ actual: {s} }}", f"unexpected tag (got {s})")


def _size(low, high, n):
    return Bad(f"InvalidSize {{ min: {low}, max: {high}, actual: {n} }}", f"invalid container size (expected between {low} and {high}, got {n})")


def base128(d, i, end):
    """A number in groups of seven bits, and where it ends."""
    r = 0
    for k in range(19):
        if i >= end:
            raise short(1)
        b = d[i]
        i += 1
        if r >> 121 or not k and b == 0x80:
            raise invalid()
        r = r << 7 | b & 127
        if b < 128:
            return r, i
    raise invalid()


def groups(n):
    r = [n & 127]
    while n := n >> 7:
        r.append(n & 127 | 128)
    return bytes(reversed(r))


class Parser:
    __slots__ = ("d", "i", "end", "depth")

    def __init__(self, d, i, end, depth):
        self.d, self.i, self.end, self.depth = d, i, end, depth

    def peek(self):
        """The next tag, or None."""
        i = self.i
        try:
            return self.tag() if i < self.end else None
        except Bad:
            return None
        finally:
            self.i = i

    def tag(self):
        if self.i >= self.end:
            raise short(1)
        t = self.d[self.i]
        self.i += 1
        if t & 31 == 31:
            try:
                n, self.i = base128(self.d, self.i, self.end)
            except Bad as e:
                if e.kind[0] == "S":
                    raise
                n = 0
            if n < 31 or n >> 32:
                raise Bad("InvalidTag", "invalid tag")
            t |= n << 8
        return t

    def take(self, n):
        i = self.i
        if n > self.end - i:
            raise short(n - (self.end - i))
        self.i = i + n
        return i

    def tlv(self):
        """Reads a value: its tag and where its contents begin; they end where the parser is."""
        t = self.tag()
        n = self.d[self.take(1)]
        if n > 127:
            k = n & 127
            if not 0 < k < 5:
                raise _length()
            i = self.take(k)
            n = int.from_bytes(self.d[i:i + k], "big")
            if n < (128 if k == 1 else 1 << 8 * (k - 1)):
                raise _length()
        return t, self.take(n)

    def finish(self):
        if self.i != self.end:
            raise Bad("ExtraData", "extra data")


def nested(depth):
    if depth >= 64:
        raise Bad("ExceededMaxDepth", "exceeded maximum nesting depth")
    return depth + 1


def wrap(t, body):
    n = len(body)
    h = bytes((t,)) if t < 256 else bytes((t & 255,)) + groups(t >> 8)
    if n < 128:
        return h + bytes((n,)) + body
    s = n.to_bytes((n.bit_length() + 7) // 8, "big")
    return h + bytes((128 | len(s),)) + s + body


class Type:
    """Reads from a parser and writes to bytes. Those that are simple have a tag, value() for their contents and body() to write them."""
    tag = None

    def can(self, t): return t == self.tag

    def read(self, p):
        t, i = p.tlv()
        if t != self.tag:
            raise unexpected(t)
        return self.value(p.d, i, p.i, p.depth)

    def dump(self, v): return wrap(self.tag, self.body(v))


class Tlv(Type):
    """Any value: its tag, its contents and the whole."""

    class Value:
        __slots__ = ("tag", "data", "full")

        def __init__(self, tag, data, full=None):
            self.tag, self.data, self.full = tag, data, wrap(tag, data) if full is None else full

        def __eq__(self, other): return self.full == other.full

        def __hash__(self): return hash(self.full)

    def can(self, t): return True

    def read(self, p):
        a = p.i
        t, i = p.tlv()
        return Tlv.Value(t, p.d[i:p.i], p.d[a:p.i])

    def dump(self, v): return v.full


class Raw(Type):
    """The contents alone, not looked at: octets, a sequence..."""

    def __init__(self, tag, size=None): self.tag, self.size = tag, size

    def value(self, d, i, end, depth):
        if self.size is not None and end - i != self.size:
            raise invalid()
        return d[i:end]

    def body(self, v): return v


class Null(Type):
    tag = 5

    def value(self, d, i, end, depth):
        if i != end:
            raise invalid()
        return ()

    def body(self, v): return b""


class Boolean(Type):
    tag = 1

    def value(self, d, i, end, depth):
        if end - i != 1 or d[i] not in (0, 255):
            raise invalid()
        return d[i] == 255

    def body(self, v): return b"\xff" if v else b"\0"


def _integer(d, i, end, signed):
    if i == end or end - i > 1 and (d[i] == 0 and d[i + 1] < 128 or d[i] == 255 and d[i + 1] > 127) or not signed and d[i] > 127:
        raise invalid()


def uint(b):
    """Contents of an integer for the bytes of a number that is not negative."""
    return b"\0" + b if not b or b[0] > 127 else b


class Big(Type):
    """An integer, as its contents."""
    tag = 2

    def __init__(self, signed=False): self.signed = signed

    def value(self, d, i, end, depth):
        _integer(d, i, end, self.signed)
        return d[i:end]

    def body(self, v): return v


class Unsigned(Type):
    def __init__(self, bits, tag=2): self.bits, self.tag = bits, tag

    def value(self, d, i, end, depth):
        _integer(d, i, end, False)
        n = int.from_bytes(d[i:end], "big")
        if n >> self.bits:
            raise Bad("IntegerOverflow", "integer overflow")
        return n

    def body(self, v): return v.to_bytes(v.bit_length() // 8 + 1, "big")


class Oid(Type):
    tag = 6
    known = {}

    def value(self, d, i, end, depth):
        b = d[i:end]
        r = self.known.get(b)
        if r is None:
            if not b:
                raise invalid()
            if len(b) > 63:
                raise Bad("OidTooLong", "OBJECT IDENTIFIER was too large to be stored in rust-asn1's buffer")
            n, j = [], 0
            while j < len(b):
                try:
                    x, j = base128(b, j, len(b))
                except Bad:
                    raise invalid() from None
                n.append(x)
            n[:1] = divmod(n[0], 40) if n[0] < 80 else (2, n[0] - 80)
            r = ".".join(map(str, n))
            if len(self.known) < 4096:
                self.known[b] = r
        return r

    def body(self, v):
        a, b, *more = map(int, v.split("."))
        return b"".join(map(groups, (a * 40 + b, *more)))


class Bits(Type):
    """Bits: the bytes and how many of the last one are not there."""
    tag = 3

    def value(self, d, i, end, depth):
        if i == end:
            raise invalid()
        b, pad = d[i + 1:end], d[i]
        if pad > 7 or pad and (not b or b[-1] & (1 << pad) - 1):
            raise invalid()
        return b, pad

    def body(self, v): return bytes((v[1],)) + v[0]


class Text(Type):
    """A string in one of the encodings; good says whether its bytes can be there. The value is a str, or the bytes of those that are not UTF-8."""

    def __init__(self, tag, good=None, raw=False): self.tag, self.good, self.raw = tag, good, raw

    def value(self, d, i, end, depth):
        b = d[i:end]
        if self.good is not None and not self.good(b):
            raise invalid()
        if self.raw:
            return b
        try:
            return b.decode()
        except UnicodeDecodeError:
            raise invalid() from None

    def body(self, v): return v if self.raw else v.encode()


def _decodes(encoding, unit):
    def good(b):
        try:
            return len(b) % unit == 0 and (b.decode(encoding), True)[1]
        except UnicodeDecodeError:
            return False
    return good


class Time(Type):
    """A time as (year, month, day, hour, minute, second); with fractions, the nanoseconds or None after them."""

    def __init__(self, tag, fractions=False): self.tag, self.fractions = tag, fractions

    def value(self, d, i, end, depth):
        b, y, more = d[i:end], 2 if self.tag == 23 else 4, ()
        if self.fractions:
            nano = None
            if b[14:15] == b".":
                f = b[15:24]
                k = next((k for k, c in enumerate(f) if not 48 <= c < 58), len(f))
                if not k or f[k - 1] == 48:
                    raise invalid()
                nano, b = int(f[:k]) * 10 ** (9 - k), b[:14] + b[15 + k:]
            more = nano,
        if len(b) != y + 11 or b[-1] != 90 or not b[:-1].isdigit():
            raise invalid()
        year, rest = int(b[:y]), [int(b[k:k + 2]) for k in range(y, y + 10, 2)]
        if y == 2:
            year += 1900 if year >= 50 else 2000
        month, day, hour, minute, second = rest
        leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
        if not 1 <= month <= 12 or not 1 <= day <= (31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)[month - 1] or hour > 23 or minute > 59 or second > 59:
            raise invalid()
        return (year, *rest, *more)

    def body(self, v):
        r = (f"{v[0] % 100:02}" if self.tag == 23 else f"{v[0]:04}") + "".join(f"{x:02}" for x in v[1:6])
        if self.fractions and v[6] is not None:
            r += "." + f"{v[6]:09}".rstrip("0")
        return r.encode() + b"Z"


class Opt(Type):
    """A value that may not be there: None."""

    def __init__(self, of): self.of = of

    def can(self, t): return self.of.can(t)

    def read(self, p):
        t = p.peek()
        return self.of.read(p) if t is not None and self.of.can(t) else None

    def dump(self, v): return b"" if v is None else self.of.dump(v)


class Default(Opt):
    """A value that has to be left out when it is the usual one."""

    def __init__(self, of, usual): self.of, self.usual = of, usual

    def read(self, p):
        v = super().read(p)
        if v is None:
            return self.usual
        if v == self.usual:
            raise Bad("EncodedDefault", "DEFAULT value was explicitly encoded")
        return v

    def dump(self, v): return b"" if v == self.usual else self.of.dump(v)


class Explicit(Type):
    def __init__(self, n, of): self.tag, self.of = 0xa0 | n, of

    def value(self, d, i, end, depth): return inside(self.of, d, i, end, depth)

    def body(self, v): return self.of.dump(v)


class Implicit(Type):
    def __init__(self, n, of): self.tag, self.of = 0x80 | n | of.tag & 32, of

    def value(self, d, i, end, depth): return self.of.value(d, i, end, depth)

    def body(self, v): return self.of.body(v)


class Octets(Type):
    """A value written inside octets."""
    tag = 4

    def __init__(self, of): self.of = of

    def value(self, d, i, end, depth): return inside(self.of, d, i, end, depth)

    def body(self, v): return self.of.dump(v)


def inside(of, d, i, end, depth):
    p = Parser(d, i, end, nested(depth))
    v = of.read(p)
    p.finish()
    return v


class Record:
    def __init__(self, **fields): self.__dict__.update(fields)

    def __eq__(self, other): return type(other) is Record and self.__dict__ == other.__dict__

    def __hash__(self): return hash(tuple(self.__dict__.values()))


class Struct(Type):
    tag = SEQUENCE

    def __init__(self, name, **fields):
        self.name, self.fields = name, list(fields.items())

    def value(self, d, i, end, depth):
        p, r = Parser(d, i, end, nested(depth)), Record()
        for name, of in self.fields:
            try:
                v = of.read_for(p, r) if type(of) is DefinedBy else of.read(p)
            except Bad as e:
                raise e.at(f"{self.name}::{name}")
            setattr(r, name, v)
        p.finish()
        return r

    def body(self, v): return b"".join([of.dump_for(v, name) if type(of) is DefinedBy else of.dump(getattr(v, name, None)) for name, of in self.fields])


class DefinedBy:
    """A field whose type depends on another one, an identifier: a table, where None is no value at all, and whether others can be there."""

    def __init__(self, field, table, others): self.field, self.table, self.others = field, table, others

    def _of(self, r):
        k = getattr(r, self.field)
        if k in self.table:
            return self.table[k]
        if not self.others:
            raise Bad("UnknownDefinedBy", "DEFINED BY with unknown value")
        return ANY

    def read_for(self, p, r):
        of = self._of(r)
        return None if of is None else of.read(p)

    def dump_for(self, r, name):
        of = self._of(r)
        return b"" if of is None else of.dump(getattr(r, name, None))


class Choice(Type):
    def __init__(self, name, **variants): self.name, self.variants = name, list(variants.items())

    def can(self, t): return any(of.can(t) for _, of in self.variants)

    def read(self, p):
        a = p.i
        t, i = p.tlv()
        for name, of in self.variants:
            if of.can(t):
                try:
                    return name, of.read(Parser(p.d, a, p.i, p.depth))
                except Bad as e:
                    raise e.at(f"{self.name}::{name}")
        raise unexpected(t)

    def dump(self, v): return dict(self.variants)[v[0]].dump(v[1])


class SequenceOf(Type):
    tag = SEQUENCE

    def __init__(self, of, low=0, high=(1 << 64) - 1): self.of, self.low, self.high = of, low, high

    def value(self, d, i, end, depth):
        p, r = Parser(d, i, end, nested(depth)), []
        while p.i < end:
            try:
                r.append(self.of.read(p))
            except Bad as e:
                raise e.at(len(r))
        if not self.low <= len(r) <= self.high:
            raise _size(self.low, self.high, len(r))
        return r

    def body(self, v): return b"".join(map(self.of.dump, v))


class SetOf(Type):
    tag = SET

    def __init__(self, of): self.of = of

    def value(self, d, i, end, depth):
        p, r, last = Parser(d, i, end, nested(depth)), [], None
        while p.i < end:
            a = p.i
            try:
                p.tlv()
                b = d[a:p.i]
                if last is not None and b < last:
                    raise Bad("InvalidSetOrdering", "SET value was ordered incorrectly")
                last = b
                r.append(self.of.read(Parser(d, a, p.i, p.depth)))
            except Bad as e:
                raise e.at(len(r))
        return r

    def body(self, v): return b"".join(sorted(map(self.of.dump, v)))


TLV, NULL, BOOL, OID, BITS, UINT, INT, OCTETS, SEQ = Tlv(), Null(), Boolean(), Oid(), Bits(), Big(), Big(True), Raw(4), Raw(SEQUENCE)
U8, U16, U32, U64, ENUM = Unsigned(8), Unsigned(16), Unsigned(32), Unsigned(64), Unsigned(32, 10)
_printable = frozenset(b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 '()+,-./:=?")
PRINTABLE, NUMERIC, IA5, UTF8 = Text(19, lambda b: _printable.issuperset(b)), Text(18, lambda b: all(48 <= c < 58 or c == 32 for c in b)), Text(22, lambda b: b.isascii()), Text(12)
VISIBLE, ANY_VISIBLE = Text(26, lambda b: all(32 <= c < 127 for c in b)), Text(26)
BMP, UNIVERSAL = Text(30, _decodes("utf-16-be", 2), True), Text(28, _decodes("utf-32-be", 4), True)
UTC_TIME, X509_TIME, TIME = Time(23), Time(24), Time(24, True)
ANY = Opt(TLV)


def parse(of, data):
    """The value that is all of the data. Raises Bad."""
    p = Parser(data, 0, len(data), 0)
    v = of.read(p)
    p.finish()
    return v


def load(of, data):
    """The same, with the error of the package."""
    try:
        return parse(of, data)
    except Bad as e:
        raise ValueError("error parsing asn1 value: " + e.debug()) from None

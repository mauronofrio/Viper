"""PEM as the crate pem reads and writes it."""
import base64

import _ckeys


class Pem:
    __slots__ = ("tag", "headers", "data")

    def __init__(self, tag, data, headers=()): self.tag, self.data, self.headers = tag, data, headers

    def header(self, name): return next((v for k, v in reversed(self.headers) if k == name), None)

    def encode(self):
        r = [f"-----BEGIN {self.tag}-----"]
        if self.headers:
            r += [f"{k}: {v}" for k, v in self.headers] + [""]
        s = base64.b64encode(self.data).decode()
        r += [s[i:i + 64] for i in range(0, len(s), 64)]
        return ("\n".join(r) + f"\n-----END {self.tag}-----\n").encode()


def _bad(what):
    return ValueError("Unable to load PEM file. See https://cryptography.io/en/latest/faq/#why-can-t-i-import-my-pem-file for more details. " + what)


def _quoted(s):
    """A string as Rust shows it."""
    return '"' + "".join({'"': '\\"', "\\": "\\\\", "\n": "\\n", "\r": "\\r", "\t": "\\t", "\0": "\\0"}.get(c) or (c if c.isprintable() else f"\\u{{{ord(c):x}}}") for c in s) + '"'


def _text(b):
    try:
        return b.decode()
    except UnicodeDecodeError as e:
        n = "None" if "unexpected end" in e.reason else f"Some({e.end - e.start})"
        raise _bad(f"NotUtf8(Utf8Error {{ valid_up_to: {e.start}, error_len: {n} }})") from None


_alphabet = {c: i for i, c in enumerate(b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/")}


def _why(s):
    """What is wrong with data in base64."""
    n = len(s)
    if n % 4 == 1 and s[-1] != 61 and s[-1] not in _alphabet:
        return f"Invalid symbol {s[-1]}, offset {n - 1}."
    start = max(n - (n % 4 or 4), 0)
    for i in range(start):
        if s[i] not in _alphabet:
            return f"Invalid symbol {s[i]}, offset {i}."
    pad, first, count = 0, 0, 0
    for i in range(start, n):
        c = s[i]
        if c == 61:
            if i - start < 2:
                return f"Invalid symbol 61, offset {i}."
            first = first or i
            pad += 1
        elif pad:
            return f"Invalid symbol 61, offset {first}."
        elif c not in _alphabet:
            return f"Invalid symbol {c}, offset {i}."
        else:
            count += 1
    if count < 2:
        return f"Invalid input length: {start + count}"
    if (pad + count) % 4:
        return "Invalid padding"
    i = start + count - 1
    return f"Invalid last symbol 0x{s[i]:02X} ({chr(s[i])!r}) at offset {i}, decoded as 0b{_alphabet[s[i]]:08b}."


def _decode(text):
    s = "".join([c for c in text if not c.isspace() or "\x1c" <= c <= "\x1f"] if any("\x1c" <= c <= "\x1f" for c in text) else text.split()).encode()
    try:
        r = base64.b64decode(s, validate=True)
        if base64.b64encode(r) == s:
            return r
    except ValueError:
        pass
    raise _bad(f"InvalidData({_why(s)})")


def _skip(d, i):
    while i < len(d) and d[i] in b" \t\n\r":
        i += 1
    return i


def _sections(d):
    """The parts of each block: tag, headers, data, tag at the end."""
    i = 0
    while i < len(d):
        a = _ckeys.after(d, b"-----BEGIN ", i)
        b = _ckeys.after(d, b"-----", a) if a >= 0 else -1
        c = _ckeys.after(d, b"-----END ", _skip(d, b)) if b >= 0 else -1
        e = _ckeys.after(d, b"-----", c) if c >= 0 else -1
        if e < 0:
            return
        i = _skip(d, e)
        body, headers = d[_skip(d, b):c - 9], b""
        for blank in (b"\n\n", b"\r\n\r\n"):
            if (k := _ckeys.after(body, blank, 0)) >= 0:
                headers, body = body[:k - len(blank)], body[k:]
                break
        yield d[a:b - 5], headers, body, d[c:e - 5]


def _load(begin, headers, body, end):
    tag = _text(begin)
    if not tag:
        raise _bad("MissingBeginTag")
    last = _text(end)
    if not last:
        raise _bad("MissingEndTag")
    if tag != last:
        raise _bad(f"MismatchedTags({_quoted(tag)}, {_quoted(last)})")
    data, lines = _decode(_text(body)), _text(headers).split("\n")
    if not lines[-1]:
        lines.pop()
    pairs = []
    for x in lines:
        x = x.removesuffix("\r")
        k, colon, v = x.partition(":")
        if not colon:
            raise _bad(f"InvalidHeader({_quoted(x)})")
        pairs.append((k.strip(), v.strip()))
    return Pem(tag, data, pairs)


def parse(data):
    """The first block."""
    for x in _sections(data):
        return _load(*x)
    raise _bad("MalformedFraming")


def parse_many(data): return [_load(*x) for x in _sections(data)]


def find(data, tags, missing):
    """The first block with one of the tags."""
    every = parse_many(data)
    if not every:
        raise _bad("MalformedFraming")
    for p in every:
        if p.tag in tags:
            return p
    raise ValueError(missing)


def encoded(tag, der, encoding):
    """The data in one of the two encodings."""
    from cryptography.hazmat.bindings._rust._serial import Encoding
    if encoding is Encoding.DER:
        return der
    if encoding is Encoding.PEM:
        return Pem(tag, der).encode()
    raise TypeError("encoding must be Encoding.DER or Encoding.PEM")

"""NormalizedString and PreTokenizedString: texts that know where they come from."""
import _tok

from ._args import BEHAVIORS, PanicException, behavior, choice, integer, is_a, pattern, publish, shown, size, text, vec, what, wrong
from ._encoding import Encoding


def _called(func, error, check=None):
    """func for a place where the original cannot give an error back: it stops."""
    def f(c):
        try:
            r = func(c)
        except PanicException:
            raise
        except BaseException as e:
            raise PanicException(f"{error}: {shown(e)}") from None
        return r if check is None else check(r, error)
    return f


def _flag(r, error):
    if not isinstance(r, bool):
        raise PanicException(f"{error}: TypeError: {what(r)} is not an instance of 'bool'")
    return r


def _char(r, error):
    if not isinstance(r, str):
        raise PanicException(f"{error}: TypeError: {what(r)} is not an instance of 'str'")
    if not r:
        raise PanicException(error)
    return r


def _callable(func, error):
    if not callable(func):
        raise TypeError(error)
    return error


class _Text:
    """What the two kinds of NormalizedString do."""

    @property
    def normalized(self):
        return _tok.norm_text(self._c)

    @property
    def original(self):
        return _tok.norm_original(self._c)

    def nfd(self):
        _tok.norm_do(self._c, 0)

    def nfkd(self):
        _tok.norm_do(self._c, 1)

    def nfc(self):
        _tok.norm_do(self._c, 2)

    def nfkc(self):
        _tok.norm_do(self._c, 3)

    def lowercase(self):
        _tok.norm_do(self._c, 4)

    def uppercase(self):
        _tok.norm_do(self._c, 5)

    def lstrip(self):
        _tok.norm_do(self._c, 6)

    def rstrip(self):
        _tok.norm_do(self._c, 7)

    def strip(self):
        _tok.norm_do(self._c, 8)

    def clear(self):
        _tok.norm_do(self._c, 9)

    def prepend(self, s):
        _tok.norm_add(self._c, text(s, "s"), True)

    def append(self, s):
        _tok.norm_add(self._c, text(s, "s"), False)

    def slice(self, range):
        n = _tok.norm_len(self._c)                   # bytes, where characters are meant: so does the original
        if isinstance(range, slice):
            b, e, _ = range.indices(n)
        elif isinstance(range, tuple) and len(range) == 2:
            b, e = size(range[0], "range"), size(range[1], "range")
        elif hasattr(type(range), "__index__"):
            b = range.__index__()
            if b < 0:
                if -b > n:
                    raise ValueError(f"{-b} is bigger than max len")
                b += n
            e = b + 1
        else:
            bad = what(range)
            raise wrong(TypeError(f"failed to extract enum PyRange ('int | Tuple[uint, uint] | slice')\n- variant Single (int): TypeError: failed to extract field PyRange::Single.0, caused by TypeError: {bad} cannot be interpreted as an integer\n"
                                  f"- variant Range (Tuple[uint, uint]): TypeError: {bad} is not an instance of 'tuple'\n- variant Slice (slice): TypeError: failed to extract field PyRange::Slice.0, caused by TypeError: {bad} is not an instance of 'slice'"), "range")
        c = _tok.norm_slice(self._c, b, e)
        return None if c is None else _owned(c)

    def filter(self, func):
        error = _callable(func, "`filter` expect a callable with the signature: `fn(char) -> bool`")
        _tok.norm_filter(self._c, _called(func, error, _flag))

    def for_each(self, func):
        error = _callable(func, "`for_each` expect a callable with the signature: `fn(char)`")
        _tok.norm_each(self._c, _called(func, error))

    def map(self, func):
        error = _callable(func, "`map` expect a callable with the signature: `fn(char) -> char`")
        _tok.norm_map(self._c, _called(func, error, _char))

    def split(self, pattern, behavior):
        return [_owned(c) for c in _tok.norm_split(self._c, _pattern(pattern), ORDER.index(_behavior(behavior, "behavior")))]

    def replace(self, pattern, content):
        _tok.norm_replace(self._c, _pattern(pattern), text(content, "content"))


_pattern, _behavior = pattern, behavior
ORDER = list(BEHAVIORS.values())


class NormalizedString(_Text):
    def __init__(self, sequence):
        self._c = _tok.norm(text(sequence, "sequence"))

    def __repr__(self):
        return f'NormalizedString(original="{self.original}", normalized="{self.normalized}")'

    def __str__(self):
        return self.normalized

    def __getitem__(self, range):
        return self.slice(range)


class NormalizedStringRefMut(_Text):
    """A text that a tokenizer is working on, good until the function that got it ends."""

    def __init__(self):
        raise TypeError("cannot create 'tokenizers.NormalizedStringRefMut' instances")


def _owned(c):
    n = NormalizedString.__new__(NormalizedString)
    n._c = c
    return n


def borrowed(c):
    n = NormalizedStringRefMut.__new__(NormalizedStringRefMut)
    n._c = c
    return n


class Token:
    def __init__(self, id, value, offsets):
        if len(is_a(offsets, tuple, "offsets")) != 2:
            raise wrong(ValueError(f"expected tuple of length 2, but got tuple of length {len(offsets)}"), "offsets")
        self._t = integer(id, 32, "id"), text(value, "value"), (size(offsets[0], "offsets"), size(offsets[1], "offsets"))

    @property
    def id(self):
        return self._t[0]

    @property
    def value(self):
        return self._t[1]

    @property
    def offsets(self):
        return self._t[2]

    def as_tuple(self):
        return self._t


def token(t):
    self = Token.__new__(Token)
    self._t = t
    return self


def _through(f):
    """The errors of f become those of the tokenizer."""
    def g(*args):
        try:
            return f(*args)
        except PanicException:
            raise
        except BaseException as e:
            raise shown(e) from None
    return g


class _Pieces:
    """What the two kinds of PreTokenizedString do."""

    def split(self, func):
        _callable(func, "`split` expect a callable with the signature: `fn(index: int, normalized: NormalizedString) -> List[NormalizedString]`")
        _tok.pieces_split(self._c, _through(lambda i, c: vec(func(i, _owned(c)), lambda x, name: is_a(x, NormalizedString)._c)))

    def normalize(self, func):
        _callable(func, "`normalize` expect a callable with the signature: `fn(normalized: NormalizedString)`")
        _tok.pieces_normalize(self._c, _through(lambda c: func(borrowed(c))))

    def tokenize(self, func):
        _callable(func, "`tokenize` expect a callable with the signature: `fn(str) -> List[Token]`")
        _tok.pieces_tokenize(self._c, _through(lambda s: [is_a(x, Token)._t for x in is_a(func(s), list)]))

    def to_encoding(self, type_id=0, word_idx=None):
        return Encoding._of(_tok.pieces_encoding(self._c, integer(type_id, 32, "type_id"), None if word_idx is None else integer(word_idx, 32, "word_idx")))

    def get_splits(self, offset_referential="original", offset_type="char"):
        original = choice(offset_referential, ("original", "normalized"), "OffsetReferential", "offset_referential") == "original"
        chars = choice(offset_type, ("byte", "char"), "OffsetType", "offset_type") == "char"
        return [(s, o, None if t is None else [token(x) for x in t]) for s, o, t in _tok.pieces_list(self._c, original, chars)]


class PreTokenizedString(_Pieces):
    def __init__(self, sequence):
        self._c = _tok.pieces(text(sequence, "s"))


class PreTokenizedStringRefMut(_Pieces):
    def __init__(self):
        raise TypeError("cannot create 'tokenizers.PreTokenizedString' instances")


PreTokenizedStringRefMut.__name__ = PreTokenizedStringRefMut.__qualname__ = "PreTokenizedString"
publish([NormalizedString, NormalizedStringRefMut, PreTokenizedString, PreTokenizedStringRefMut, Token], "tokenizers")


def _normalize(obj, c):
    obj.normalize(borrowed(c))


def _pre_tokenize(obj, c):
    p = PreTokenizedStringRefMut.__new__(PreTokenizedStringRefMut)
    p._c = c
    obj.pre_tokenize(p)


def _decode(obj, tokens):
    return vec(obj.decode_chain(tokens), text)


_tok.setup(PanicException, _through(_normalize), _through(_pre_tokenize), _through(_decode))      # what the custom parts of a tokenizer call

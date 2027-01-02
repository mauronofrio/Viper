"""tokenizers.pre_tokenizers, whose work is done in C++ (ext_tok.cpp)."""
import _tok

from ._args import Part, behavior, char, field, flag, is_a, items_of, no_pattern, pattern, publish, put_item, scheme, size, text, wrap
from ._strings import PreTokenizedString


class PreTokenizer(Part):
    _family = 1
    _title = "PreTokenizer"

    @staticmethod
    def custom(pretok):
        return wrap(PreTokenizer, {}, _tok.custom(1, pretok))

    def pre_tokenize(self, pretok):
        _tok.pre_tokenize(self._c, is_a(pretok, PreTokenizedString, "pretok")._c)

    def pre_tokenize_str(self, sequence):
        c = _tok.pieces(text(sequence, "s"))
        _tok.pre_tokenize(self._c, c)
        return [(s, o) for s, o, _ in _tok.pieces_list(c, True, True)]


class ByteLevel(PreTokenizer):
    _kind = "ByteLevel"
    add_prefix_space = field("add_prefix_space", flag)
    trim_offsets = field("trim_offsets", flag)
    use_regex = field("use_regex", flag)

    def __init__(self, add_prefix_space=True, trim_offsets=True, use_regex=True, **_kwargs):
        self._make(flag(add_prefix_space, "add_prefix_space"), flag(trim_offsets, "trim_offsets"), flag(use_regex, "use_regex"))

    @staticmethod
    def alphabet():
        return _tok.alphabet()


class Whitespace(PreTokenizer):
    _kind = "Whitespace"

    def __init__(self):
        self._make()


class WhitespaceSplit(PreTokenizer):
    _kind = "WhitespaceSplit"

    def __init__(self):
        self._make()


def _behavior_of():
    def get(self):
        return _tok.comp_get(self._c, "behavior").lower()

    def put(self, value):
        text(value, "behavior")
        _tok.comp_set(self._c, "behavior", _behavior(value))
    return property(get, put)


class Split(PreTokenizer):
    _kind = "Split"
    pattern = no_pattern("split")
    behavior = _behavior_of()
    invert = field("invert", flag)

    def __init__(self, pattern, behavior, invert=False):
        self._make(_pattern(pattern), _behavior(behavior, "behavior"), flag(invert, "invert"))


class CharDelimiterSplit(PreTokenizer):
    _kind = "CharDelimiterSplit"
    delimiter = field("delimiter", char)

    def __init__(self, delimiter):
        self._make(char(delimiter, "delimiter"))


class BertPreTokenizer(PreTokenizer):
    _kind = "BertPreTokenizer"

    def __init__(self):
        self._make()


class Punctuation(PreTokenizer):
    _kind = "Punctuation"
    behavior = _behavior_of()

    def __init__(self, behavior="isolated"):
        self._make(_behavior(behavior, "behavior"))


class Sequence(PreTokenizer):
    _kind = "Sequence"

    def __init__(self, pretokenizers):
        self._make(items_of(pretokenizers, PreTokenizer, "pre_tokenizers"))

    def __getitem__(self, index):
        index = size(index, "index")
        if self._one:
            raise IndexError("This processor is not a Sequence, it does not support __getitem__")
        c = _tok.comp_item(self._c, index)
        if c is None:
            raise IndexError("Index not found")
        return wrap(PreTokenizer, KINDS, c, True)

    def __setitem__(self, index, value):
        put_item(self, PreTokenizer, index, value, "pre tokenizer", "pre tokenizer is not a sequence")


class Metaspace(PreTokenizer):
    _kind = "Metaspace"
    replacement = field("replacement", char)
    prepend_scheme = field("prepend_scheme", scheme)
    split = field("split", flag)

    def __init__(self, replacement="\u2581", prepend_scheme="always", split=True):
        char(replacement, "replacement")
        text(prepend_scheme, "prepend_scheme")
        flag(split, "split")
        self._make(replacement, scheme(prepend_scheme), split)


class Digits(PreTokenizer):
    _kind = "Digits"
    individual_digits = field("individual_digits", flag)

    def __init__(self, individual_digits=False):
        self._make(flag(individual_digits, "individual_digits"))


class FixedLength(PreTokenizer):
    _kind = "FixedLength"
    length = field("length", size)

    def __init__(self, length=5):
        self._make(size(length, "length"))


class UnicodeScripts(PreTokenizer):
    _kind = "UnicodeScripts"

    def __init__(self):
        self._make()


_pattern, _behavior = pattern, behavior
KINDS = {c._kind: c for c in (ByteLevel, Whitespace, WhitespaceSplit, Split, CharDelimiterSplit, BertPreTokenizer, Punctuation, Sequence, Metaspace, Digits, FixedLength, UnicodeScripts)}
publish([PreTokenizer, *KINDS.values()], "tokenizers.pre_tokenizers")

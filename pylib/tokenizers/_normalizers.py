"""tokenizers.normalizers, whose work is done in C++ (ext_tok.cpp)."""
import _tok

from ._args import Part, field, flag, flag_or_none, integer, items_of, no_pattern, pattern, publish, put_item, size, text, vec, wrap, wrong
from ._strings import NormalizedString, NormalizedStringRefMut


class Normalizer(Part):
    _family = 0
    _title = "Normalizer"

    @staticmethod
    def custom(obj):
        return wrap(Normalizer, {}, _tok.custom(0, obj))

    def normalize(self, normalized):
        if not isinstance(normalized, (NormalizedString, NormalizedStringRefMut)):
            raise wrong(TypeError(f"failed to extract enum PyNormalizedStringMut ('Owned | RefMut')\n- variant Owned (Owned): TypeError: failed to extract field PyNormalizedStringMut::Owned.0, caused by TypeError: '{type(normalized).__name__}' object is not an instance of 'NormalizedString'\n"
                                  f"- variant RefMut (RefMut): TypeError: failed to extract field PyNormalizedStringMut::RefMut.0, caused by TypeError: '{type(normalized).__name__}' object is not an instance of 'NormalizedStringRefMut'"), "normalized")
        _tok.normalize(self._c, normalized._c)

    def normalize_str(self, sequence):
        return _tok.normalize_str(self._c, text(sequence, "sequence"))


class BertNormalizer(Normalizer):
    _kind = "BertNormalizer"
    clean_text = field("clean_text", flag)
    handle_chinese_chars = field("handle_chinese_chars", flag)
    strip_accents = field("strip_accents", flag_or_none)
    lowercase = field("lowercase", flag)

    def __init__(self, clean_text=True, handle_chinese_chars=True, strip_accents=None, lowercase=True):
        self._make(flag(clean_text, "clean_text"), flag(handle_chinese_chars, "handle_chinese_chars"), flag_or_none(strip_accents, "strip_accents"), flag(lowercase, "lowercase"))


class NFD(Normalizer):
    _kind = "NFD"

    def __init__(self):
        self._make()


class NFKD(Normalizer):
    _kind = "NFKD"

    def __init__(self):
        self._make()


class NFC(Normalizer):
    _kind = "NFC"

    def __init__(self):
        self._make()


class NFKC(Normalizer):
    _kind = "NFKC"

    def __init__(self):
        self._make()


class Sequence(Normalizer):
    _kind = "Sequence"

    def __init__(self, normalizers):
        self._make(items_of(normalizers, Normalizer, "normalizers"))

    def __len__(self):
        return 1 if self._one else _tok.comp_len(self._c)

    def __getitem__(self, index):
        index = size(index, "index")
        if self._one:
            return wrap(Normalizer, KINDS, self._c, True)
        c = _tok.comp_item(self._c, index)
        if c is None:
            raise IndexError("Index not found")
        return wrap(Normalizer, KINDS, c, True)

    def __setitem__(self, index, value):
        put_item(self, Normalizer, index, value, "normalizer", "normalizer is not a sequence")


class Lowercase(Normalizer):
    _kind = "Lowercase"

    def __init__(self):
        self._make()


class Strip(Normalizer):
    _kind = "Strip"
    left = field("left", flag, "strip_left")
    right = field("right", flag, "strip_right")

    def __init__(self, left=True, right=True):
        self._make(flag(left, "left"), flag(right, "right"))


class Prepend(Normalizer):
    _kind = "Prepend"
    prepend = field("prepend", text)

    def __init__(self, prepend="\u2581"):
        self._make(text(prepend, "prepend"))


class ByteLevel(Normalizer):
    _kind = "ByteLevel"

    def __init__(self):
        self._make()


class StripAccents(Normalizer):
    _kind = "StripAccents"

    def __init__(self):
        self._make()


class Nmt(Normalizer):
    _kind = "Nmt"

    def __init__(self):
        self._make()


class Precompiled(Normalizer):
    _kind = "Precompiled"

    def __init__(self, precompiled_charsmap):
        if not isinstance(precompiled_charsmap, (bytes, bytearray)):
            precompiled_charsmap = bytes(vec(precompiled_charsmap, lambda x, name: integer(x, 8, name), "precompiled_charsmap"))
        try:
            self._make(precompiled_charsmap)
        except Exception as e:
            raise Exception(f"Error while attempting to build Precompiled normalizer: {e}") from None


class Replace(Normalizer):
    _kind = "Replace"
    pattern = no_pattern("replace")
    content = field("content", text)

    def __init__(self, pattern, content):
        self._make(_pattern(pattern), text(content, "content"))


_pattern = pattern
KINDS = {c._kind: c for c in (BertNormalizer, NFD, NFKD, NFC, NFKC, Sequence, Lowercase, Strip, Prepend, ByteLevel, StripAccents, Nmt, Precompiled, Replace)}
publish([Normalizer, *KINDS.values()], "tokenizers.normalizers")

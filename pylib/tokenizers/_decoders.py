"""tokenizers.decoders, whose work is done in C++ (ext_tok.cpp)."""
import _tok

from ._args import PanicException, Part, char, field, flag, ids, is_a, pattern, publish, scheme, size, text, texts, u32, wrap, wrong


class Decoder(Part):
    _family = 3
    _title = "Decoder"

    @staticmethod
    def custom(decoder):
        return wrap(Decoder, {}, _tok.custom(3, decoder))

    def decode(self, tokens):
        return _tok.decode(self._c, texts(tokens, "tokens"))


class ByteLevel(Decoder):
    _kind = "ByteLevel"

    def __init__(self, **_kwargs):
        self._make(True, True, True)


class Replace(Decoder):
    _kind = "Replace"

    def __init__(self, pattern, content):
        self._make(_pattern(pattern), text(content, "content"))


class WordPiece(Decoder):
    _kind = "WordPiece"
    prefix = field("prefix", text)
    cleanup = field("cleanup", flag)

    def __init__(self, prefix="##", cleanup=True):
        self._make(text(prefix, "prefix"), flag(cleanup, "cleanup"))


class ByteFallback(Decoder):
    _kind = "ByteFallback"

    def __init__(self):
        self._make()


class Fuse(Decoder):
    _kind = "Fuse"

    def __init__(self):
        self._make()


class Strip(Decoder):
    _kind = "Strip"
    content = field("content", char)
    start = field("start", size)
    stop = field("stop", size)

    def __init__(self, content=" ", left=0, right=0):
        self._make(char(content, "content"), size(left, "left"), size(right, "right"))


class Metaspace(Decoder):
    _kind = "Metaspace"
    replacement = field("replacement", char)
    prepend_scheme = field("prepend_scheme", scheme)
    split = field("split", flag)

    def __init__(self, replacement="\u2581", prepend_scheme="always", split=True):
        char(replacement, "replacement")
        text(prepend_scheme, "prepend_scheme")
        flag(split, "split")
        self._make(replacement, scheme(prepend_scheme), split)


class BPEDecoder(Decoder):
    _kind = "BPEDecoder"
    suffix = field("suffix", text)

    def __init__(self, suffix="</w>"):
        self._make(text(suffix, "suffix"))


class CTC(Decoder):
    _kind = "CTC"
    pad_token = field("pad_token", text)
    word_delimiter_token = field("word_delimiter_token", text)
    cleanup = field("cleanup", flag)

    def __init__(self, pad_token="<pad>", word_delimiter_token="|", cleanup=True):
        self._make(text(pad_token, "pad_token"), text(word_delimiter_token, "word_delimiter_token"), flag(cleanup, "cleanup"))


class Sequence(Decoder):
    _kind = "Sequence"

    def __init__(self, decoders):
        parts = []
        for d in is_a(decoders, list, "decoders_py"):
            if not _tok.comp_name(is_a(d, Decoder)._c):
                raise PanicException("not implemented")
            parts.append(_tok.comp_copy(d._c))
        self._make(parts)


class DecodeStream:
    def __init__(self, ids=None, skip_special_tokens=False):
        self._c = _tok.stream([] if ids is None else _ids(ids, "ids"), bool(skip_special_tokens is not None and flag(skip_special_tokens, "skip_special_tokens")))

    def step(self, tokenizer, id):
        from .tokenizers import Tokenizer
        is_a(tokenizer, Tokenizer, "tokenizer")
        try:
            new = [u32(id)]
        except (TypeError, OverflowError):
            try:
                new = _ids(id)
            except (TypeError, OverflowError):
                raise wrong(TypeError("StreamInput must be either an integer or a list of integers"), "id") from None
        return _tok.stream_step(self._c, tokenizer._c, new)

    def __copy__(self):
        s = DecodeStream.__new__(DecodeStream)
        s._c = _tok.stream_copy(self._c)
        return s

    def __deepcopy__(self, _memo):
        return self.__copy__()


_pattern, _ids = pattern, ids
KINDS = {c._kind: c for c in (ByteLevel, Replace, WordPiece, ByteFallback, Fuse, Strip, Metaspace, BPEDecoder, CTC, Sequence)}
publish([Decoder, DecodeStream, *KINDS.values()], "tokenizers.decoders")

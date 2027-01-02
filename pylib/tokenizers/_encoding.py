"""Encoding: what a tokenizer makes of a text."""
import warnings

import _tok

from ._args import flag, ignored, integer, is_a, publish, size, text, vec


def side(value, error):
    """Is it the left one?"""
    if text(value) not in ("left", "right"):
        raise ValueError(error)
    return value == "left"


def deprecated(version, message):
    warnings.warn(f"Deprecated in {version}: {message}", DeprecationWarning, stacklevel=3)


class Encoding:
    def __init__(self):
        self._c = _tok.enc()

    @staticmethod
    def _of(c):
        e = Encoding.__new__(Encoding)
        e._c = c
        return e

    def __getstate__(self):
        return _tok.enc_text(self._c).encode()

    def __setstate__(self, state):
        self._c = _tok.enc_load(is_a(state, bytes), "Error while attempting to unpickle Encoding: ")

    def __repr__(self):
        return f"Encoding(num_tokens={len(self)}, attributes=[ids, type_ids, tokens, offsets, attention_mask, special_tokens_mask, overflowing])"

    def __len__(self):
        return _tok.enc_len(self._c)

    @staticmethod
    def merge(encodings, growing_offsets=True):
        return Encoding._of(_tok.enc_merge(vec(encodings, lambda e, name: is_a(e, Encoding, name)._c, "encodings"), flag(growing_offsets, "growing_offsets")))

    @property
    def n_sequences(self):
        return _tok.enc_get(self._c, 9)

    def set_sequence_id(self, sequence_id):
        _tok.enc_sequence(self._c, size(sequence_id, "sequence_id"))

    @property
    def ids(self):
        return _tok.enc_get(self._c, 0)

    @property
    def tokens(self):
        return _tok.enc_get(self._c, 2)

    @property
    def words(self):
        deprecated("0.9.4", "Encoding.words is deprecated, please use Encoding.word_ids instead.")
        return _tok.enc_get(self._c, 3)

    @property
    def word_ids(self):
        return _tok.enc_get(self._c, 3)

    @property
    def sequence_ids(self):
        return _tok.enc_get(self._c, 8)

    @property
    def type_ids(self):
        return _tok.enc_get(self._c, 1)

    @property
    def offsets(self):
        return _tok.enc_get(self._c, 4)

    @property
    def special_tokens_mask(self):
        return _tok.enc_get(self._c, 5)

    @property
    def attention_mask(self):
        return _tok.enc_get(self._c, 6)

    @property
    def overflowing(self):
        return [Encoding._of(c) for c in _tok.enc_get(self._c, 7)]

    def word_to_tokens(self, word_index, sequence_index=0):
        return _tok.enc_word(self._c, integer(word_index, 32, "word_index"), size(sequence_index, "sequence_index"), False)

    def word_to_chars(self, word_index, sequence_index=0):
        return _tok.enc_word(self._c, integer(word_index, 32, "word_index"), size(sequence_index, "sequence_index"), True)

    def token_to_sequence(self, token_index):
        return _tok.enc_token(self._c, size(token_index, "token_index"), 0)

    def token_to_chars(self, token_index):
        return _tok.enc_token(self._c, size(token_index, "token_index"), 1)

    def token_to_word(self, token_index):
        return _tok.enc_token(self._c, size(token_index, "token_index"), 2)

    def char_to_token(self, char_pos, sequence_index=0):
        return _tok.enc_char(self._c, size(char_pos, "char_pos"), size(sequence_index, "sequence_index"), False)

    def char_to_word(self, char_pos, sequence_index=0):
        return _tok.enc_char(self._c, size(char_pos, "char_pos"), size(sequence_index, "sequence_index"), True)

    def pad(self, length, **kwargs):
        length = size(length, "length")
        left, pad_id, pad_type_id, pad_token = False, 0, 0, "[PAD]"
        for k, v in kwargs.items():
            if k == "direction":
                left = side(v, f"Unknown `direction`: `{v}`. Use one of `left` or `right`")
            elif k == "pad_id":
                pad_id = integer(v, 32)
            elif k == "pad_type_id":
                pad_type_id = integer(v, 32)
            elif k == "pad_token":
                pad_token = text(v)
            else:
                ignored(k)
        _tok.enc_pad(self._c, length, pad_id, pad_type_id, pad_token, left)

    def truncate(self, max_length, stride=0, direction="right"):
        max_length, stride = size(max_length, "max_length"), size(stride, "stride")
        _tok.enc_truncate(self._c, max_length, stride, side(text(direction, "direction"), f"Invalid truncation direction value : {direction}"))


publish([Encoding], "tokenizers")

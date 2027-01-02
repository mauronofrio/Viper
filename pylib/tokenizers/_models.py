"""tokenizers.models, whose work is done in C++ (ext_tok.cpp)."""
import os

import _tok

from ._args import couple, flag, flag_or_none, ignored, integer, is_a, publish, real, real_or_none, size, size_or_none, text, text_or_none, u32, vec, what, wrong
from ._encoding import deprecated
from ._strings import token


class Model:
    def __init__(self):
        self._c = _tok.bpe({}, [], 10000, None, None, None, None, False, False, False)

    def __getstate__(self):
        return _tok.model_text(self._c, 0).encode()

    def __setstate__(self, state):
        self._c = _tok.model_load(is_a(state, bytes), "Error while attempting to unpickle Model: ")

    def tokenize(self, sequence):
        return [token(t) for t in _tok.model_tokenize(self._c, text(sequence, "sequence"))]

    def token_to_id(self, token):
        return _tok.model_id(self._c, text(token, "token"))

    def id_to_token(self, id):
        return _tok.model_token(self._c, integer(id, 32, "id"))

    def save(self, folder, prefix=None, name=None):
        text(folder, "folder")
        text_or_none(prefix, "prefix")
        if text_or_none(name, "name") is not None:
            deprecated("0.10.0", "Parameter `name` of Model.save has been renamed `prefix`")
            if prefix is None:
                prefix = name
        saved = []
        for end, contents in _tok.model_files(self._c):
            saved.append(os.path.join(folder, end if prefix is None else f"{prefix}-{end}"))
            _tok.write(saved[-1], contents)
        return saved

    def get_trainer(self):
        from ._trainers import missing
        missing()

    def __repr__(self):
        return _tok.model_text(self._c, 2)

    def __str__(self):
        return _tok.model_text(self._c, 3)


def _field(name, check):
    def get(self):
        return _tok.model_get(self._c, name)

    def put(self, value):
        _tok.model_set(self._c, name, check(value, name))
    return property(get, put)


def _either(x, name, enum, variant, check):
    """x checked, or a text; enum and variant are what the original says when it is neither."""
    if isinstance(x, str):
        return text(x, name)
    try:
        return check(x)
    except Exception as e:
        e.__notes__ = []
        raise wrong(TypeError(f"failed to extract enum {enum} ('{variant} | Filename')\n- variant {variant} ({variant}): TypeError: failed to extract field {enum}::{variant}.0, caused by {type(e).__name__}: {e}\n"
                              f"- variant Filename (Filename): TypeError: failed to extract field {enum}::Filename.0, caused by TypeError: {what(x)} is not an instance of 'str'"), name) from None


def _vocab(x):
    return _either(x, "vocab", "PyVocab", "Vocab", lambda d: {text(k): u32(v) for k, v in is_a(d, dict).items()})


def _merges(x):
    return _either(x, "merges", "PyMerges", "Merges", lambda m: vec(m, lambda p, name: couple(p, text, text)))


def _prefixed(before, f, *args):
    """f(*args), whose errors say first what was being done."""
    try:
        return f(*args)
    except (TypeError, NotImplementedError):
        raise
    except Exception as e:
        raise Exception(before + str(e)) from None


def _words(path):
    return _tok.read_json_vocab(_tok.read(path), "")


class BPE(Model):
    dropout = _field("dropout", real_or_none)
    unk_token = _field("unk_token", text_or_none)
    continuing_subword_prefix = _field("continuing_subword_prefix", text_or_none)
    end_of_word_suffix = _field("end_of_word_suffix", text_or_none)
    fuse_unk = _field("fuse_unk", flag)
    byte_fallback = _field("byte_fallback", flag)
    ignore_merges = _field("ignore_merges", flag)

    def __init__(self, vocab=None, merges=None, **kwargs):
        if type(vocab) is not dict:                  # its contents are looked at later
            vocab = None if vocab is None else _vocab(vocab)
        if type(merges) is not list:
            merges = None if merges is None else _merges(merges)
        if (vocab is None) != (merges is None):
            if vocab is not None:
                _vocab(vocab)
            raise ValueError("`vocab` and `merges` must be both specified")
        if vocab is not None and isinstance(vocab, str) != isinstance(merges, str):
            raise ValueError("`vocab` and `merges` must be both be from memory or both filenames")
        o = {"cache_capacity": 10000, "dropout": None, "unk_token": None, "continuing_subword_prefix": None, "end_of_word_suffix": None, "fuse_unk": False, "byte_fallback": False, "ignore_merges": False}
        checks = {"cache_capacity": size, "dropout": real_or_none, "unk_token": text_or_none, "continuing_subword_prefix": text, "end_of_word_suffix": text, "fuse_unk": flag, "byte_fallback": flag, "ignore_merges": flag}
        for k, v in kwargs.items():
            if k in o:
                o[k] = checks[k](v)
            else:
                ignored(k)

        def build(vocab, merges):
            if o["dropout"] is not None and not 0 <= o["dropout"] <= 1:
                raise Exception("Dropout should be between 0 and 1, inclusive")
            if isinstance(vocab, str):
                vocab, merges = _words(vocab), _tok.read_merges(_tok.read(merges))
            return _tok.bpe(vocab or {}, merges or [], *o.values())
        c = _prefixed("Error while initializing BPE: ", build, vocab, merges)
        self._c = c or _prefixed("Error while initializing BPE: ", build, _vocab(vocab), _merges(merges))

    @staticmethod
    def read_file(vocab, merges):
        text(vocab, "vocab")
        text(merges, "merges")
        return _prefixed("Error while reading vocab & merges files: ", lambda: (_words(vocab), _tok.read_merges(_tok.read(merges))))

    @classmethod
    def from_file(cls, vocab, merges, **kwargs):
        text(vocab, "vocab")
        text(merges, "merges")
        return BPE(*_prefixed("Error while reading BPE files: ", lambda: (_words(vocab), _tok.read_merges(_tok.read(merges)))), **kwargs)

    def _clear_cache(self):
        _tok.model_cache(self._c, None)

    def _resize_cache(self, capacity):
        _tok.model_cache(self._c, size(capacity, "capacity"))


class WordPiece(Model):
    unk_token = _field("unk_token", text)
    continuing_subword_prefix = _field("continuing_subword_prefix", text)
    max_input_chars_per_word = _field("max_input_chars_per_word", lambda x, _name: size(x, "max"))

    def __init__(self, vocab=None, **kwargs):
        vocab = {} if vocab is None else vocab if type(vocab) is dict else _vocab(vocab)
        o = {"unk_token": "[UNK]", "continuing_subword_prefix": "##", "max_input_chars_per_word": 100}
        for k, v in kwargs.items():
            if k in o:
                o[k] = size(v) if k == "max_input_chars_per_word" else text(v)
            else:
                print(f"Ignored unknown kwargs option {k}", flush=True)
        if isinstance(vocab, str):
            vocab = _prefixed("Error while initializing WordPiece: ", lambda: _tok.read_lines_vocab(_tok.read(vocab)))
        self._c = _tok.wordpiece(vocab, *o.values()) or _tok.wordpiece(_vocab(vocab), *o.values())

    @staticmethod
    def read_file(vocab):
        text(vocab, "vocab")
        return _prefixed("Error while reading WordPiece file: ", lambda: _tok.read_lines_vocab(_tok.read(vocab)))

    @classmethod
    def from_file(cls, vocab, **kwargs):
        return WordPiece(WordPiece.read_file(vocab), **kwargs)


class WordLevel(Model):
    unk_token = _field("unk_token", text)

    def __init__(self, vocab=None, unk_token=None):
        vocab = {} if vocab is None else vocab if type(vocab) is dict else _vocab(vocab)
        unk_token = "<unk>" if unk_token is None else text(unk_token, "unk_token")
        if isinstance(vocab, str):
            vocab = _words(vocab)
        self._c = _tok.wordlevel(vocab, unk_token) or _tok.wordlevel(_vocab(vocab), unk_token)

    @staticmethod
    def read_file(vocab):
        text(vocab, "vocab")
        return _prefixed("Error while reading WordLevel file: ", _words, vocab)

    @classmethod
    def from_file(cls, vocab, unk_token=None):
        return WordLevel(WordLevel.read_file(vocab), unk_token)


class Unigram(Model):
    alpha = _field("alpha", real_or_none)
    nbest_size = _field("nbest_size", size_or_none)

    def __init__(self, vocab=None, unk_id=None, byte_fallback=None, alpha=None, nbest_size=None):
        vocab = None if vocab is None else vec(vocab, lambda p, name: couple(p, text, real, name), "vocab")
        size_or_none(unk_id, "unk_id")
        flag_or_none(byte_fallback, "byte_fallback")
        alpha = real_or_none(alpha, "alpha")
        size_or_none(nbest_size, "nbest_size")
        if vocab is None:
            if unk_id is not None:
                raise ValueError("`vocab` and `unk_id` must be both specified")
            vocab, unk_id, byte_fallback = [("<unk>", 0.0)], 0, False
        self._c = _prefixed("Error while loading Unigram: ", _tok.unigram, vocab, unk_id, bool(byte_fallback), alpha, nbest_size)

    def _clear_cache(self):
        _tok.model_cache(self._c, None)

    def _resize_cache(self, capacity):
        _tok.model_cache(self._c, size(capacity, "capacity"))


KINDS = {c.__name__: c for c in (BPE, WordPiece, WordLevel, Unigram)}
publish([Model, *KINDS.values()], "tokenizers.models")


def model(c):
    """The Python object of a native model."""
    cls = KINDS[_tok.model_name(c)]
    self = cls.__new__(cls)
    self._c = c
    return self

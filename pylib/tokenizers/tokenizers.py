"""The compiled half of tokenizers: everything but training is in C++ (ext_tok.cpp)."""
import _tok

from . import _decoders as decoders, _models as models, _normalizers as normalizers, _pre_tokenizers as pre_tokenizers, _processors as processors, _trainers as trainers
from ._args import Regex, flag, ids, ignored, integer, is_a, publish, size, size_or_none, text, text_or_none, vec, wrap
from ._encoding import Encoding, side
from ._strings import NormalizedString, PreTokenizedString, Token

__version__ = "0"


class AddedToken:
    def __init__(self, content=None, **kwargs):
        self._content = "" if content is None else text(content, "content")
        self._given = {"single_word": None, "lstrip": None, "rstrip": None, "normalized": None, "special": False}
        for k, v in kwargs.items():
            if k in self._given:
                self._given[k] = flag(v)
            else:
                ignored(k)

    @staticmethod
    def _of(content, *values):
        t = AddedToken(content)
        t._given = dict(zip(t._given, values))
        return t

    def _all(self):
        g = self._given
        return self._content, bool(g["single_word"]), bool(g["lstrip"]), bool(g["rstrip"]), not g["special"] if g["normalized"] is None else g["normalized"], g["special"]

    def __getstate__(self):
        return dict(zip(("content", "single_word", "lstrip", "rstrip", "normalized", "special"), self._all()))

    def __setstate__(self, state):
        self.__init__()
        for k, v in is_a(state, dict).items():
            if k == "content":
                self._content = text(v)
            elif k in self._given:
                self._given[k] = flag(v)

    @property
    def content(self):
        return self._content

    @content.setter
    def content(self, content):
        self._content = text(content, "content")

    @property
    def single_word(self):
        return self._all()[1]

    @property
    def lstrip(self):
        return self._all()[2]

    @property
    def rstrip(self):
        return self._all()[3]

    @property
    def normalized(self):
        return self._all()[4]

    @property
    def special(self):
        return self._given["special"]

    @special.setter
    def special(self, special):
        self._given["special"] = flag(special, "special")

    def __str__(self):
        return self._content

    def __repr__(self):
        content, single_word, lstrip, rstrip, normalized, special = self._all()
        return f'AddedToken("{content}", rstrip={rstrip}, lstrip={lstrip}, single_word={single_word}, normalized={normalized}, special={special})'

    def __eq__(self, other):
        return self._all() == other._all() if isinstance(other, AddedToken) else NotImplemented

    def __lt__(self, other):
        return False if isinstance(other, AddedToken) else NotImplemented

    __le__ = __gt__ = __ge__ = __lt__

    def __hash__(self):
        return hash(self._content)


TEXT = "TextInputSequence must be str"
WORDS = "PreTokenizedInputSequence must be Union[List[str], Tuple[str]]"


def _one(x, split, error=None):
    """What to encode as the native half takes it: a text, or a list of texts."""
    if not split:
        if not isinstance(x, str) or not _tok.utf8(x):
            raise TypeError(error or TEXT)
        return x
    if type(x).__module__ == "numpy" and hasattr(x, "tolist"):
        if x.dtype != object:
            raise NotImplementedError("Viper's tokenizers takes a list of texts, not an array of them: use its tolist()")
        x = x.tolist()
    if not isinstance(x, (list, tuple)) or not all(isinstance(s, str) and _tok.utf8(s) for s in x):
        raise TypeError(error or WORDS)
    return list(x)


def _input(x, split):
    """An item of a batch: a text, a list of texts, or a tuple of two of them."""
    if type(x) is str and not split:
        return _one(x, False)
    try:
        return _one(x, split)
    except TypeError:
        pass
    if not isinstance(x, str) and hasattr(type(x), "__len__") and hasattr(type(x), "__getitem__") and not isinstance(x, dict) and len(x) == 2:
        return _one(x[0], split), _one(x[1], split)
    raise TypeError("PreTokenizedEncodeInput must be Union[PreTokenizedInputSequence, Tuple[PreTokenizedInputSequence, PreTokenizedInputSequence]]" if split else
                    "TextEncodeInput must be Union[TextInputSequence, Tuple[InputSequence, InputSequence]]")


def _owned(x, split):
    """The same for the functions that give an awaitable, which are a little stricter."""
    if split:
        error = "PreTokenizedInputSequence must be List[str] | Tuple[str] | np.ndarray[U] | np.ndarray[object[str]]"
        if isinstance(x, (list, tuple)) and len(x) == 2:
            return _one(x[0], True, error), _one(x[1], True, error)
        return _one(x, True, error)
    if isinstance(x, (list, tuple)) and len(x) == 2 and (isinstance(x, tuple) or isinstance(x[0], str) and isinstance(x[1], str)):
        return text(x[0]), text(x[1])
    return text(x)


def _later(f):
    """What f() gives, as a future of the running asyncio loop: the work is done at once."""
    import asyncio
    future = asyncio.get_running_loop().create_future()
    try:
        future.set_result(f())
    except Exception as e:
        future.set_exception(e)
    return future


def _numbers(x, name="ids"):
    return x if type(x) in (list, tuple) and all(type(n) is int and 0 <= n < 1 << 32 for n in x) else ids(x, name)


STRATEGIES = ("longest_first", "only_first", "only_second")


def _part(number, module, base, name):
    def get(self):
        return wrap(base, module.KINDS, _tok.tok_part(self._c, number))

    def put(self, value):
        _tok.tok_put(self._c, number, None if value is None else is_a(value, base, name)._c)
    return property(get, put)


class Tokenizer:
    def __init__(self, model):
        self._c = _tok.tok(is_a(model, models.Model, "model")._c)

    @staticmethod
    def _of(c):
        t = Tokenizer.__new__(Tokenizer)
        t._c = c
        return t

    def __getstate__(self):
        try:
            return _tok.tok_text(self._c, 0).encode()
        except Exception as e:
            raise Exception(f"Error while attempting to pickle Tokenizer: {e}") from None

    def __setstate__(self, state):
        self._c = _tok.tok_load(is_a(state, bytes), "Error while attempting to unpickle Tokenizer: ", Exception)

    @staticmethod
    def from_str(json):
        return Tokenizer._of(_tok.tok_load(text(json, "json"), "", Exception))

    @staticmethod
    def from_file(path):
        return Tokenizer._of(_tok.tok_load(_tok.read(text(path, "path")), "", Exception))

    @staticmethod
    def from_buffer(buffer):
        return Tokenizer._of(_tok.tok_load(is_a(buffer, bytes, "buffer"), "Cannot instantiate Tokenizer from buffer: ", ValueError))

    @staticmethod
    def from_pretrained(identifier, revision="main", token=None):
        text(identifier, "identifier")
        text(revision, "revision")
        more = {} if text_or_none(token, "token") is None else {"token": token}
        import huggingface_hub
        return Tokenizer.from_file(huggingface_hub.hf_hub_download(repo_id=identifier, filename="tokenizer.json", revision=revision, **more))

    def to_str(self, pretty=False):
        return _tok.tok_text(self._c, int(flag(pretty, "pretty")))

    def save(self, path, pretty=True):
        text(path, "path")
        _tok.write(path, self.to_str(pretty))

    def __repr__(self):
        return _tok.tok_text(self._c, 2)

    def __str__(self):
        return _tok.tok_text(self._c, 3)

    def num_special_tokens_to_add(self, is_pair):
        flag(is_pair, "is_pair")
        c = _tok.tok_part(self._c, 2)
        return 0 if c is None else _tok.added(c, is_pair)

    def get_vocab(self, with_added_tokens=True):
        return _tok.tok_vocab(self._c, flag(with_added_tokens, "with_added_tokens"))

    def get_added_tokens_decoder(self):
        return {t[0]: AddedToken._of(*t[1:]) for t in _tok.tok_added(self._c)}

    def get_vocab_size(self, with_added_tokens=True):
        return _tok.tok_size(self._c, flag(with_added_tokens, "with_added_tokens"))

    def enable_truncation(self, max_length, **kwargs):
        size(max_length, "max_length")
        stride, strategy, left = 0, 0, False
        for k, v in kwargs.items():
            if k == "stride":
                stride = size(v)
            elif k == "strategy":
                if text(v) not in STRATEGIES:
                    raise ValueError(f"Unknown `strategy`: `{v}`. Use one of `longest_first`, `only_first`, or `only_second`")
                strategy = STRATEGIES.index(v)
            elif k == "direction":
                left = side(v, f"Unknown `direction`: `{v}`. Use one of `left` or `right`.")
            else:
                ignored(k)
        _tok.tok_cut(self._c, max_length, stride, strategy, left)

    def no_truncation(self):
        _tok.tok_cut(self._c, None)

    @property
    def truncation(self):
        return _tok.tok_cut(self._c)

    def enable_padding(self, **kwargs):
        left, multiple, pad_id, pad_type_id, pad_token, length = False, None, 0, 0, "[PAD]", None
        for k, v in kwargs.items():
            if k == "direction":
                left = side(v, f"Unknown `direction`: `{v}`. Use one of `left` or `right`")
            elif k == "pad_to_multiple_of":
                multiple = multiple if v is None else size(v)
            elif k == "pad_id":
                pad_id = integer(v, 32)
            elif k == "pad_type_id":
                pad_type_id = integer(v, 32)
            elif k == "pad_token":
                pad_token = text(v)
            elif k in ("length", "max_length"):
                if k == "max_length":
                    print("enable_padding(max_length=X) is deprecated, use enable_padding(length=X) instead", flush=True)
                length = size_or_none(v)
            else:
                ignored(k)
        _tok.tok_pad(self._c, left, multiple, pad_id, pad_type_id, pad_token, length)

    def no_padding(self):
        _tok.tok_pad(self._c, None)

    @property
    def padding(self):
        return _tok.tok_pad(self._c)

    def encode(self, sequence, pair=None, is_pretokenized=False, add_special_tokens=True):
        flag(is_pretokenized, "is_pretokenized")
        flag(add_special_tokens, "add_special_tokens")
        return Encoding._of(_tok.encode(self._c, _one(sequence, is_pretokenized), None if pair is None else _one(pair, is_pretokenized), add_special_tokens, 1))

    def _batch(self, input, is_pretokenized, add_special_tokens, kind, each=_input):
        items = [each(x, is_pretokenized) for x in vec(input, lambda x, name: x, "input")]
        flag(is_pretokenized, "is_pretokenized")
        flag(add_special_tokens, "add_special_tokens")
        return lambda: [Encoding._of(c) for c in _tok.encode_batch(self._c, items, add_special_tokens, kind)]

    def encode_batch(self, input, is_pretokenized=False, add_special_tokens=True):
        return self._batch(input, is_pretokenized, add_special_tokens, 1)()

    def encode_batch_fast(self, input, is_pretokenized=False, add_special_tokens=True):
        return self._batch(input, is_pretokenized, add_special_tokens, 2)()

    def async_encode(self, sequence, pair=None, is_pretokenized=False, add_special_tokens=True):
        flag(is_pretokenized, "is_pretokenized")
        flag(add_special_tokens, "add_special_tokens")
        error = "PreTokenizedInputSequence must be List[str] | Tuple[str] | np.ndarray[U] | np.ndarray[object[str]]"
        a, b = (None if x is None and i else _one(x, True, error) if is_pretokenized else text(x) for i, x in enumerate((sequence, pair)))
        return _later(lambda: Encoding._of(_tok.encode(self._c, a, b, add_special_tokens, 0)))      # with places of bytes: so does the original

    def async_encode_batch(self, input, is_pretokenized=False, add_special_tokens=True):
        return _later(self._batch(input, is_pretokenized, add_special_tokens, 1, _owned))

    def async_encode_batch_fast(self, input, is_pretokenized=False, add_special_tokens=True):
        return _later(self._batch(input, is_pretokenized, add_special_tokens, 2, _owned))

    def decode(self, ids, skip_special_tokens=True):
        return _tok.tok_decode(self._c, _numbers(ids), flag(skip_special_tokens, "skip_special_tokens"))

    def decode_batch(self, sequences, skip_special_tokens=True):
        flag(skip_special_tokens, "skip_special_tokens")
        return [_tok.tok_decode(self._c, x, skip_special_tokens) for x in vec(sequences, _numbers, "sequences")]

    def async_decode_batch(self, sequences, skip_special_tokens=True):
        flag(skip_special_tokens, "skip_special_tokens")
        sequences = vec(sequences, _numbers, "sequences")
        return _later(lambda: self.decode_batch(sequences, skip_special_tokens))

    def token_to_id(self, token):
        return _tok.tok_id(self._c, text(token, "token"))

    def id_to_token(self, id):
        return _tok.tok_token(self._c, integer(id, 32, "id"))

    @property
    def encode_special_tokens(self):
        return _tok.tok_special(self._c, None)

    @encode_special_tokens.setter
    def encode_special_tokens(self, value):
        _tok.tok_special(self._c, flag(value, "value"))

    def _add(self, tokens, special):
        new = []
        for t in is_a(tokens, list, "tokens"):
            if isinstance(t, str) and _tok.utf8(t):
                t = AddedToken(t, special=special)
            elif not isinstance(t, AddedToken):
                raise TypeError("Input must be a List[Union[str, AddedToken]]")
            elif special:
                t.special = True
            new.append(t._all())
        return _tok.tok_add(self._c, new)

    def add_tokens(self, tokens):
        return self._add(tokens, False)

    def add_special_tokens(self, tokens):
        return self._add(tokens, True)

    def train(self, files, trainer=None):
        trainers.missing()

    def train_from_iterator(self, iterator, trainer=None, length=None):
        trainers.missing()

    def post_process(self, encoding, pair=None, add_special_tokens=True):
        is_a(encoding, Encoding, "encoding")
        return Encoding._of(_tok.tok_process(self._c, encoding._c, None if pair is None else is_a(pair, Encoding, "pair")._c, flag(add_special_tokens, "add_special_tokens")))

    @property
    def model(self):
        return models.model(_tok.tok_model(self._c, None))

    @model.setter
    def model(self, model):
        _tok.tok_model(self._c, is_a(model, models.Model, "model")._c)

    normalizer = _part(0, normalizers, normalizers.Normalizer, "normalizer")
    pre_tokenizer = _part(1, pre_tokenizers, pre_tokenizers.PreTokenizer, "pretok")
    post_processor = _part(2, processors, processors.PostProcessor, "processor")
    decoder = _part(3, decoders, decoders.Decoder, "decoder")


publish([AddedToken, Tokenizer], "tokenizers")

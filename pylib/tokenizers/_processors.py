"""tokenizers.processors, whose work is done in C++ (ext_tok.cpp)."""
import _tok

from ._args import Part, couple, field, flag, flag_or_none, ids, is_a, items_of, publish, put_item, size, text, texts, u32, vec, wrap, wrong
from ._encoding import Encoding


class PostProcessor(Part):
    _family = 2
    _title = "PostProcessor"

    def num_special_tokens_to_add(self, is_pair):
        return _tok.added(self._c, flag(is_pair, "is_pair"))

    def process(self, encoding, pair=None, add_special_tokens=True):
        is_a(encoding, Encoding, "encoding")
        return Encoding._of(_tok.process(self._c, encoding._c, None if pair is None else is_a(pair, Encoding, "pair")._c, flag(add_special_tokens, "add_special_tokens")))


def _named(x, name):
    return couple(x, text, u32, name)


class BertProcessing(PostProcessor):
    _kind = "BertProcessing"
    sep = field("sep", _named)
    cls = field("cls", _named)

    def __init__(self, sep, cls_token):
        self._make(_named(sep, "sep"), _named(cls_token, "cls_token"))


class RobertaProcessing(PostProcessor):
    _kind = "RobertaProcessing"
    sep = field("sep", _named)
    cls = field("cls", _named)
    trim_offsets = field("trim_offsets", flag)
    add_prefix_space = field("add_prefix_space", flag)

    def __init__(self, sep, cls_token, trim_offsets=True, add_prefix_space=True):
        self._make(_named(sep, "sep"), _named(cls_token, "cls_token"), flag(trim_offsets, "trim_offsets"), flag(add_prefix_space, "add_prefix_space"))


class ByteLevel(PostProcessor):
    _kind = "ByteLevel"
    add_prefix_space = field("add_prefix_space", flag)
    trim_offsets = field("trim_offsets", flag)
    use_regex = field("use_regex", flag)

    def __init__(self, add_prefix_space=None, trim_offsets=None, use_regex=None, **_kwargs):
        self._make(flag_or_none(add_prefix_space, "add_prefix_space") is not False, flag_or_none(trim_offsets, "trim_offsets") is not False, flag_or_none(use_regex, "use_regex") is not False)


def _number(s):
    """A number below 2**32 as Rust reads it, or None."""
    d = s[1:] if s[:1] == "+" else s
    return int(d) if d and d.isascii() and d.isdigit() and int(d) < 1 << 32 else None


def _piece(s):
    """(it is a special token, its name or the sequence, type id)"""
    parts = s.split(":")
    kind = _number(parts[1]) if len(parts) == 2 else 0
    name = parts[0]
    if len(parts) < 3 and kind is not None:
        if name[:1] != "$":
            return True, name, kind
        if name[1:] in ("", "A", "a", "B", "b"):
            return False, name[1:].upper() or "A", kind
        n = _number(name[1:])
        if n is not None:
            return False, "A", kind if len(parts) == 2 else n
    raise ValueError(f'Cannot build Piece from string "{s}"')


def _template(x, name):
    if isinstance(x, str) and _tok.utf8(x):
        parts = x.split(" ")
    else:
        try:
            parts = texts(x)
        except Exception:
            raise wrong(TypeError("Expected Union[str, List[str]]"), name) from None
    try:
        return [_piece(p) for p in parts]
    except ValueError as e:
        raise wrong(e, name)


def _special(x, name):
    if isinstance(x, tuple) and len(x) == 2:
        for token, number in (x, x[::-1]):
            try:
                text(token)
                return token, [u32(number)], [token]
            except (TypeError, OverflowError, UnicodeEncodeError):
                pass
    if not isinstance(x, dict):
        raise wrong(TypeError("Expected Union[Tuple[str, int], Tuple[int, str], dict]"), name)
    for k in ("id", "ids", "tokens"):
        if k not in x:
            raise wrong(ValueError(f"`{k}` must be specified"), name)
    out = text(x["id"], name), ids(x["ids"], name), texts(x["tokens"], name)
    if len(out[1]) != len(out[2]):
        raise wrong(Exception("SpecialToken: ids and tokens must be of the same length"), name)
    return out


class TemplateProcessing(PostProcessor):
    _kind = "TemplateProcessing"
    single = field("single", _template)

    def __init__(self, single=None, pair=None, special_tokens=None):
        one = None if single is None else _template(single, "single")
        two = None if pair is None else _template(pair, "pair")
        special = [] if special_tokens is None else vec(special_tokens, _special, "special_tokens")
        if two is not None and not {"A", "B"} <= {name for token, name, _ in two if not token}:
            raise ValueError("Template for `pair` must use both sequences")
        known = {s[0] for s in special}
        missing = list(dict.fromkeys(name for token, name, _ in (one or []) + (two or []) if token and name not in known))
        if missing:
            raise ValueError(f"Missing SpecialToken(s) with id(s) `{', '.join(missing)}`")
        self._make([(False, "A", 0)] if one is None else one, [(False, "A", 0), (False, "B", 1)] if two is None else two, special)


class Sequence(PostProcessor):
    _kind = "Sequence"

    def __init__(self, processors):
        self._make(items_of(processors, PostProcessor, "processors_py"))

    def __getitem__(self, index):
        index = size(index, "index")
        if self._one:
            raise IndexError("This processor is not a Sequence, it does not support __getitem__")
        c = _tok.comp_item(self._c, index)
        if c is None:
            raise IndexError("Index not found")
        return wrap(PostProcessor, KINDS, c, True)

    def __setitem__(self, index, value):
        put_item(self, PostProcessor, index, value, "processor", "This processor is not a Sequence, it does not support __setitem__")


KINDS = {c._kind: c for c in (BertProcessing, RobertaProcessing, ByteLevel, TemplateProcessing, Sequence)}
publish([PostProcessor, *KINDS.values()], "tokenizers.processors")

"""What the classes of the compiled half share: the checks of their arguments, with the errors of the original."""
import collections.abc

import _tok


class PanicException(BaseException):
    """What the original raises when its Rust code stops."""


PanicException.__module__ = "pyo3_runtime"


def wrong(e, name):
    if name:
        e.add_note(f"while processing '{name}'")
    return e


def what(x):
    return "'None'" if x is None else f"'{type(x).__name__}' object"


def is_a(x, kind, name=None):
    if not isinstance(x, kind):
        raise wrong(TypeError(f"{what(x)} is not an instance of '{kind.__name__}'"), name)
    return x


def text(x, name=None):
    if not _tok.utf8(is_a(x, str, name)):
        try:
            x.encode()                              # raises the right error
        except UnicodeEncodeError as e:
            raise wrong(e, name)
    return x


def text_or_none(x, name=None):
    return None if x is None else text(x, name)


def flag(x, name=None):
    return is_a(x, bool, name)


def flag_or_none(x, name=None):
    return None if x is None else is_a(x, bool, name)


def integer(x, bits, name=None):
    if not hasattr(type(x), "__index__"):
        raise wrong(TypeError(f"'{type(x).__name__}' object cannot be interpreted as an integer"), name)
    n = x.__index__()
    if n < 0:
        raise wrong(OverflowError("can't convert negative int to unsigned"), name)
    if n >> 64:
        raise wrong(OverflowError("int too big to convert"), name)
    if n >> bits:
        raise wrong(OverflowError("number too large to fit in target type"), name)
    if n >> 63:
        raise wrong(NotImplementedError("Viper's tokenizers takes numbers below 2**63"), name)
    return n


def u32(x, name=None):
    return integer(x, 32, name)


def size(x, name=None):
    return integer(x, 64, name)


def size_or_none(x, name=None):
    return None if x is None else integer(x, 64, name)


def real(x, name=None):
    if not (hasattr(type(x), "__float__") or hasattr(type(x), "__index__")):
        raise wrong(TypeError(f"must be real number, not {type(x).__name__}"), name)
    return float(x)


def real_or_none(x, name=None):
    return None if x is None else real(x, name)


def char(x, name=None):
    if len(text(x, name)) != 1:
        raise wrong(ValueError("expected a string of length 1"), name)
    return x


def vec(x, item, name=None):
    if isinstance(x, str):
        raise wrong(TypeError("Can't extract `str` to `Vec`"), name)
    if not isinstance(x, (list, tuple, collections.abc.Sequence)):
        raise wrong(TypeError(f"{what(x)} is not an instance of 'Sequence'"), name)
    return [item(y, name) for y in x]


def texts(x, name=None):
    return vec(x, text, name)


def ids(x, name=None):
    return vec(x, u32, name)


def couple(x, first, second, name=None):
    if len(is_a(x, tuple, name)) != 2:
        raise wrong(ValueError(f"expected tuple of length 2, but got tuple of length {len(x)}"), name)
    return first(x[0], name), second(x[1], name)


def scheme(x, name=None):
    if text(x, name) not in ("first", "never", "always"):
        raise ValueError(f"{x} is an unknown variant, should be one of ['first', 'never', 'always']")
    return x


BEHAVIORS = {"removed": "Removed", "isolated": "Isolated", "merged_with_previous": "MergedWithPrevious", "merged_with_next": "MergedWithNext", "contiguous": "Contiguous"}


def behavior(x, name=None):
    if text(x, name) not in BEHAVIORS:
        raise wrong(ValueError("Wrong value for SplitDelimiterBehavior, expected one of: `removed, isolated, merged_with_previous, merged_with_next, contiguous`"), name)
    return BEHAVIORS[x]


def choice(x, choices, kind, name):
    if text(x, name) not in choices:
        raise wrong(ValueError(f"Wrong value for {kind}, expected one of `{', '.join(choices)}`"), name)
    return x


class Regex:
    def __init__(self, pattern):
        _tok.regex(text(pattern, "s"))
        self._pattern = pattern


Regex.__module__ = "tokenizers"


def pattern(x, name="pattern"):
    """(it is a regular expression, its text)"""
    if isinstance(x, Regex):
        return True, x._pattern
    if isinstance(x, str) and _tok.utf8(x):
        return False, x
    raise wrong(TypeError(f"failed to extract enum PyPattern ('str | tokenizers.Regex')\n- variant Str (str): TypeError: failed to extract field PyPattern::Str.0, caused by TypeError: {what(x)} is not an instance of 'str'\n"
                          f"- variant Regex (tokenizers.Regex): TypeError: failed to extract field PyPattern::Regex.0, caused by TypeError: {what(x)} is not an instance of 'Regex'"), name)


def ignored(key):
    print(f"Ignored unknown kwarg option {key}", flush=True)


def shown(e):
    """As the original shows an error of Python that goes through Rust."""
    return Exception(f"{type(e).__qualname__}: {e}")


class Part:
    """A normalizer, pre-tokenizer, post-processor or decoder: `_c` is the native one, which others may share."""
    _family = None                                   # its number, and its name in the errors
    _title = ""
    _one = False                                     # a sequence that is an item of another one, from a JSON

    def __init__(self):
        raise TypeError(f"cannot create '{type(self).__module__}.{type(self).__name__}' instances")

    def _make(self, *values):
        self._c = _tok.comp(self._family, type(self)._kind, values)

    def __getstate__(self):
        try:
            return _tok.comp_text(self._c, 0).encode()
        except Exception as e:
            raise Exception(f"Error while attempting to pickle {self._title}: {e}") from None

    def __setstate__(self, state):
        self._c = _tok.comp_load(self._family, is_a(state, bytes), f"Error while attempting to unpickle {self._title}: ")

    def __repr__(self):
        return _tok.comp_text(self._c, 2)

    def __str__(self):
        return _tok.comp_text(self._c, 3)


def wrap(base, kinds, c, one=False):
    """The Python object of a native part, None for None."""
    if c is None:
        return None
    cls = kinds.get(_tok.comp_name(c), base)
    self = cls.__new__(cls)
    self._c = c
    if one and _tok.comp_name(c) == "Sequence":
        self._one = True
    return self


def field(name, check, native=None):
    """A property that is a field of the native part."""
    native = native or name

    def get(self):
        return _tok.comp_get(self._c, native)

    def put(self, value):
        _tok.comp_set(self._c, native, check(value, name))
    return property(get, put)


def no_pattern(kind):
    def get(self):
        raise Exception("Cannot get pattern")

    def put(self, value):
        pattern(value, "_pattern")
        raise Exception(f"Cannot set pattern, please instantiate a new {kind} pattern instead")
    return property(get, put)


def items_of(parts, base, name):
    """The native parts for a new Sequence: those of a sequence are taken one by one."""
    out = []
    for p in is_a(parts, list, name):
        is_a(p, base)
        if _tok.comp_name(p._c) == "Sequence" and not p._one:
            out += [_tok.comp_item(p._c, i) for i in range(_tok.comp_len(p._c))]
        else:
            out.append(p._c)
    return out


def put_item(self, base, index, value, name, alone):
    index = size(index, "index")
    is_a(value, base)
    if _tok.comp_name(value._c) == "Sequence" and not value._one:
        raise Exception(f"{name} should not be a sequence")
    if self._one:
        raise Exception(alone)
    if not _tok.comp_put(self._c, index, value._c):
        raise IndexError("Index not found")


def publish(names, module):
    for cls in names:
        cls.__module__ = module

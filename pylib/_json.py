"""The accelerators of the json package, over the native module _accel."""
import _accel


def _fail(msg, doc, pos):
    from json.decoder import JSONDecodeError
    raise JSONDecodeError(msg, doc, pos)


def scanstring(string, end, strict=True, /): return _accel.json_string(string, end, strict, _fail)
def encode_basestring(string, /): return _accel.json_quote(string, False)
def encode_basestring_ascii(string, /): return _accel.json_quote(string, True)


class make_scanner:
    def __init__(self, context):
        self.strict, self.object_hook, self.object_pairs_hook = context.strict, context.object_hook, context.object_pairs_hook
        self.parse_float = None if context.parse_float is float else context.parse_float
        self.parse_int = None if context.parse_int is int else context.parse_int
        self.parse_constant = _constant(context.parse_constant)

    def __call__(self, string, idx):
        r = _accel.json_scan(string, idx, self.strict, self.object_hook, self.object_pairs_hook,
                             self.parse_float, self.parse_int, self.parse_constant, _fail)
        if isinstance(r, int):
            raise StopIteration(r)
        return r


def _constant(f):
    from json.decoder import _CONSTANTS
    return None if f == _CONSTANTS.__getitem__ else f


class make_encoder:
    def __init__(self, markers, default, encoder, indent, key_separator, item_separator, sort_keys, skipkeys, allow_nan):
        mode = 1 if encoder is encode_basestring_ascii else 2 if encoder is encode_basestring else 0
        self._args = markers, default, encoder, key_separator, item_separator, sort_keys, skipkeys, allow_nan, mode, indent

    def __call__(self, obj, _current_indent_level): return (_accel.json_write(obj, *self._args),)

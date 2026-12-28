"""Registers the East Asian encodings. The compiler adds this module to programs that name one of them."""
import _cjk
import _viper


def _lookup(name):
    import codecs
    return codecs.lookup_error(name)


def _add(key):
    name = _cjk.canonical(key)
    _viper.add_codec(key, name, lambda s, errors="strict": (_cjk.encode(key, name, s, errors, _lookup), len(s)),
                     lambda b, errors="strict": (_cjk.decode(key, name, b, errors, _lookup), len(b)))


for _k in _cjk.names:
    _add(_k)

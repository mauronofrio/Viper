"""The C library's locales. The runtime always works in the "C" one: numbers and dates follow another one only through this module."""
import _viper
import sys

if sys.platform == "win32":
    LC_ALL, LC_COLLATE, LC_CTYPE, LC_MONETARY, LC_NUMERIC, LC_TIME = 0, 1, 2, 3, 4, 5
else:
    LC_CTYPE, LC_NUMERIC, LC_TIME, LC_COLLATE, LC_MONETARY, LC_MESSAGES, LC_ALL = 0, 1, 2, 3, 4, 5, 6
CHAR_MAX = 127


class Error(Exception):
    __module__ = "locale"


def setlocale(category, locale=None, /):
    r = _viper.locale_set(category, locale)
    if r is None:
        raise Error("unsupported locale setting")
    return r


def localeconv(): return _viper.locale_conv()
def strcoll(a, b, /): return _viper.locale_coll(a, b)
def strxfrm(s, /): return _viper.locale_xfrm(s)
def getencoding(): return _viper.locale_encoding()
if sys.platform == "win32":
    def _getdefaultlocale(): return _viper.locale_default(), getencoding()

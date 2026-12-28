# The standard module compiles plural rules with exec(): message catalogs (.mo files) are found but not read.
import errno
import os

_default_localedir = "locale"
_current_domain = "messages"


class NullTranslations:
    def __init__(self, fp=None):
        self._info = {}
        self._charset = None
        self._fallback = None
        if fp is not None:
            self._parse(fp)

    def _parse(self, fp):
        pass

    def add_fallback(self, fallback):
        if self._fallback:
            self._fallback.add_fallback(fallback)
        else:
            self._fallback = fallback

    def gettext(self, message):
        return self._fallback.gettext(message) if self._fallback else message

    def ngettext(self, msgid1, msgid2, n):
        if self._fallback:
            return self._fallback.ngettext(msgid1, msgid2, n)
        return msgid1 if n == 1 else msgid2

    def pgettext(self, context, message):
        return self._fallback.pgettext(context, message) if self._fallback else message

    def npgettext(self, context, msgid1, msgid2, n):
        if self._fallback:
            return self._fallback.npgettext(context, msgid1, msgid2, n)
        return msgid1 if n == 1 else msgid2

    def info(self): return self._info
    def charset(self): return self._charset


class GNUTranslations(NullTranslations):
    def _parse(self, fp):
        raise NotImplementedError("gettext catalogs (.mo files) are not supported by Viper")


def find(domain, localedir=None, languages=None, all=False):
    if languages is None:
        languages = []
        for v in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
            if os.environ.get(v):
                languages = os.environ[v].split(":")
                break
    found = []
    for lang in languages:
        if lang == "C":
            break
        base = lang.split("@")[0].split(".")[0]
        for x in dict.fromkeys([lang, base, base.split("_")[0]]):
            f = os.path.join(localedir or _default_localedir, x, "LC_MESSAGES", domain + ".mo")
            if os.path.exists(f):
                if not all:
                    return f
                found.append(f)
    return found if all else None


def translation(domain, localedir=None, languages=None, class_=None, fallback=False):
    files = find(domain, localedir, languages, all=True)
    if not files:
        if fallback:
            return NullTranslations()
        raise FileNotFoundError(errno.ENOENT, "No translation file found for domain", domain)
    result = None
    for name in files:
        with open(name, "rb") as fp:
            t = (class_ or GNUTranslations)(fp)
        if result is None:
            result = t
        else:
            result.add_fallback(t)
    return result


def textdomain(domain=None):
    global _current_domain
    if domain is not None:
        _current_domain = domain
    return _current_domain


def bindtextdomain(domain, localedir=None): return localedir or _default_localedir
def gettext(message): return message
def dgettext(domain, message): return message
def ngettext(msgid1, msgid2, n): return msgid1 if n == 1 else msgid2
def dngettext(domain, msgid1, msgid2, n): return msgid1 if n == 1 else msgid2
def pgettext(context, message): return message
def npgettext(context, msgid1, msgid2, n): return msgid1 if n == 1 else msgid2

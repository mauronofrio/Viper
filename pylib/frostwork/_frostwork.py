"""The compiled half of frostwork 0.2 (Copyright (c) Zyte, Apache-2.0 license: see LICENSE), made for Viper: the encodings of
documents, their base URL and their refresh, which is what scrapy and w3lib ask of it. Extraction by selectors is not here."""
import codecs as _codecs
import encodings as _encodings
from html.entities import html5 as _ENTITIES

import _whatwg_url as _url

_LABELS = {
    "UTF-8": "unicode-1-1-utf-8 unicode11utf8 unicode20utf8 utf-8 utf8 x-unicode20utf8",
    "IBM866": "866 cp866 csibm866 ibm866",
    "ISO-8859-2": "csisolatin2 iso-8859-2 iso-ir-101 iso8859-2 iso88592 iso_8859-2 iso_8859-2:1987 l2 latin2",
    "ISO-8859-3": "csisolatin3 iso-8859-3 iso-ir-109 iso8859-3 iso88593 iso_8859-3 iso_8859-3:1988 l3 latin3",
    "ISO-8859-4": "csisolatin4 iso-8859-4 iso-ir-110 iso8859-4 iso88594 iso_8859-4 iso_8859-4:1988 l4 latin4",
    "ISO-8859-5": "csisolatincyrillic cyrillic iso-8859-5 iso-ir-144 iso8859-5 iso88595 iso_8859-5 iso_8859-5:1988",
    "ISO-8859-6": "arabic asmo-708 csiso88596e csiso88596i csisolatinarabic ecma-114 iso-8859-6 iso-8859-6-e iso-8859-6-i iso-ir-127 iso8859-6 iso88596 iso_8859-6 iso_8859-6:1987",
    "ISO-8859-7": "csisolatingreek ecma-118 elot_928 greek greek8 iso-8859-7 iso-ir-126 iso8859-7 iso88597 iso_8859-7 iso_8859-7:1987 sun_eu_greek",
    "ISO-8859-8": "csiso88598e csisolatinhebrew hebrew iso-8859-8 iso-8859-8-e iso-ir-138 iso8859-8 iso88598 iso_8859-8 iso_8859-8:1988 visual",
    "ISO-8859-8-I": "csiso88598i iso-8859-8-i logical",
    "ISO-8859-10": "csisolatin6 iso-8859-10 iso-ir-157 iso8859-10 iso885910 l6 latin6",
    "ISO-8859-13": "iso-8859-13 iso8859-13 iso885913",
    "ISO-8859-14": "iso-8859-14 iso8859-14 iso885914",
    "ISO-8859-15": "csisolatin9 iso-8859-15 iso8859-15 iso885915 iso_8859-15 l9",
    "ISO-8859-16": "iso-8859-16",
    "KOI8-R": "cskoi8r koi koi8 koi8-r koi8_r",
    "KOI8-U": "koi8-ru koi8-u",
    "macintosh": "csmacintosh mac macintosh x-mac-roman",
    "windows-874": "dos-874 iso-8859-11 iso8859-11 iso885911 tis-620 windows-874",
    "windows-1250": "cp1250 windows-1250 x-cp1250",
    "windows-1251": "cp1251 windows-1251 x-cp1251",
    "windows-1252": "ansi_x3.4-1968 ascii cp1252 cp819 csisolatin1 ibm819 iso-8859-1 iso-ir-100 iso8859-1 iso88591 iso_8859-1 iso_8859-1:1987 l1 latin1 us-ascii windows-1252 x-cp1252",
    "windows-1253": "cp1253 windows-1253 x-cp1253",
    "windows-1254": "cp1254 csisolatin5 iso-8859-9 iso-ir-148 iso8859-9 iso88599 iso_8859-9 iso_8859-9:1989 l5 latin5 windows-1254 x-cp1254",
    "windows-1255": "cp1255 windows-1255 x-cp1255",
    "windows-1256": "cp1256 windows-1256 x-cp1256",
    "windows-1257": "cp1257 windows-1257 x-cp1257",
    "windows-1258": "cp1258 windows-1258 x-cp1258",
    "x-mac-cyrillic": "x-mac-cyrillic x-mac-ukrainian",
    "GBK": "chinese csgb2312 csiso58gb231280 gb2312 gb_2312 gb_2312-80 gbk iso-ir-58 x-gbk",
    "gb18030": "gb18030",
    "Big5": "big5 big5-hkscs cn-big5 csbig5 x-x-big5",
    "EUC-JP": "cseucpkdfmtjapanese euc-jp x-euc-jp",
    "ISO-2022-JP": "csiso2022jp iso-2022-jp",
    "Shift_JIS": "csshiftjis ms932 ms_kanji shift-jis shift_jis sjis windows-31j x-sjis",
    "EUC-KR": "cseuckr csksc56011987 euc-kr iso-ir-149 korean ks_c_5601-1987 ks_c_5601-1989 ksc5601 ksc_5601 windows-949",
    "replacement": "csiso2022kr hz-gb-2312 iso-2022-cn iso-2022-cn-ext iso-2022-kr replacement",
    "UTF-16BE": "unicodefffe utf-16be",
    "UTF-16LE": "csunicode iso-10646-ucs-2 ucs-2 unicode unicodefeff utf-16 utf-16le",
    "x-user-defined": "x-user-defined",
}
_NAMES = {x: k for k, v in _LABELS.items() for x in v.split()}
_PYTHON = {"cp932": "shift_jis", "iso2022_jp": "iso-2022-jp", "euc_jp": "euc-jp", "big5hkscs": "big5", "cp950": "big5", "cp949": "euc-kr", "euc_kr": "euc-kr", "cp874": "windows-874", "iso8859-16": "iso-8859-16",
           "mac-roman": "macintosh", "mac-cyrillic": "x-mac-cyrillic", "utf-16-le": "utf-16le", "utf-16-be": "utf-16be", "hz": "hz-gb-2312", "iso2022_kr": "iso-2022-kr"}
_BLANKS = b" \t\n\r\x0c"
_LETTERS = frozenset(b"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ")


def _known(label):
    if not isinstance(label, str):
        raise TypeError(f"argument 'label': '{type(label).__name__}' object is not an instance of 'str'")
    label = label.strip(" \t\n\r\x0c")
    return _NAMES.get(label.lower()) if label.isascii() else None


def resolve_label(label):
    name = _known(label)
    if name is not None:
        return name
    try:
        name = _codecs.lookup(label).name
    except Exception:
        try:
            name = {"x_user_defined": "x-user-defined", "replacement": "replacement"}.get(_encodings.normalize_encoding(label.lower()))
        except Exception:
            name = None
        return name
    return _known(_PYTHON.get(name, name))


# ---- decoding

def _table(text):
    return {bytes.fromhex(k): "".join([chr(int(x, 16)) for x in v.split("+")]) for k, _, v in [x.partition("=") for x in text.split()]}


# where the tables of the Encoding Standard are not those of Python
_GB = _table("a3a0=3000 a6d9=fe10 a6da=fe12 a6db=fe11 a6dc=fe13 a6dd=fe14 a6de=fe15 a6df=fe16 a6ec=fe17 a6ed=fe18 a6f3=fe19 a8bc=1e3f fe59=9fb4 fe61=9fb5 fe66=9fb6 fe67=9fb7 fe6d=9fb8 fe7e=9fb9 fe90=9fba fea0=9fbb")
_BIG5 = _table("877a=3875 877b=21d53 877c=2369e 877d=26021 877e=3eec 87a1=258de 87a2=3af5 87a3=7afc 87a4=9f97 87a5=24161 87a6=2890d 87a7=231ea 87a8=20a8a 87a9=2325e 87aa=430a 87ab=8484 87ac=9f96 87ad=942f 87ae=4930 87af=8613 87b0=5896 87b1=974a "
    "87b2=9218 87b3=79d0 87b4=7a32 87b5=6660 87b6=6a29 87b7=889d 87b8=744c 87b9=7bc5 87ba=6782 87bb=7a2c 87bc=524f 87bd=9046 87be=34e6 87bf=73c4 87c0=25db9 87c1=74c6 87c2=9fc7 87c3=57b3 87c4=492f 87c5=544c 87c6=4131 87c7=2368e "
    "87c8=5818 87c9=7a72 87ca=27b65 87cb=8b8f 87cc=46ae 87cd=26e88 87ce=4181 87cf=25d99 87d0=7bae 87d1=224bc 87d2=9fc8 87d3=224c1 87d4=224c9 87d5=224cc 87d6=9fc9 87d7=8504 87d8=235bb 87d9=40b4 87da=9fca 87db=44e1 87dc=2adff 87dd=62c1 "
    "87de=706e 87df=9fcb 8e69=7bb8 8e6f=7c06 8e7e=7cce 8eab=7dd2 8eb4=7e1d 8ecd=8005 8ed0=8028 8f57=83c1 8f69=84a8 8f6e=840f 8fcb=89a6 8fcc=89a9 8ffe=8d77 906d=90fd 907a=92b9 90dc=975c 90f1=97ff 91bf=9f16 9244=8503 92af=5159 92b0=515b "
    "92b1=515d 92b2=515e 92c8=936e 92d1=7479 9447=6d67 94ca=799b 95d9=9097 9644=975d 96ed=701e 96fc=5b28 9b76=7201 9b78=77d7 9b7b=7e87 9bc6=99d6 9bde=91d4 9bec=60de 9bf6=6fb6 9c42=8f36 9c53=4fbb 9c62=71df 9c68=9104 9c6b=9df0 9c77=83cf "
    "9cbc=5c10 9cbd=79e3 9cd0=5a67 9d57=8f0b 9d5a=7b51 9dc4=62d0 9ea9=6062 9eef=75f9 9efd=6c4a 9f60=9b2e 9f66=9f17 9fcb=50ed 9fd8=5f0c a063=880f a077=62ce a0d5=7468 a0df=7162 a0e4=7250 a145=2027 a14e=fe51 a1c2=af a1e3=ff5e a1f2=2295 "
    "a1f3=2299 a241=2215 a242=fe68 a244=ffe5 a246=ffe0 a247=ffe1 a3c0=2400 a3c1=2401 a3c2=2402 a3c3=2403 a3c4=2404 a3c5=2405 a3c6=2406 a3c7=2407 a3c8=2408 a3c9=2409 a3ca=240a a3cb=240b a3cc=240c a3cd=240d a3ce=240e a3cf=240f a3d0=2410 "
    "a3d1=2411 a3d2=2412 a3d3=2413 a3d4=2414 a3d5=2415 a3d6=2416 a3d7=2417 a3d8=2418 a3d9=2419 a3da=241a a3db=241b a3dc=241c a3dd=241d a3de=241e a3df=241f a3e0=2421 a3e1=20ac c6cf=5ef4 c6d3=65e0 c6d5=7676 c6d7=96b6 c6de=3003 c6df=4edd "
    "fa5f=5029 fa66=507d fabd=5305 fac5=5344 fad5=537f fb48=5605 fbb8=5a77 fbf3=5e75 fbf9=5ed0 fc4f=5f58 fc6c=60a4 fcb9=6490 fce2=6674 fcf1=675e fdb7=6c9c fdb8=6e1d fdbb=6e2f fdf1=716e fe52=732a fe6f=745c feaa=74e9 fedd=7809")
_SUSPECT = {"gb18030": frozenset("\ue5e5\ue7c7" + "".join([k.decode("gb18030") for k in _GB])), "Big5": frozenset('\u2022\uff64\u203e\u223c\u2641\u2609\uff0f\uff3c\xa5\xa2\xa3'), "EUC-KR": frozenset(), "Shift_JIS": frozenset("\xa0\uf8f0\uf8f1\uf8f2\uf8f3"), "EUC-JP": frozenset("~\xa2\xa3\xa5\xac\u2016\u203e\u2212\u301c\\")}
_CODECS = {"gb18030": "gb18030", "Big5": "big5hkscs", "EUC-KR": "cp949", "Shift_JIS": "cp932", "EUC-JP": "euc_jp"}
_SINGLE = {"IBM866": "cp866", "ISO-8859-8-I": "iso8859-8", "KOI8-R": "koi8-r", "KOI8-U": "koi8-u", "macintosh": "mac-roman", "x-mac-cyrillic": "mac-cyrillic"}
_tables = {}


def _single(name):
    t = _tables.get(name)
    if t is None:
        if name == "x-user-defined":
            t = "".join(map(chr, range(128))) + "".join(map(chr, range(0xF780, 0xF800)))
        else:
            codec = _SINGLE.get(name) or ("cp" + name[8:] if name[:8] == "windows-" else "iso8859-" + name[9:])
            t = list(bytes(range(256)).decode(codec, "replace"))
            if name[:8] == "windows-":
                for i in range(0x80, 0xA0):
                    if t[i] == "\ufffd":
                        t[i] = chr(i)
            if name == "KOI8-U":
                t[0xAE], t[0xBE] = "\u045e", "\u040e"
            elif name == "windows-1255":
                t[0xCA] = "\u05ba"
            t = "".join(t)
        _tables[name] = t
    return t


def _pair(name, a, b):
    """The character of two bytes, or None."""
    s = bytes((a, b))
    if name == "gb18030":
        if s in _GB:
            return _GB[s]
    elif name == "Big5":
        if s in _BIG5:
            return _BIG5[s]
    elif name == "EUC-JP":                # the same table as Shift_JIS, in another order
        if a == 0x8E:
            return chr(0xFF61 - 0xA1 + b) if 0xA1 <= b <= 0xDF else None
        if not (0xA1 <= a <= 0xFE and 0xA1 <= b <= 0xFE):
            return None
        n = (a - 0xA1) * 94 + b - 0xA1
        a, b = n // 188, n % 188
        s = bytes((a + (0x81 if a < 31 else 0xC1), b + (0x40 if b < 63 else 0x41)))
        name = "Shift_JIS"
    try:
        return s.decode(_CODECS[name])
    except UnicodeDecodeError:
        return None


def _wide(body, name):
    if name == "GBK":
        name = "gb18030"
    try:
        text = body.decode(_CODECS[name])
        if text.isascii() and name != "EUC-JP" or _SUSPECT[name].isdisjoint(text):
            return text
    except UnicodeDecodeError:
        pass
    r = []
    i, n = 0, len(body)
    last = 0xFC if name == "Shift_JIS" else 0xFE
    while i < n:
        a = body[i]
        i += 1
        if a < 0x80:
            r.append(chr(a))
            continue
        if a == 0x80 and name in ("gb18030", "Shift_JIS"):
            r.append("\u20ac" if name == "gb18030" else "\x80")
            continue
        if name == "Shift_JIS" and 0xA1 <= a <= 0xDF:
            r.append(chr(0xFF61 - 0xA1 + a))
            continue
        if not (0x81 <= a <= last) or name == "Shift_JIS" and a == 0xA0 or name == "EUC-JP" and a < 0xA1 and a not in (0x8E, 0x8F):
            r.append("\ufffd")
            continue
        if i == n:
            r.append("\ufffd")
            break
        b = body[i]
        if name == "gb18030" and 0x30 <= b <= 0x39:
            if i + 1 == n or not 0x81 <= body[i + 1] <= 0xFE:
                if i + 1 == n:
                    i = n
                r.append("\ufffd")
                continue
            if i + 2 == n or not 0x30 <= body[i + 2] <= 0x39:
                if i + 2 == n:
                    i = n
                r.append("\ufffd")
                continue
            s = body[i - 1:i + 3]
            i += 3
            try:
                r.append("\ue7c7" if s == b"\x81\x35\xf4\x37" else s.decode("gb18030"))
            except UnicodeDecodeError:
                r.append("\ufffd")
            continue
        if name == "EUC-JP" and a == 0x8F:
            if 0xA1 <= b <= 0xFE:
                i += 1
                if i == n:
                    r.append("\ufffd")
                    break
                c = body[i]
                s = bytes((a, b, c))
                try:
                    x = "\uff5e" if s == b"\x8f\xa2\xb7" else s.decode("euc_jp") if 0xA1 <= c <= 0xFE else None
                except UnicodeDecodeError:
                    x = None
                if x is not None or c >= 0x80:
                    i += 1
                r.append("\ufffd" if x is None else x)
                continue
            x = None
        else:
            x = _pair(name, a, b)
        if x is not None or b >= 0x80:
            i += 1
        r.append("\ufffd" if x is None else x)
    return "".join(r)


def _iso2022(body):
    r = []
    mode = "B"
    i, n = 0, len(body)
    shown = False              # an escape sequence right after another is an error
    while i < n:
        a = body[i]
        if a == 0x1B:
            s = body[i + 1:i + 3]
            new = {b"(B": "B", b"(J": "J", b"(I": "I", b"$@": "$", b"$B": "$"}.get(s)
            if new is None:
                i += 1
                shown = False
                r.append("\ufffd")
                continue
            i += 3
            mode = new
            if shown:
                r.append("\ufffd")
            shown = True
            continue
        i += 1
        shown = False
        if mode == "$":
            if not 0x21 <= a <= 0x7E:
                r.append("\ufffd")
                continue
            if i == n:
                r.append("\ufffd")
                break
            b = body[i]
            if b == 0x1B:
                r.append("\ufffd")
                continue
            i += 1
            r.append(_pair("EUC-JP", a + 128, b + 128) or "\ufffd" if 0x21 <= b <= 0x7E else "\ufffd")
        elif mode == "I":
            r.append(chr(0xFF61 - 0x21 + a) if 0x21 <= a <= 0x5F else "\ufffd")
        elif a >= 0x80 or a in (0x0E, 0x0F):
            r.append("\ufffd")
        else:
            r.append("\xa5" if mode == "J" and a == 0x5C else "\u203e" if mode == "J" and a == 0x7E else chr(a))
    return "".join(r)


def _decoded(body, name):
    if name == "UTF-8":
        return body.decode("utf-8", "replace")
    if name == "UTF-16LE" or name == "UTF-16BE":
        return body.decode("utf-16-le" if name == "UTF-16LE" else "utf-16-be", "replace")
    if name == "replacement":
        return "\ufffd" if body else ""
    if name == "ISO-2022-JP":
        return _iso2022(body)
    if name in _CODECS or name == "GBK":
        return _wide(body, name)
    return _codecs.charmap_decode(body, "strict", _single(name))[0]


def decode(body, label):
    name = _known(label)
    if name is None:
        raise LookupError(f"unknown encoding: {label}")
    return _decoded(body, name)


# ---- the encoding of a document

def bom_encoding(body):
    if body[:3] == b"\xef\xbb\xbf":
        return "UTF-8", 3
    s = body[:2]
    if s == b"\xff\xfe":
        return "UTF-16LE", 2
    if s == b"\xfe\xff":
        return "UTF-16BE", 2
    s = body[:4]
    if s == b"<\0?\0":
        return "UTF-16LE", 0
    if s == b"\0<\0?":
        return "UTF-16BE", 0
    return None


def _prescan_attributes(b, i):
    """(attributes, where the tag ends)"""
    r = []
    n = len(b)
    while True:
        while i < n and (b[i] in _BLANKS or b[i] == 47):
            i += 1
        if i >= n or b[i] == 62:
            return r, min(i + 1, n)
        start = i
        while i < n and b[i] not in _BLANKS and b[i] not in b"=>/":
            i += 1
        name = b[start:i]
        while i < n and b[i] in _BLANKS:
            i += 1
        value = b""
        if i < n and b[i] == 61:
            i += 1
            while i < n and b[i] in _BLANKS:
                i += 1
            if i < n and b[i] in b"\"'":
                end = b.find(b[i:i + 1], i + 1)
                if end < 0:
                    end = n
                value = b[i + 1:end]
                i = min(end + 1, n)
            else:
                start = i
                while i < n and b[i] not in _BLANKS and b[i] != 62:
                    i += 1
                value = b[start:i]
        if name:
            r.append((name.decode("utf-8", "replace"), value.decode("utf-8", "replace")))


def _declared(label):
    name = _known(label.strip())
    return {"UTF-16LE": "UTF-8", "UTF-16BE": "UTF-8", "x-user-defined": "windows-1252"}.get(name, name)


def _lower(s):
    """Only the ASCII letters."""
    return s.lower() if s.isascii() else s.encode("utf-8").lower().decode("utf-8")


def _get(attributes, name):
    return next((v for k, v in attributes if _lower(k) == name), None)


def _charset_of(content):
    i = _lower(content).find("charset")
    if i < 0:
        return None
    s = content[i + 7:].lstrip()
    if s[:1] != "=":
        return None
    s = s[1:].lstrip()
    for i, c in enumerate(s):
        if c in ";\"' \t\n\r\x0c":
            return s[:i]
    return s


_HEAD = frozenset((b"html", b"head", b"title", b"base", b"link", b"meta", b"style", b"script", b"noscript", b"template"))


def _tag_name(b, i):
    """Where the name that starts at i ends, or i if it is not one."""
    n = len(b)
    if i >= n or b[i] not in _LETTERS:
        return i
    while i < n and b[i] not in b" \t\n\r\x0c>/":
        i += 1
    return i


def _comment_end(b, p):
    i = p + 4
    if b[i:i + 1] == b">":
        return i + 1
    if b[i:i + 2] == b"->":
        return i + 2
    ends = [x + k for x, k in ((b.find(b"-->", i), 3), (b.find(b"--!>", i), 4)) if x >= 0]
    return min(ends) if ends else len(b)


def declared_encoding(body):
    if body[:5] == b"<?xml" and body[5:6] and body[5] in _BLANKS:
        i = body.find(b"?>")
        found = _get(_prescan_attributes(body if i < 0 else body[:i + 2], 5)[0], "encoding")
        if found is not None and (found := _declared(found)):
            return found
    i = 0
    limit = len(body)
    while (at := body.find(b"<", i)) >= 0 and at < limit:
        if body[at:at + 4] == b"<!--":
            i = _comment_end(body, at)
            continue
        closing = body[at + 1:at + 2] == b"/"
        start = at + 1 + closing
        end = _tag_name(body, start)
        if end == start:
            i = at + 1
            continue
        name = body[start:end].lower()
        if not closing and name in (b"script", b"style", b"title", b"textarea"):
            i = end
            while True:
                i = body.find(b"</", i)
                if i < 0 or i + 2 + len(name) > len(body):
                    return None
                if body[i + 2:i + 2 + len(name)].lower() == name:
                    i = body.find(b">", i) + 1
                    if not i:
                        return None
                    break
                i += 2
            continue
        if closing and name == b"head" or not closing and name not in _HEAD:
            limit = min(limit, max(1024, at))
        attributes, i = _prescan_attributes(body, end)
        if closing or name != b"meta":
            continue
        label = _get(attributes, "charset")
        if not label and _lower((_get(attributes, "http-equiv") or "").strip()) == "content-type":
            label = _charset_of(_get(attributes, "content") or "")
        if label and (found := _declared(label)):
            return found
    return None


def autodetect_encoding(body, *, url=None):
    try:
        body.decode("utf-8")
    except UnicodeDecodeError as e:
        if e.reason != "unexpected end of data":
            raise NotImplementedError("this document is not UTF-8 and does not say its encoding, and guessing it as frostwork does is not supported by Viper: "
                                      "give the encoding (a charset in Content-Type, a <meta charset>, or the argument 'encoding')") from None
    return "UTF-8"


def _detected(body, name, url):
    found = bom_encoding(body)
    return found[0] if found else name or declared_encoding(body) or autodetect_encoding(body, url=url)


def _document(html, encoding):
    """(its bytes, the encoding asked for)"""
    name = None if encoding is None else resolve_label(encoding)
    if isinstance(html, bytes):
        return html, name
    if not isinstance(html, str):
        raise TypeError("frostwork: html must be bytes (preferred - the engine tokenizes raw bytes) or str (already-decoded text, e.g. a browser snapshot), "
                        f"got {type(html).__name__}. For a bytearray/memoryview use the frostwork.extract wrapper, which converts them.")
    if name not in (None, "UTF-8"):
        raise ValueError(f"frostwork: html is already-decoded str (tokenized as UTF-8), but encoding={chr(34)}{encoding}{chr(34)} resolves to {name}, which would decode those bytes wrongly "
                         "\u2014 pass the original bytes with the label, or drop the label.")
    return html.encode("utf-8"), "UTF-8"


def detect_encoding(html, encoding=None, *, url=None):
    return _detected(*_document(html, encoding), url)


# ---- base URL and refresh: a scan of the tags, with the open elements that libxml2 would have

_CLASSES = {x: k for k, v in {
    "A": "a", "ABBR": "abbr acronym bdo br cite code dfn em iframe img kbd map q samp strong sub sup var", "ADDRESS": "address", "BIG": "big s small strike tt", "BLOCK": "blockquote body div frameset hr xmp", "BI": "b i",
    "CAPTION": "caption", "CENTER": "center", "COL": "col", "COLGROUP": "colgroup", "DD": "dd", "DIR": "dir", "DL": "dl", "DT": "dt", "FIELDSET": "fieldset", "FONT": "font", "FORM": "form", "H": "h1 h2 h3 h4 h5 h6",
    "HEAD": "head", "LEGEND": "legend", "LI": "li", "LISTING": "listing", "MENU": "menu", "OL": "ol", "OPTGROUP": "optgroup", "OPTION": "option", "P": "p", "PRE": "pre", "SPAN": "span", "TABLE": "table", "TBODY": "tbody",
    "TD": "td th", "TFOOT": "tfoot", "THEAD": "thead", "TITLE": "title", "TR": "tr", "U": "u", "UL": "ul"}.items() for x in v.encode().split()}
_CLOSES = {k: frozenset(v.split()) for k, v in {      # a start tag of this class closes these at the top
    "A": "A HEAD", "ABBR": "HEAD", "ADDRESS": "HEAD P UL", "BIG": "HEAD", "BLOCK": "HEAD P", "BI": "HEAD", "CAPTION": "P", "CENTER": "BI FONT HEAD P", "COL": "CAPTION P", "COLGROUP": "CAPTION COLGROUP P",
    "DD": "ADDRESS DIR DT HEAD LISTING MENU P PRE", "DIR": "HEAD P", "DL": "ADDRESS DIR DT HEAD LISTING MENU P PRE", "DT": "ADDRESS DD DIR HEAD LISTING MENU P PRE", "FIELDSET": "A H HEAD LEGEND LISTING P PRE",
    "FONT": "HEAD", "FORM": "ADDRESS DIR DL FORM H HEAD LISTING MENU OL P PRE UL", "H": "HEAD P", "HEAD": "P", "LI": "ADDRESS DL H HEAD LI LISTING P PRE", "LISTING": "HEAD P", "MENU": "HEAD P UL", "OL": "HEAD P",
    "OPTGROUP": "OPTION", "OPTION": "OPTION", "P": "BIG BI H HEAD P U", "PRE": "HEAD P UL", "SPAN": "HEAD", "TABLE": "A H HEAD LISTING P PRE", "TBODY": "CAPTION COLGROUP P TBODY TD TFOOT THEAD TR",
    "TD": "A BI FONT P SPAN TD U", "TFOOT": "CAPTION COLGROUP P TBODY TD THEAD TR", "THEAD": "CAPTION COLGROUP", "TITLE": "P", "TR": "CAPTION COLGROUP P TD TR", "U": "HEAD", "UL": "ADDRESS DIR HEAD LISTING MENU P PRE"}.items()}
_VOID = frozenset(b"area base basefont bgsound br col embed frame hr img input isindex keygen link meta param source track wbr".split())
_RAW = frozenset(b"iframe noembed noframes script style xmp textarea title plaintext".split())
_RANK = {b"body": 6, b"table": 5, b"tbody": 4, b"tfoot": 4, b"thead": 4, b"tr": 3, b"td": 2, b"th": 2, b"div": 1}
_IN_HEAD = frozenset(b"base link meta script style title".split())
_IN_FRAMESET = frozenset(b"body frame frameset head html noframes".split())
_FRAME = (b"html", b"head", b"body")
_BREAKOUT = frozenset(b"b big blockquote body br center code dd div dl dt em embed h1 h2 h3 h4 h5 h6 head hr i img li listing menu meta nobr ol p pre ruby s small span strong strike sub sup table tt u ul var".split())


def _attributes(b, i):
    """(attributes, where the tag ends, whether it does, whether with />)"""
    r = []
    n = len(b)
    while True:
        while i < n and b[i] in _BLANKS:
            i += 1
        if i >= n:
            return r, i, False, False
        c = b[i]
        if c == 62:
            return r, i + 1, True, False
        if c == 47:
            if b[i + 1:i + 2] == b">":
                return r, i + 2, True, True
            i += 1
            continue
        start = i
        i += 1
        if c == 61 or c not in b" \t\n\r\x0c=>/":
            while i < n and b[i] not in b" \t\n\r\x0c=>/":
                i += 1
        name = b[start:i]
        j = i
        while j < n and b[j] in _BLANKS:
            j += 1
        value = None
        if j < n and b[j] == 61:
            j += 1
            while j < n and b[j] in _BLANKS:
                j += 1
            if j < n and b[j] in b"\"'":
                end = b.find(b[j:j + 1], j + 1)
                if end < 0:
                    end = n
                value = b[j + 1:end]
                i = min(end + 1, n)
            else:
                i = j
                while i < n and b[i] not in _BLANKS and b[i] != 62:
                    i += 1
                value = b[j:i]
        r.append((name.lower(), value))


def _tag_at(b, p, start, name):
    """Where the name ends, if start and the name are at p."""
    q = p + len(start) + len(name)
    if b[p:q].lower() == start + name and (q >= len(b) or b[q] in b" \t\n\r\x0c>/"):
        return q
    return 0


def _raw_end(b, i, name):
    """(where the text of this element ends, where its end tag does)"""
    n = len(b)
    if name == b"plaintext":
        return n, n
    if name != b"script":
        while (i := b.find(b"<", i)) >= 0:
            if q := _tag_at(b, i, b"</", name):
                return i, _attributes(b, q)[1]
            i += 1
        return n, n
    state = 0                  # 1: after <!--, 2: in a <script> there
    while i < n:
        at = b.find(b"<", i)
        if state:
            x = b.find(b"-->", i)
            if x >= 0 and (at < 0 or x < at):
                state = 0
                i = x + 3
                continue
        if at < 0:
            break
        i = at
        if not state and b[i:i + 4] == b"<!--":
            state = 1
            i += 4
            continue
        if q := _tag_at(b, i, b"</", name):
            if state < 2:
                return i, _attributes(b, q)[1]
            state = 1
            i = q
            continue
        if state == 1 and (q := _tag_at(b, i, b"<", name)):
            state = 2
            i = q
            continue
        i += 1
    return n, n


_C1 = "\u20ac\x81\u201a\u0192\u201e\u2026\u2020\u2021\u02c6\u2030\u0160\u2039\u0152\x8d\u017d\x8f\x90\u2018\u2019\u201c\u201d\u2022\u2013\u2014\u02dc\u2122\u0161\u203a\u0153\x9d\u017e\u0178"


def _unescaped(s):
    """A value of an attribute with its entities read."""
    parts = s.split("&")
    r = [parts[0]]
    for x in parts[1:]:
        if x[:1] == "#":
            hexa = x[1:2] in ("x", "X")
            i = start = 2 if hexa else 1
            digits = "0123456789abcdefABCDEF" if hexa else "0123456789"
            while i < len(x) and x[i] in digits:
                i += 1
            if i == start:
                r.append("&" + x)
                continue
            n = int(x[start:i], 16 if hexa else 10)
            r.append("\ufffd" if not n or 0xD800 <= n <= 0xDFFF or n > 0x10FFFF else _C1[n - 128] if 128 <= n < 160 else chr(n))
            r.append(x[i + (x[i:i + 1] == ";"):])
            continue
        i = 0
        while i < len(x) and x[i] < "\x80" and x[i].isalnum():
            i += 1
        if x[i:i + 1] == ";" and (c := _ENTITIES.get(x[:i + 1])):
            r.append(c)
            r.append(x[i + 1:])
            continue
        for k in range(min(i, 6), 0, -1):
            if c := _ENTITIES.get(x[:k]):
                if k < len(x) and (x[k] == "=" or x[k] < "\x80" and x[k].isalnum()):
                    k = 0
                else:
                    r.append(c)
                    r.append(x[k:])
                break
        else:
            k = 0
        if not k:
            r.append("&" + x)
    return "".join(r).replace("\0", "")


def _parsed(text, base, encode=None):
    """An URL as a browser reads it, or None."""
    try:
        return _url.Parser(text, False, False, base, encode).parse()
    except _url.ParseError:
        return None


def _refresh(s):
    """(seconds, URL or None) of the content of a refresh, or None."""
    blanks = " \t\n\r\x0c"
    s = s.lstrip(blanks)
    i = 0
    while i < len(s) and "0" <= s[i] <= "9":
        i += 1
    if not i and s[:1] != ".":
        return None
    delay = min(int(s[:i][:400] or "0"), (1 << 64) - 1)
    s = s[i:].lstrip("0123456789.")
    if not s:
        return delay, None
    if s[0] not in ";, \t\n\r\x0c":
        return None
    s = s.lstrip(blanks)
    if s[:1] in (";", ","):
        s = s[1:]
    s = s.lstrip(blanks)
    if not s:
        return delay, None
    if s[0] in "uU":
        rest = s[3:].lstrip(blanks)
        if s[:3].lower() != "url" or rest[:1] != "=":
            return delay, s
        s = rest[1:].lstrip(blanks)
    if s[:1] in ("'", '"'):
        i = s.find(s[0], 1)
        s = s[1:] if i < 0 else s[1:i]
    return delay, s


class _Scan:
    """What browsers make of <base> and <meta http-equiv=refresh>."""

    def __init__(self, body, name, url, document, meta_refresh, scripting):
        self.body, self.name, self.url, self.document, self.meta_refresh, self.scripting = body, name, url, document, meta_refresh, scripting
        self.base = self.refresh = None
        self.based = False                # the first <base href> has been seen
        self.stack = []                   # (name, class, where it starts)
        self.scopes = []                  # [depth, start, "svg", "math" or "html", whether something broke out of it]
        self.text_until = 0
        self.head_seen = self.body_seen = False
        self.ignored = 0

    def run(self):
        b = self.body
        n = len(b)
        i = text = 0
        while (p := b.find(b"<", i)) >= 0:
            c = b[p + 1:p + 2]
            if not c or c not in b"/!?" and c[0] not in _LETTERS:
                i = p + 1
                continue
            if p > text:
                self.text(b, text, p)
            if c == b"!" and b[p:p + 4] == b"<!--":
                i = _comment_end(b, p)
            elif c in b"!?" or c == b"/" and (p + 2 >= n or b[p + 2] not in _LETTERS):
                if p + 2 >= n and c == b"/":
                    break
                i = b.find(b">", p) + 1 or n
            else:
                start = p + 1 + (c == b"/")
                end = _tag_name(b, start)
                name = b[start:end].lower()
                attributes, i, ended, closed = _attributes(b, end)
                if c == b"/":
                    self.end(name)
                elif not ended:
                    return
                else:
                    self.start(name, attributes, closed, p, i)
                    if name in _RAW and not closed:
                        at, i = _raw_end(b, i, name)
                        if i > at:
                            self.end(name)
            text = i
            if self.based and not self.meta_refresh:
                return

    def is_open(self, name):
        return any(x[0] == name for x in self.stack)

    def redundant(self, name):
        if name == b"html":
            return bool(self.stack)
        return self.is_open(b"body") if name == b"body" else any(x[0] != b"html" for x in self.stack)

    def text(self, b, start, end):
        if self.body_seen:
            if self.stack and self.stack[-1][0] != b"head":
                return
        elif self.stack and self.stack[-1][0] != b"head" and any(x[0] != b"html" for x in self.stack):
            return
        while start < end and b[start] in _BLANKS:
            start += 1
        if start == end:
            return
        if not self.body_seen:
            self.ensure(b"body", False, start)
            self.start(b"body", (), False, start, start)
        elif self.stack:
            self.stack.pop()
        else:
            self.start(b"html", (), False, start, start)

    def ensure(self, name, frame, at):
        """Opens the <html>, <head> or <body> that the document does not write."""
        if not self.stack and name != b"html":
            self.start(b"html", (), False, at, at)
        if self.body_seen or frame or self.is_open(b"head") or name in _IN_FRAMESET:
            return
        if name in _IN_HEAD and not self.is_open(b"frameset"):
            if not self.head_seen:
                self.start(b"head", (), False, at, at)
        else:
            self.start(b"body", (), False, at, at)

    def start(self, name, attributes, closed, at, end):
        kind = _CLASSES.get(name)
        closes = _CLOSES.get(kind, ())
        frame = name in _FRAME
        self.ensure(name, frame, at)
        stack = self.stack
        if frame and self.redundant(name) and not (stack and stack[-1][1] in closes):
            self.ignored += 1
            if closed and stack:
                stack.pop()
            return
        popped = False
        while stack and stack[-1][1] in closes:
            popped |= stack.pop()[0] == b"head" and self.head_seen
        if popped and not frame and not self.body_seen and name not in _IN_HEAD and name not in _IN_FRAMESET:
            self.start(b"body", (), False, at, at)
        if frame:
            if self.redundant(name):
                self.ignored += 1
                if closed and stack:
                    stack.pop()
                return
            if name == b"head":
                self.head_seen = True
            elif name == b"body":
                self.body_seen = True
        if not (self.based and not self.meta_refresh):
            if closed:
                self.self_closed(name, at, end)
            if (self.scopes or name in (b"svg", b"math", b"meta", b"base")) and at >= self.text_until:
                self.collect(name, attributes, at)
        if not closed and name not in _VOID:
            stack.append((name, kind, at))

    def end(self, name):
        if self.scopes and name in (b"p", b"br"):
            self.prune()
            if self.scope() in ("svg", "math"):
                self.break_out()
        if name in _FRAME and self.ignored:
            self.ignored -= 1
            return
        stack = self.stack
        rank = _RANK.get(name, 0) if name not in _FRAME else 9
        for k in range(len(stack) - 1, -1, -1):
            if stack[k][0] == name:
                del stack[k:]
                return
            if _RANK.get(stack[k][0], 0) > rank:
                return

    def prune(self):
        while self.scopes:
            depth, start = self.scopes[-1][:2]
            if depth < len(self.stack) and self.stack[depth][2] == start:
                break
            self.scopes.pop()

    def scope(self):
        return next((x[2] for x in reversed(self.scopes) if not x[3]), None)

    def break_out(self):
        for x in reversed(self.scopes):
            if not x[3]:
                if x[2] == "html":
                    break
                x[3] = True

    def unread(self):
        """In a <noscript> that is text."""
        return self.scripting and self.is_open(b"noscript")

    def self_closed(self, name, at, end):
        if at < self.text_until or self.unread() or name not in _RAW and not (self.scripting and name == b"noscript"):
            return
        self.prune()
        if self.scope() not in ("svg", "math"):
            self.text_until = _raw_end(self.body, end, name)[0]

    def value(self, attributes, name):
        for k, v in attributes:
            if k == name:
                return _unescaped(_decoded(v, self.name).replace("\r\n", "\n").replace("\r", "\n")) if v else ""
        return None

    def collect(self, name, attributes, at):
        again = bool(self.scopes)         # the original counts a second <base> too, if <svg> or <math> is open
        self.prune()
        scope = self.scope()
        if scope in ("svg", "math") and (name in _BREAKOUT or name == b"font" and any(k in (b"color", b"face", b"size") for k, _ in attributes)):
            self.break_out()
            scope = self.scope()
        new = None
        if name == b"svg" or name == b"math":
            new = name.decode()
        elif scope == "svg" and name in (b"foreignobject", b"desc", b"title") or scope == "math" and (name in (b"mi", b"mo", b"mn", b"ms", b"mtext") or name == b"annotation-xml" and _lower(self.value(attributes, b"encoding") or "") in ("text/html", "application/xhtml+xml")):
            new = "html"
        if new:
            self.scopes.append([len(self.stack), at, new, False])
        if name != b"base" and name != b"meta" or self.is_open(b"template") or self.unread() or name == b"base" and (self.based and not again or scope in ("svg", "math")):
            return
        if name == b"base":
            href = self.value(attributes, b"href")
            if href is not None:
                self.based = True
                codec = None
                if self.document not in ("UTF-8", "UTF-16LE", "UTF-16BE", "replacement"):
                    codec = self.encode
                u = _parsed(href, self.url, codec)
                self.base = None if u is None or u.scheme in ("javascript", "data") else u
            return
        if not self.meta_refresh or _lower(self.value(attributes, b"http-equiv") or "") != "refresh":
            return
        content = self.value(attributes, b"content")
        found = None if content is None else _refresh(content)
        if found is None:
            return
        delay, u = found
        if u is not None:
            u = _parsed(u, self.base or self.url)
            if u is None or u.scheme in ("javascript", "data"):
                return
        if self.refresh is None or delay <= self.refresh[0]:
            self.refresh = delay, u

    def encode(self, s):
        """The bytes of a query in the encoding of the document."""
        if self.document in _CODECS or self.document in ("GBK", "ISO-2022-JP"):
            raise NotImplementedError(f"a <base href> with a query that is not ASCII, in a document in {self.document}, is not supported by Viper")
        return _codecs.charmap_encode(s, "xmlcharrefreplace", _codecs.charmap_build(_single(self.document)))[0]


def _absolute(url):
    return _parsed(url, None)


def navigation(html, url, encoding=None, *, base_url=True, meta_refresh=True, scripting=True):
    body, name = _document(html, encoding)
    if not isinstance(url, str):
        raise TypeError(f"argument 'url': '{type(url).__name__}' object is not an instance of 'str'")
    document = name = _detected(body, name, None)
    if name in ("UTF-16LE", "UTF-16BE", "ISO-2022-JP", "replacement"):
        found = bom_encoding(body)
        text = _decoded(body[found[1]:] if found else body, name)
        body, name = text.encode("utf-8"), "UTF-8"
    body = body.strip(b" \t\n\x0b\x0c\r")
    if name == "UTF-8" and body[:3] == b"\xef\xbb\xbf":
        body = body[3:]
    if b"\0" in body:
        body = body.replace(b"\0", b"")
    u = _absolute(url)
    shown = url if u is None else u.text()
    low = body.lower()
    if b"<base" not in low and not (meta_refresh and b"http-equiv" in low):
        return shown if base_url else None, None
    scan = _Scan(body, name, u, document, meta_refresh, scripting)
    scan.run()
    refresh = scan.refresh
    return ((shown if scan.base is None else scan.base.text()) if base_url else None,
            None if refresh is None else (float(refresh[0]), shown if refresh[1] is None else refresh[1].text()))


# ---- selectors

def _lacking(*args, **more):
    raise NotImplementedError("frostwork: extracting with selectors is not supported by Viper; parsel and lxml are")


extract = extract_grouped = audit_schema = selector_terminals = selector_node_identity = Plan = _lacking

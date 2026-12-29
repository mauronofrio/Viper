"""The engine of re: patterns arrive as the words that re/_compiler.py makes of them, and runtime/rt_re.inc runs them."""
from operator import index as _index
from types import MappingProxyType

import _re

_host_constants_ = None
_BIG = 1 << 62


def getcodesize(): return CODESIZE
def ascii_iscased(character, /): return 65 <= character <= 90 or 97 <= character <= 122
def ascii_tolower(character, /): return character + 32 if 65 <= character <= 90 else character
unicode_iscased, unicode_tolower = _re.cased, _re.lower


def _readonly(cls, names):
    def __setattr__(self, name, value):
        if name in names:
            raise AttributeError("readonly attribute" if name not in ("groupindex", "lastindex", "lastgroup", "regs") else f"attribute '{name}' of '{cls.__module__}.{cls.__name__}' objects is not writable")
        raise AttributeError(f"'{cls.__module__}.{cls.__name__}' object has no attribute '{name}' and no __dict__ for setting new attributes")
    cls.__setattr__ = __setattr__


class Match:
    __module__ = "re"

    def __new__(cls, *args, **kw): raise TypeError("cannot create 're.Match' instances")

    def _i(self, g):
        try:
            i = _index(g)
        except TypeError:
            i = self.re.groupindex.get(g, -1)
        if not 0 <= i <= self.re.groups:
            raise IndexError("no such group")
        return i

    def _get(self, g, default=None):
        a = self._s[2 * g]
        return default if a < 0 else _re.slice(self._t, a, self._s[2 * g + 1])

    def group(self, *args):
        if not args:
            return self._get(0)
        if len(args) == 1:
            return self._get(self._i(args[0]))
        return tuple([self._get(self._i(g)) for g in args])

    def __getitem__(self, key, /): return self._get(self._i(key))
    def groups(self, default=None): return tuple([self._get(i, default) for i in range(1, self.re.groups + 1)])
    def groupdict(self, default=None): return {k: self._get(i, default) for k, i in self.re.groupindex.items()}
    def start(self, group=0, /): return self._s[2 * self._i(group)]
    def end(self, group=0, /): return self._s[2 * self._i(group) + 1]

    def span(self, group=0, /):
        i = self._i(group)
        return self._s[2 * i], self._s[2 * i + 1]

    @property
    def lastindex(self): return self._s[-1] or None

    @property
    def lastgroup(self):
        i = self._s[-1]
        return self.re._names[i] if i else None

    @property
    def regs(self): return tuple([self.span(i) for i in range(self.re.groups + 1)])

    def expand(self, template): return _compiled(self.re, template)._expand(self)
    def __copy__(self): return self
    def __deepcopy__(self, memo, /): return self
    def __reduce_ex__(self, protocol): raise TypeError("cannot pickle 're.Match' object")
    def __repr__(self): return f"<re.Match object; span={self.span()!r}, match={repr(self.group())[:50]}>"
    def __class_getitem__(cls, item, /): return _alias(cls, item)


def _alias(cls, item):
    from types import GenericAlias
    return GenericAlias(cls, item)


class Template:
    """A replacement: texts and numbers of groups, in turn."""
    __module__ = "_sre"

    def __init__(self, pattern, parts):
        self._parts, self._bytes = [p for p in parts if type(p) is int or p], type(parts[0]) is bytes
        self._literal = parts[0] if len(parts) == 1 else None

    def _expand(self, m):
        if self._literal is not None:
            return self._literal
        out = [x for x in [m._get(p) if type(p) is int else p for p in self._parts] if x is not None]
        return (b"" if self._bytes else "").join(out)


def template(pattern, template, /):
    for i in template[1::2]:
        if i < 0:
            raise TypeError("invalid template")
    return Template(pattern, template)


def _compiled(pattern, repl):
    from re import _compile_template
    try:
        return _compile_template(pattern, repl)
    except TypeError:      # one that cannot be hashed, such as a bytearray
        if type(repl) in (str, bytes):
            raise
        if isinstance(repl, str):
            repl = str(repl)
        else:
            try:
                repl = bytes(memoryview(repl))
            except TypeError:
                repl = None
            if repl is None:
                raise
    return _compile_template(pattern, repl)


class SRE_Scanner:
    __module__ = "_sre"

    def __new__(cls, *args, **kw): raise TypeError("cannot create '_sre.SRE_Scanner' instances")

    def _next(self, mode):
        if self._at is None:
            return None
        m = self.pattern._run(self._string, self._at, self._end, mode | self._mode)
        if m is None:
            self._at = self._hold = None
            return None
        a, b = m.span()
        self._at, self._mode = b, 4 if a == b else 0       # after an empty match the next one must advance
        return m

    def match(self): return self._next(1)
    def search(self): return self._next(0)


class Pattern:
    __module__ = "re"

    def __new__(cls, *args, **kw): raise TypeError("cannot create 're.Pattern' instances")

    def _subject(self, s):
        if isinstance(s, str):
            if self._bytes:
                raise TypeError("cannot use a bytes pattern on a string-like object")
            return s
        if not isinstance(s, (bytes, bytearray)):
            try:
                s = bytes(memoryview(s))
            except TypeError:
                raise TypeError(f"expected string or bytes-like object, got '{type(s).__name__}'") from None
        if self._bytes is False:
            raise TypeError("cannot use a string pattern on a bytes-like object")
        return s

    def _run(self, s, pos, endpos, mode):
        t = self._subject(s)
        r = _re.run(self._p, t, pos, endpos, mode)
        if r is None:
            return None
        m = object.__new__(Match)
        n = len(t)
        m.__dict__.update(re=self, string=s, _t=t, _s=r, pos=max(0, min(_index(pos), n)), endpos=max(0, min(_index(endpos), n)))
        return m

    def search(self, string, pos=0, endpos=_BIG): return self._run(string, pos, endpos, 0)
    def match(self, string, pos=0, endpos=_BIG): return self._run(string, pos, endpos, 1)
    def fullmatch(self, string, pos=0, endpos=_BIG): return self._run(string, pos, endpos, 2)

    def scanner(self, string, pos=0, endpos=_BIG):
        t = self._subject(string)
        s = object.__new__(SRE_Scanner)
        s.pattern, s._string, s._mode, s._hold = self, string, 0, memoryview(string) if type(string) is bytearray else None
        s._at, s._end = max(0, min(_index(pos), len(t))), _index(endpos)
        return s

    def finditer(self, string, pos=0, endpos=_BIG):
        return _re.finditer(self, string, self._subject(string), memoryview(string) if type(string) is bytearray else None, _index(pos), _index(endpos))

    def findall(self, string, pos=0, endpos=_BIG): return _re.findall(self._p, self._subject(string), pos, endpos)
    def split(self, string, maxsplit=0): return _re.split(self._p, self._subject(string), maxsplit)

    def subn(self, repl, string, count=0):
        kind = str if self._bytes is False else bytes
        if type(repl) is str and kind is str and "\\" not in repl:
            return _re.sub(self._p, [repl] if repl else [], self._subject(string), count)
        if callable(repl):
            expand = repl
        else:
            t = repl
            if not isinstance(repl, (str, bytes, bytearray)):
                try:
                    t = bytes(memoryview(repl))
                except TypeError:
                    t = "\\"
            if ("\\" if isinstance(t, str) else b"\\") in t:
                t = _compiled(self, repl)
                if t._literal is None:
                    if t._bytes is (kind is bytes):
                        return _re.sub(self._p, t._parts, self._subject(string), count)
                    expand = t._expand
                else:
                    repl = t._literal
                    expand = lambda m: repl
            else:
                expand = lambda m: repl
            if type(repl) is kind:
                return _re.sub(self._p, [repl] if repl else [], self._subject(string), count)
        text = self._subject(string)
        out, last, n = [], 0, 0
        for m in self.finditer(string):
            if count and n >= count:
                break
            a, b = m.span()
            if last < a:
                out.append(_re.slice(text, last, a))
            x = expand(m)
            if x is not None:
                out.append(x)
            last = b
            n += 1
        if last < len(text):
            out.append(_re.slice(text, last, len(text)))
        return ("" if isinstance(text, str) else b"").join(out), n

    def sub(self, repl, string, count=0): return self.subn(repl, string, count)[0]

    def __eq__(self, o):
        return (type(self.pattern) is type(o.pattern) and (self.pattern, self.flags) == (o.pattern, o.flags)) if type(o) is Pattern else NotImplemented

    def __hash__(self): return hash((self.pattern, self.flags))
    def __copy__(self): return self
    def __deepcopy__(self, memo, /): return self
    def __class_getitem__(cls, item, /): return _alias(cls, item)

    def __repr__(self):
        flags = self.flags
        if self._bytes is False and flags & (4 | 32 | 256) == 32:
            flags &= ~32
        names = []
        for v, f in ((2, "IGNORECASE"), (4, "LOCALE"), (8, "MULTILINE"), (16, "DOTALL"), (32, "UNICODE"), (64, "VERBOSE"), (128, "DEBUG"), (256, "ASCII")):
            if flags & v:
                names.append("re." + f)
                flags &= ~v
        if flags:
            names.append(hex(flags))
        return f"re.compile({repr(self.pattern)[:200]}" + (", " + "|".join(names) if names else "") + ")"


_ready = False


def compile(pattern, flags, code, groups, groupindex, indexgroup):
    global _ready
    if not _ready:
        from re import _constants as c
        _re.words([str(x) for x in c.OPCODES], [str(x) for x in c.ATCODES], [str(x) for x in c.CHCODES])
        _ready = True
    p = object.__new__(Pattern)
    p.__dict__.update(pattern=pattern, _bytes=None if pattern is None else not isinstance(pattern, str), _p=_re.compile(code, groups), flags=int(flags), groups=groups,
                      groupindex=MappingProxyType(groupindex), _index=groupindex, _names=indexgroup)
    return p


_re.setup(Pattern, Match)
_readonly(Pattern, ("pattern", "flags", "groups", "groupindex"))
_readonly(Match, ("string", "re", "pos", "endpos", "lastindex", "lastgroup", "regs"))

"""What CPython's regex compiler asks of its engine: here patterns are compiled by runtime/rt_re.inc from their text."""
_host_constants_ = None


def getcodesize(): return CODESIZE
def ascii_iscased(character, /): return 65 <= character <= 90 or 97 <= character <= 122
def ascii_tolower(character, /): return character + 32 if 65 <= character <= 90 else character


def unicode_tolower(character, /):
    if character == 0x130:
        return 0x69
    s = chr(character).lower()
    return ord(s) if len(s) == 1 else character


def unicode_iscased(character, /):
    c = chr(character)
    return unicode_tolower(character) != character or c.upper() != c


def compile(pattern, flags, code, groups, groupindex, indexgroup):
    if pattern is None:
        raise NotImplementedError("compiling a parsed regular expression is not supported by Viper")
    import re
    return re.compile(pattern, flags & ~32 if isinstance(pattern, str) else flags)

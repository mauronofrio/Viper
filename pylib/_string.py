"""Reading of format strings, for string.Formatter."""


def formatter_parser(s, /):
    """Yields (literal text, field name, format spec, conversion)."""
    if not isinstance(s, str):
        raise TypeError(f"expected str, got {type(s).__name__}")
    return _parse(s)


def _parse(s):
    i, n, text = 0, len(s), []
    while i < n:
        c = s[i]
        if c not in "{}":
            j = i
            while j < n and s[j] not in "{}":
                j += 1
            text.append(s[i:j])
            i = j
            continue
        if i + 1 < n and s[i + 1] == c:
            yield "".join(text) + c, None, None, None
            text = []
            i += 2
            continue
        if c == "}":
            raise ValueError("Single '}' encountered in format string")
        if i + 1 >= n:
            raise ValueError("Single '{' encountered in format string")
        i += 1
        start = i
        square = False
        while i < n and (square or s[i] not in "{}:!"):
            square = s[i] == "[" or (square and s[i] != "]")
            i += 1
        if i >= n:
            raise ValueError("expected '}' before end of string")
        name, conversion, spec = s[start:i], None, ""
        if s[i] == "{":
            raise ValueError("unexpected '{' in field name")
        if s[i] == "!":
            if i + 1 >= n:
                raise ValueError("end of string while looking for conversion specifier")
            if i + 2 >= n:
                raise ValueError("unmatched '{' in format spec")
            conversion = s[i + 1]
            i += 2
            if s[i] not in ":}":
                raise ValueError("expected ':' after conversion specifier")
        if s[i] == ":":
            i += 1
            start, depth = i, 1
            while i < n:
                if s[i] == "{":
                    depth += 1
                elif s[i] == "}":
                    depth -= 1
                    if not depth:
                        break
                i += 1
            else:
                raise ValueError("unmatched '{' in format spec")
            spec = s[start:i]
        i += 1
        yield "".join(text), name, spec, conversion
        text = []
    if text:
        yield "".join(text), None, None, None


def formatter_field_name_split(s, /):
    """'a.b[c]' -> ('a', iterator of (is attribute, name))."""
    if not isinstance(s, str):
        raise TypeError(f"expected str, got {type(s).__name__}")
    i = 0
    while i < len(s) and s[i] not in ".[":
        i += 1
    first = s[:i]
    return int(first) if first.isdecimal() else first, _rest(s, i)


def _rest(s, i):
    n = len(s)
    while i < n:
        if s[i] == ".":
            j = i + 1
            while j < n and s[j] not in ".[":
                j += 1
            name = s[i + 1:j]
            if not name:
                raise ValueError("Empty attribute in format string")
            yield True, name
            i = j
        elif s[i] == "[":
            j = s.find("]", i)
            if j < 0:
                raise ValueError("Missing ']' in format string")
            name = s[i + 1:j]
            if not name:
                raise ValueError("Empty attribute in format string")
            yield False, int(name) if name.isdecimal() else name
            i = j + 1
        else:
            raise ValueError("Only '.' or '[' may follow ']' in format field specifier")

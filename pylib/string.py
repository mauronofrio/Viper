whitespace = " \t\n\r\v\f"
ascii_lowercase = "abcdefghijklmnopqrstuvwxyz"
ascii_uppercase = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
ascii_letters = ascii_lowercase + ascii_uppercase
digits = "0123456789"
hexdigits = digits + "abcdef" + "ABCDEF"
octdigits = "01234567"
punctuation = r"""!"#$%&'()*+,-./:;<=>?@[\]^_`{|}~"""
printable = digits + ascii_letters + punctuation + whitespace


def capwords(s, sep=None):
    return (sep or " ").join([w.capitalize() for w in s.split(sep)])


class Template:
    delimiter = "$"

    def __init__(self, template): self.template = template

    def _sub(self, mapping, safe):
        import re

        def convert(m):
            if m.group(1) is not None:
                return self.delimiter
            name = m.group(2) or m.group(3)
            if name is not None:
                if safe and name not in mapping:
                    return m.group()
                return str(mapping[name])
            if safe:
                return m.group()
            i = m.start()
            line = self.template[:i].count("\n") + 1
            col = i - self.template.rfind("\n", 0, i)
            raise ValueError(f"Invalid placeholder in string: line {line}, col {col}")
        d = re.escape(self.delimiter)
        idp = "[_a-zA-Z][_a-zA-Z0-9]*"
        return re.sub(d + "(?:(" + d + ")|(" + idp + ")|\\{(" + idp + ")\\}|)", convert, self.template)

    def substitute(self, mapping={}, /, **kws): return self._sub({**mapping, **kws}, False)
    def safe_substitute(self, mapping={}, /, **kws): return self._sub({**mapping, **kws}, True)


class Formatter:
    def format(self, format_string, /, *args, **kwargs): return format_string.format(*args, **kwargs)
    def vformat(self, format_string, args, kwargs): return format_string.format(*args, **kwargs)

import os
import re


def translate(pat):
    out, i, n = "", 0, len(pat)
    while i < n:
        c = pat[i]
        i += 1
        if c == "*":
            out += ".*"
        elif c == "?":
            out += "."
        elif c == "[":
            j = i
            if j < n and pat[j] == "!":
                j += 1
            if j < n and pat[j] == "]":
                j += 1
            while j < n and pat[j] != "]":
                j += 1
            if j >= n:
                out += "\\["
            else:
                s = pat[i:j].replace("\\", "\\\\")
                i = j + 1
                out += "[" + ("^" + s[1:] if s[0] == "!" else "\\" + s if s[0] in "^[" else s) + "]"
        else:
            out += re.escape(c)
    return "(?s:" + out + ")\\Z"


def fnmatchcase(name, pat):
    return re.match(translate(pat), name) is not None


def _norm(s):
    return s.lower().replace("/", "\\") if os.name == "nt" else s


def fnmatch(name, pat):
    return fnmatchcase(_norm(name), _norm(pat))


def filter(names, pat):
    return [n for n in names if fnmatch(n, pat)]

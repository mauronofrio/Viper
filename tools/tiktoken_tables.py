"""Writes runtime/tik_tables.inc: the classes of characters of the regular expressions of tiktoken, asked to the tiktoken that is installed.

They follow the Unicode version of its Rust library, which is not that of Python's unicodedata.
"""
from pathlib import Path

from tiktoken._tiktoken import CoreBPE

GROUPS = "Lu Ll Lt Lm Lo Mn Mc Me Nd Nl No Pc Pd Ps Pe Pi Pf Po Sm Sc Sk So Zs Zl Zp Cc Cf Co".split()
ALL = "".join(map(chr, (c for c in range(0x110000) if not 0xD800 <= c < 0xE000)))


def members(pattern):
    core = CoreBPE({bytes([i]): i for i in range(256)}, {}, pattern)
    return set(map(ord, core.decode_bytes(core.encode_ordinary(ALL)).decode()))


def spans(chars):
    out = []
    for c in sorted(chars):
        if out and out[-1][1] == c - 1:
            out[-1][1] = c
        else:
            out.append([c, c])
    return out


def main():
    of = [len(GROUPS)] * 0x110000                       # no group: Cn
    for i, g in enumerate(GROUPS):
        for c in members(r"\p{%s}" % g):
            of[c] = i
    runs = [(c, of[c]) for c in range(0x110000) if not c or of[c] != of[c - 1]]
    word = {c for c in range(0x110000) if of[c] < 10 or of[c] == GROUPS.index("Pc")}
    real = members(r"\w")
    assert not word - real, "\\w lacks some letters"
    lines = ["// Made by tools/tiktoken_tables.py: Unicode data, https://www.unicode.org/license.txt", f'const char* const GROUPS = "{" ".join(GROUPS)} Cn";',
             "const uint32_t RUNS[] = {"]                 # first character << 5 | group
    row = []
    for c, g in runs:
        row.append(hex(c << 5 | g))
        if len(row) == 24:
            lines.append(",".join(row) + ",")
            row = []
    lines += [",".join(row) + "};"]
    for name, chars in ("HAN", members(r"\p{Han}")), ("WORD_TOO", real - word):
        lines.append(f"const uint32_t {name}[] = {{" + ",".join(f"{hex(a)},{hex(b)}" for a, b in spans(chars)) + "};")
    path = Path(__file__).resolve().parent.parent / "runtime" / "tik_tables.inc"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(len(runs), "runs")


if __name__ == "__main__":
    main()

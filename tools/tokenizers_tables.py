"""Writes runtime/tok_tables.inc: the classes of characters that tokenizers 0.23 uses. Every library in it has its own version of Unicode.

python tools/tokenizers_tables.py SOURCES    SOURCES: a folder with the unpacked crates onig_sys, regex-syntax, unicode_categories, unicode-segmentation
and unicode-normalization-alignments, and with the sources of tokenizers. What comes from the standard library of Rust is asked to the tokenizers that is installed.
"""
import re
import sys
from pathlib import Path

from tokenizers import NormalizedString, pre_tokenizers

GROUPS = "Lu Ll Lt Lm Lo Mn Mc Me Nd Nl No Pc Pd Ps Pe Pi Pf Po Sm Sc Sk So Zs Zl Zp Cc Cf Co Cs Cn".split()
MORE = {"L": "Lu Ll Lt Lm Lo", "LC": "Lu Ll Lt", "M": "Mn Mc Me", "N": "Nd Nl No", "P": "Pc Pd Ps Pe Pi Pf Po", "S": "Sm Sc Sk So", "Z": "Zs Zl Zp", "C": "Cc Cf Co Cs Cn", "Any": " ".join(GROUPS)}
TABLES = "Alpha Blank Cntrl Graph Lower Print PosixPunct Space Upper XDigit Word Alnum ASCII Emoji Extended_Pictographic".split()
LAST, TOP = 0x10FFFF, 0x110000
ALL = [c for c in range(TOP) if not 0xD800 <= c < 0xE000]


def char(text):                                         # a char of Rust, without its quotes
    if text.startswith("\\u"):
        return int(text[3:-1], 16)
    return ord(text[1:] if len(text) == 2 and text[0] == "\\" else text)


CHAR = r"'(\\u\{[0-9a-fA-F]+\}|\\?[^'\\]|\\\\)'"


def chars(text):
    return [char(x) for x in re.findall(CHAR, text)]


def spans(members):
    out = []
    for c in sorted(members):
        if out and out[-1][1] == c - 1:
            out[-1][1] = c
        else:
            out.append([c, c])
    return out


def const(text, name):                                  # the body of a constant of Rust
    at = text.index(name)
    return text[text.index("[", text.index("=", at)) + 1:text.index("];", at)]


class Out:
    def __init__(self):
        self.lines = ["// Made by tools/tokenizers_tables.py: Unicode data, https://www.unicode.org/license.txt"]

    def numbers(self, name, values, kind="uint32_t"):
        self.lines.append(f"const {kind} {name}[] = {{")
        for i in range(0, len(values), 24):
            self.lines.append(",".join(hex(v) for v in values[i:i + 24]) + ("," if i + 24 < len(values) else "};"))

    def runs(self, name, of, bits):                     # first character << bits | value
        self.numbers(name, [c << bits | of[c] for c in range(TOP) if not c or of[c] != of[c - 1]])


def onig(path, script_names, out):
    text = path.read_text(encoding="utf-8")
    alias = dict(re.findall(r"#define CR_(\w+) CR_(\w+)", text))
    table = {}
    for name, body in re.findall(r"CR_(\w+)\[\] = \{([^}]*)\}", text):
        n = [int(x, 0) for x in re.findall(r"0x[0-9a-fA-F]+|\d+", body)]
        table[name] = list(zip(n[1::2], n[2::2]))
        assert len(table[name]) == n[0], name
    order = [x for x in re.findall(r"CR_(\w+)", text[text.index("CodeRanges[] = {"):].split("}", 1)[0])]
    of = [None] * TOP
    for i, g in enumerate(GROUPS):
        for a, b in table[alias.get(g, g)]:
            for c in range(a, b + 1):
                assert of[c] is None
                of[c] = i
    assert None not in of
    out.lines.append(f'const char* const GROUPS = "{" ".join(GROUPS)}";')
    out.runs("RUNS", of, 5)
    scripts, script = [], [0] * TOP
    for name in order:
        if name.replace("_", "").lower() in script_names and name != "Unknown":
            scripts.append(name)
            for a, b in table[alias.get(name, name)]:
                for c in range(a, b + 1):
                    assert not script[c], name
                    script[c] = len(scripts)
    print(len(scripts), "scripts")
    out.runs("SCRIPTS", script, 8)
    for name in TABLES:
        out.numbers("CR_" + name, [x for p in table[alias.get(name, name)] for x in p])
    out.lines.append("struct Range { const uint32_t* at; size_t n; }; const Range PLAIN[] = {" + ", ".join(f"{{CR_{n}, std::size(CR_{n})}}" for n in TABLES) + "};")
    pool = dict(re.findall(r'unicode_prop_name_pool_str(\d+)\[sizeof\("([^"]+)"\)\]', text))
    props = []
    for at, index in re.findall(r"\{pool_offset\((\d+)\),\s*(\d+)\}", text):
        name = order[int(index)]
        if name in GROUPS:
            props.append((pool[at], name))
        elif name in MORE:
            props.append((pool[at], MORE[name]))
        elif name in scripts:
            props.append((pool[at], f"#{scripts.index(name) + 1}"))
        elif name in TABLES:
            props.append((pool[at], f"@{TABLES.index(name)}"))
        elif name == "Digit":
            props.append((pool[at], "Nd"))
        elif name == "White_Space":
            props.append((pool[at], f"@{TABLES.index('Space')}"))
    print(len(props), "names of properties")
    assert {"l", "han", "punct", "word", "digit", "space"} <= {p[0] for p in props}
    out.lines.append("// the names after \\p: groups, #script or @table\nconst char* const PROPS[][2] = {" + ", ".join(f'{{"{a}", "{b}"}}' for a, b in sorted(props)) + "};")


def case(out, name, lower):                             # first, last, step, difference; characters that become more than one on their own
    change = {}
    for c in ALL:
        n = NormalizedString(chr(c))
        n.lowercase() if lower else n.uppercase()
        if n.normalized != chr(c):
            change[c] = [ord(x) for x in n.normalized]
    runs, many = [], []
    for c, to in change.items():
        if len(to) > 1:
            many += [c, *to, *[0] * (3 - len(to))]
        elif runs and runs[-1][3] == to[0] - c and c - runs[-1][1] in (1, 2) and (runs[-1][0] == runs[-1][1] or runs[-1][2] == c - runs[-1][1]):
            runs[-1][1:3] = c, c - runs[-1][1]
        else:
            runs.append([c, c, 1, to[0] - c])
    out.numbers(name, [x & 0xFFFFFFFF for r in runs for x in r])
    out.numbers(name + "_MANY", many)


def main():
    root = Path(sys.argv[1])

    def source(pattern):
        found = sorted(root.glob("**/" + pattern))
        assert found, pattern
        return found[-1]
    out = Out()
    scripts = {x.replace("_", "").lower() for x in re.findall(r'\("([A-Za-z_]+)", ', source("regex-syntax-*/src/unicode_tables/script.rs").read_text(encoding="utf-8"))}
    onig(source("onig_sys-*/oniguruma/src/unicode_property_data.c"), scripts, out)
    # \w of the crate regex
    word = chars(const(source("regex-syntax-*/src/unicode_tables/perl_word.rs").read_text(encoding="utf-8"), "PERL_WORD"))
    out.numbers("PERL_WORD", word)
    # unicode_categories: 1 punctuation, 2 Mn, 4 control, format or private use
    text, old = source("unicode_categories-*/src/tables.rs").read_text(encoding="utf-8"), [0] * TOP
    for name in re.findall(r"pub static (\w+)", text):
        bit = 1 if name.startswith("PUNCTUATION") else 2 if name == "MARK_NONSPACING" else 4 if name.startswith("OTHER") else 0
        for c in chars(const(text, name + " ")) if bit else ():
            old[c] |= bit
    for a, b in (0xE000, 0xF8FF), (0xF0000, 0xFFFFD), (0x100000, 0x10FFFD):
        for c in range(a, b + 1):
            old[c] |= 4
    out.runs("OLD", old, 3)
    # the numbers and the white space of Rust
    numeric, space = [pre_tokenizers.Digits(True), pre_tokenizers.WhitespaceSplit()], [0] * TOP
    for c in ALL:
        space[c] = (1 if len(numeric[0].pre_tokenize_str(f"a{chr(c)}a")) == 3 else 0) | (2 if len(numeric[1].pre_tokenize_str(f"a{chr(c)}a")) == 2 else 0)
    out.runs("RUST", space, 2)
    case(out, "LOWER", True)
    case(out, "UPPER", False)
    # unicode-segmentation: 32 InCB=Extend, 64 InCB=Linker, and the class
    text, cat = source("unicode-segmentation-*/src/tables.rs").read_text(encoding="utf-8"), [0] * TOP
    at = text.index("pub mod grapheme {")
    names = re.findall(r"GC_\w+", text[text.index("pub enum GraphemeCat", at):text.index("}", text.index("pub enum GraphemeCat", at))])
    assert names == "GC_Any GC_CR GC_Control GC_Extend GC_Extended_Pictographic GC_InCB_Consonant GC_L GC_LF GC_LV GC_LVT GC_Prepend GC_Regional_Indicator GC_SpacingMark GC_T GC_V GC_ZWJ".split()
    for a, b, g in re.findall(rf"\({CHAR},\s*{CHAR},\s*(GC_\w+)\)", text[at:text.index("pub mod word", at)]):
        for c in range(char(a), char(b) + 1):
            cat[c] = names.index(g)
    extend = chars(const(text, "const InCB_Extend_table"))
    for a, b in zip(extend[::2], extend[1::2]):
        for c in range(a, b + 1):
            cat[c] |= 32
    for c in chars(text[text.index("fn is_incb_linker"):].split("\n}", 1)[0]):
        cat[c] |= 64
    out.runs("GRAPHEME", cat, 7)
    # the scripts of the pre-tokenizer, numbered from 1; 0: Any
    text = source("pre_tokenizers/unicode_scripts/scripts.rs").read_text(encoding="utf-8")
    number, script = {"Any": 0}, [0] * TOP
    for a, b, n in re.findall(r"(0x[0-9A-Fa-f]+)(?:\.\.=(0x[0-9A-Fa-f]+))? => Script::(\w+)", text):
        number.setdefault(n, len(number))
        for c in range(int(a, 16), int(b or a, 16) + 1):
            script[c] = number[n]
    print(len(number) - 1, "scripts of the pre-tokenizer")
    out.lines.append(f"enum {{ SCRIPT_HAN = {number['Han']}, SCRIPT_HIRAGANA = {number['Hiragana']}, SCRIPT_KATAKANA = {number['Katakana']} }};")
    out.runs("TOK_SCRIPTS", script, 8)
    # unicode-normalization-alignments: marks, combining classes, decompositions (character, how many, them), compositions
    text = source("unicode-normalization-alignments-*/src/tables.rs").read_text(encoding="utf-8")
    mark = [0] * TOP
    for c in re.findall(r"0x[0-9a-fA-F]+", const(text, "COMBINING_MARK_KV")):
        mark[int(c, 16)] = 1
    for x in re.findall(r"0x[0-9a-fA-F]+", const(text, "CANONICAL_COMBINING_CLASS_KV")):
        mark[int(x, 16) >> 8] |= (int(x, 16) & 255) << 1
    out.runs("MARKS", mark, 9)
    for name in "CANONICAL", "COMPATIBILITY":
        rows = {int(c, 16): chars(t) for c, t in re.findall(r"\((0x[0-9a-fA-F]+), &\[([^\]]*)\]\)", text[text.index(f"{name}_DECOMPOSED_KV"):].split("\n];", 1)[0])}
        print(len(rows), name)
        out.numbers(name, [x for c, t in sorted(rows.items()) for x in (c, len(t), *t)])
    pairs = [(int(k, 16) >> 16, int(k, 16) & 0xFFFF, char(c)) for k, c in re.findall(rf"\((0x[0-9a-fA-F]+), {CHAR}\)", const(text, "COMPOSITION_TABLE_KV"))]
    astral = text[text.index("fn composition_table_astral"):].split("\n}", 1)[0]
    pairs += [tuple(chars(row)) for row in re.findall(r"\('[^\n]*=>[^\n]*", astral)]
    assert all(len(p) == 3 for p in pairs)
    print(len(pairs), "compositions")
    out.numbers("COMPOSED", [x for p in sorted(pairs) for x in p])
    path = Path(__file__).resolve().parent.parent / "runtime" / "tok_tables.inc"
    path.write_text("\n".join(out.lines) + "\n", encoding="utf-8", newline="\n")
    print(path.stat().st_size, "bytes")


if __name__ == "__main__":
    main()

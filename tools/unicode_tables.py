"""Writes runtime/rt_unicode.inc from the Unicode tables of the Python that runs it: python tools/unicode_tables.py"""
import _sre
from pathlib import Path

ALPHA, DIGIT, DECIMAL, NUMERIC, UPPER, LOWER, TITLE, START, CONTINUE, CASED, IGNORABLE, SPECIAL = (1 << i for i in range(12))
SHIFT = 7


def record(n):
    c = chr(n)
    flags = (ALPHA * c.isalpha() | DIGIT * c.isdigit() | DECIMAL * c.isdecimal() | NUMERIC * c.isnumeric() | UPPER * c.isupper() | LOWER * c.islower()
             | TITLE * (c.istitle() and not c.isupper()) | START * c.isidentifier() | CONTINUE * ("a" + c).isidentifier())
    alone = (c + "\u03a3").lower().endswith("\u03c2")                # how the final sigma is chosen tells what is ignored
    flags |= CASED * (c + "a").title().endswith("a") | IGNORABLE * (not alone and ("A" + c + "\u03a3").lower().endswith("\u03c2"))
    full = c.upper(), c.title(), c.lower(), c.casefold()
    special = any(len(s) > 1 for s in full)
    if special:
        flags |= SPECIAL
    low = _sre.unicode_tolower(n) - n
    up, title, _, fold = (ord(s) - n if len(s) == 1 else 0 for s in full)
    return (flags, int(c) if c.isdecimal() else -1, up, title, low, fold), full if special else None


def text(s):
    return '"' + "".join(f"\\{b:03o}" for b in s.encode()) + '"'


def main():
    records, pages, index, blocks, special = {}, {}, [], [], []
    for start in range(0, 0x110000, 1 << SHIFT):
        block = []
        for n in range(start, start + (1 << SHIFT)):
            r, full = record(n) if not 0xD800 <= n < 0xE000 else ((0, -1, 0, 0, 0, 0), None)
            if full:
                special.append((n, full))
            block.append(records.setdefault(r, len(records)))
        block = tuple(block)
        if block not in pages:
            pages[block] = len(pages)
            blocks += block
        index.append(pages[block])
    assert len(records) < 65536 and len(pages) < 65536
    lines = ["// Made by tools/unicode_tables.py: properties and case of every character.",
             "struct UniRec { uint16_t flags; int8_t decimal; int32_t up, title, low, fold; };",
             "struct UniFull { uint32_t c; const char *up, *title, *low, *fold; };",
             f"static const UniRec uni_recs[] = {{{', '.join('{' + ', '.join(map(str, r)) + '}' for r in records)}}};",
             f"static const UniFull uni_full[] = {{{', '.join('{' + str(n) + ', ' + ', '.join(map(text, f)) + '}' for n, f in special)}}};",
             f"static const uint16_t uni_index[] = {{{','.join(map(str, index))}}};",
             f"static const uint16_t uni_blocks[] = {{{','.join(map(str, blocks))}}};"]
    out = Path(__file__).resolve().parent.parent / "runtime" / "rt_unicode.inc"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(len(records), "records,", len(pages), "pages,", len(special), "special,", out.stat().st_size, "bytes")


main()

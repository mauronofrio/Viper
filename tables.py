"""Character tables for the runtime, generated from the Python that runs Viper.

Taking them from the host keeps the repository small and makes the results match that Python version.
"""
import encodings.aliases
import sys
import unicodedata

CJK = ["big5", "big5hkscs", "cp932", "cp949", "cp950", "euc_jis_2004", "euc_jisx0213", "euc_jp", "euc_kr", "gb18030",
       "gb2312", "gbk", "johab", "shift_jis", "shift_jis_2004", "shift_jisx0213"]


def key(name):
    return name.lower().replace("-", "").replace("_", "").replace(" ", "")


def lit(data):
    """C++ string literals for bytes, cut into lines."""
    out = []
    for i in range(0, len(data), 60):
        out.append('"' + "".join(chr(b) if 32 <= b < 127 and b not in b'"\\?' else f"\\{b:03o}" for b in data[i:i + 60]) + '"')
    return "\n".join(out) or '""'


def names_of(codec):
    return {key(codec)} | {key(a) for a, c in encodings.aliases.aliases.items() if c == codec}


def charmaps():
    names, rows = {}, []
    skip = {"latin_1", "ascii", "mbcs", "oem"}
    every = set(encodings.aliases.aliases.values()) | {"cp720", "cp737", "cp856", "cp874", "cp875", "cp1006", "koi8_t", "koi8_u",
                                                       "mac_arabic", "mac_croatian", "mac_farsi", "mac_romanian"}
    for codec in sorted(every - skip - set(CJK)):
        try:
            mod = __import__("encodings." + codec, fromlist=["x"])
            table = getattr(mod, "decoding_table", None) or "".join(
                chr(mod.decoding_map[i]) if mod.decoding_map.get(i) is not None else "\ufffe" for i in range(256))
        except (ImportError, AttributeError):
            continue
        for n in names_of(codec):
            names[n] = len(rows)
        rows.append('{"%s", {%s}}' % (mod.getregentry().name, ",".join(str(ord(c)) for c in table.ljust(256, "\ufffe"))))
    return "struct Charmap { const char* name; uint16_t to[256]; };\nstatic const Charmap CHARMAPS[] = {\n" + ",\n".join(rows) \
        + "};\nstruct CharmapName { const char* name; int index; };\nstatic const CharmapName CHARMAP_NAMES[] = {" \
        + ", ".join('{"%s", %d}' % x for x in sorted(names.items())) + "};\n"


def cjk():
    """For every codec: the characters it encodes, and the byte sequences that only decode."""
    out = ["struct Cjk { const char* name; const char* codec; const char* data; size_t size; const char* leads; };\nstatic const Cjk CJK[] = {"]
    for codec in CJK:
        data, seen = bytearray(), set()

        def add(seq, text, flag):      # flag: 128 decodes only, 64 encodes only
            t = text.encode()
            data.extend([len(seq) | flag, len(t)])
            data.extend(seq + t)
        for c in range(0x30000):
            if 0xD800 <= c < 0xE000 or codec == "gb18030" and c > 0xFFFF:
                continue
            try:
                b = chr(c).encode(codec)
            except UnicodeEncodeError:
                continue
            try:
                back = b.decode(codec) == chr(c)
            except UnicodeDecodeError:
                back = False
            if back:
                seen.add(b)
            add(b, chr(c), 0 if back else 64)
        for n in range(256):
            for tail in [b""] + [bytes([x]) for x in range(256)]:
                b = bytes([n]) + tail
                if b in seen or tail and bytes([n]) in seen:
                    continue
                try:
                    add(b, b.decode(codec), 128)
                except UnicodeDecodeError:
                    pass
        leads = bytearray()            # bytes that alone are an unfinished sequence
        for n in range(1, 256):
            try:
                bytes([n]).decode(codec)
            except UnicodeDecodeError as e:
                if e.reason.startswith("incomplete"):
                    leads.append(n)
        if codec.startswith("euc_j"):
            for x in range(0xA1, 0xFF):
                for y in range(0xA1, 0xFF):
                    b = bytes([0x8F, x, y])
                    if b not in seen:
                        try:
                            add(b, b.decode(codec), 128)
                        except UnicodeDecodeError:
                            pass
        for n in sorted(names_of(codec)):
            out.append(f'{{"{n}", "{codec}", cjk_{codec}, sizeof cjk_{codec} - 1, {lit(leads)}}},')
        out.insert(0, f"static const char cjk_{codec}[] =\n{lit(bytes(data))};")
    return "\n".join(out) + "};\n"


def ucd():
    """Unicode database: records by range, decompositions, compositions and names."""
    old = unicodedata.ucd_3_2_0
    recs, ranges, decomp, names, comp = {}, [], [], [], []
    last = None
    for c in range(0x110000):
        ch = chr(c)
        o = [getattr(old, f)(ch) for f in ("category", "bidirectional", "combining", "mirrored", "east_asian_width")]
        n = [getattr(unicodedata, f)(ch) for f in ("category", "bidirectional", "combining", "mirrored", "east_asian_width")]
        num = [unicodedata.decimal(ch, -1), unicodedata.digit(ch, -1), float(unicodedata.numeric(ch, -1))]
        r = recs.setdefault((*n, *num, *o), len(recs))
        if r != last:
            ranges.append((c, r))
            last = r
        if 0xAC00 <= c < 0xD7A4:
            continue
        d = unicodedata.decomposition(ch)
        if d:
            decomp.append((c, d))
            parts = d.split()
            if d[0] != "<" and len(parts) == 2 and unicodedata.normalize("NFC", ch) == ch:
                comp.append((int(parts[0], 16), int(parts[1], 16), c))
        name = unicodedata.name(ch, "")
        if name and not name.endswith(f"-{c:04X}"):
            names.append((c, name))
    blocks, start = [], None          # characters named by their own code, such as CJK UNIFIED IDEOGRAPH-4E00
    for c in range(0x110000):
        name = unicodedata.name(chr(c), "")
        pre = name[:-len(f"{c:04X}")] if name.endswith(f"-{c:04X}") else None
        if pre != start:
            if start:
                blocks[-1][1] = c - 1
            if pre:
                blocks.append([c, c, pre])
            start = pre
    q = '{"%s","%s",%d,%d,"%s",%d,%d,%r,"%s","%s",%d,%d,"%s"}'
    changed = [c for c, _ in decomp if old.decomposition(chr(c)) != unicodedata.decomposition(chr(c))]
    text = "\n".join(f"{c:X};{n}" for c, n in names) + "\n"
    dtext = "\n".join(f"{c:X};{d}" for c, d in decomp) + "\n"
    return "\n".join([
        "struct Rec { const char *cat, *bidi; int comb, mirr; const char* eaw; int dec, dig; double num; const char *ocat, *obidi; int ocomb, omirr; const char* oeaw; };",
        "static const Rec RECS[] = {" + ",\n".join(q % r for r in recs) + "};",
        "static const uint32_t RANGES[][2] = {" + ",".join("{%d,%d}" % r for r in ranges) + "};",
        "static const uint32_t COMPS[][3] = {" + ",".join("{%d,%d,%d}" % r for r in sorted(comp)) + "};",
        "static const uint32_t NEW_DECOMP[] = {" + ",".join(map(str, changed)) + "};",
        "struct NameBlock { uint32_t a, b; const char* pre; };",
        "static const NameBlock BLOCKS[] = {" + ",".join('{%d,%d,"%s"}' % tuple(b) for b in blocks) + "};",
        f'static const char UCD_VERSION[] = "{unicodedata.unidata_version}";',
        "static const char DECOMPS[] =\n" + lit(dtext.encode()) + ";",
        "static const char NAMES[] =\n" + lit(text.encode()) + ";", ""])


def unprintable():
    """Ranges of the non-ASCII characters that str.isprintable() refuses and repr() escapes."""
    rows, first = [], None
    for c in range(128, sys.maxunicode + 2):
        bad = c <= sys.maxunicode and not chr(c).isprintable()
        if bad and first is None:
            first = c
        elif not bad and first is not None:
            rows.append(f"{{{first},{c - 1}}}")
            first = None
    return "static const uint32_t UNPRINTABLE[][2] = {" + ",".join(rows) + "};\n"


TABLES = {"gen_print.inc": unprintable, "gen_charmap.inc": charmaps, "gen_cjk.inc": cjk, "gen_ucd.inc": ucd}

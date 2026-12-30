# upper, lower, casefold and the others for every character, alone and inside a word
import hashlib
for name in ("upper", "lower", "casefold", "title", "capitalize", "swapcase"):
    h = hashlib.sha256()
    for c in range(0x110000):
        if 0xD800 <= c < 0xE000 or 0x20000 <= c < 0xE0000 or c > 0xE0200:
            continue
        x = chr(c)
        h.update(getattr(x, name)().encode())
        h.update(getattr("aB" + x + "Yé€z", name)().encode())
    print(name, h.hexdigest())
for s in ("ΑΣ", "ΑΣ Σ", "aΣb", "Σ", "ÀΣ́", "É" * 40 + "Σ", "aZ" * 20 + "ß", "ŉß", "İI", "x\U00010400y", "\0É\0"):
    print(ascii(s.lower()), ascii(s.upper()), ascii(s.casefold()), len(s.lower()), len(s.upper()))

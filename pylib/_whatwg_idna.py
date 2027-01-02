"""Domain names with any character (UTS 46, not transitional), as Rust's idna does for an URL."""
from encodings.punycode import punycode_decode, punycode_encode
from unicodedata import bidirectional, category, combining, normalize

DENIED = frozenset("%#/:<>?@[\\]^| \x7f" + "".join(map(chr, range(32))))


class Ranges:
    """The characters of "a b-c", in hexadecimal; read when needed."""
    __slots__ = ("text", "found")

    def __init__(self, text):
        self.text = text
        self.found = None

    def __contains__(self, c):
        if self.found is None:
            r = []
            for x in self.text.split():
                a, _, b = x.partition("-")
                r.append((int(a, 16), int(b or a, 16)))
            self.found = r
        n = ord(c)
        for a, b in self.found:
            if a <= n <= b:
                return True
        return False


FORBIDDEN = Ranges(
    "4c0 600-605 61c 6dd 70f 890-891 8e2 10a0-10c5 115f-1160 1680 17b4-17b5 1806 180e 200c-200f 2024-2026 202a-202e 2061-2063 2066-206f 2132 "
    "2183 2488-249b 2ff0-2fff 3164 31ef 33c2 33c7 33d8 fe12 fe19 fe30 fe52 ffa0 fff9-fffd 110bd 110cd 13430-1343f 1d173-1d17a 1f100 e0001 "
    "e0020-e007f")
IGNORED = Ranges("ad 34f 180b-180d 180f 200b 2060 2064 fe00-fe0f feff 1bca0-1bca3 e0100-e01ef")
KEPT = {"\xdf": "\xdf", "\u03c2": "\u03c2", "\u1e9e": "\xdf", "\u3002": ".", "\uff61": ".", "\u200c": "\u200c", "\u200d": "\u200d"}
# how the letters of cursive scripts join: on both sides, to the left, to the right
DUAL = Ranges((
    "620 626 628 62a-62e 633-63f 641-647 649-64a 66e-66f 678-687 69a-6bf 6c1-6c2 6cc 6ce 6d0-6d1 6fa-6fc 6ff 712-714 71a-71d 71f-727 729 72b 72d-72e "
    "74e-758 75c-76a 76d-770 772 775-777 77a-77f 7ca-7ea 841-845 848 84a-853 855 860 862-865 868 886 889-88d 88f 8a0-8a9 8af-8b0 8b3-8b8 8ba-8c8 1807 "
    "1820-1878 1887-18a8 18aa a840-a871 10ac0-10ac4 10ad3-10ad6 10ad8-10adc 10ade-10ae0 10aeb-10aee 10b80 10b82 10b86-10b88 10b8a-10b8b 10b8d 10b90 "
    "10bad-10bae 10d01-10d21 10d23 10ec3-10ec4 10ec6-10ec7 10f30-10f32 10f34-10f44 10f51-10f53 10f70-10f73 10f76-10f81 10fb0 10fb2-10fb3 10fb8 10fbb-10fbc "
    "10fbe-10fbf 10fc1 10fc4 10fca 1e900-1e943 "))
LEFT = Ranges((
    "a872 10acd 10ad7 10d00 10ed9-10eee 10fcb "))
RIGHT = Ranges((
    "622-625 627 629 62f-632 648 671-673 675-677 688-699 6c0 6c3-6cb 6cd 6cf 6d2-6d3 6d5 6ee-6ef 710 715-719 71e 728 72a 72c 72f 74d 759-75b 76b-76c 771 "
    "773-774 778-779 840 846-847 849 854 856-858 867 869-86a 870-882 88e 8aa-8ac 8ae 8b1-8b2 8b9 10ac5 10ac7 10ac9-10aca 10ace-10ad2 10add 10ae1 10ae4 "
    "10aef 10b81 10b83-10b85 10b89 10b8c 10b8e-10b8f 10b91 10ba9-10bac 10d22 10ec2 10f33 10f54 10f74-10f75 10fb4-10fb6 10fb9-10fba 10fbd 10fc2-10fc3 10fc9 "))


def mapped(c):
    """The text a character stands for, None = not allowed."""
    if c in KEPT:
        return KEPT[c]
    if c in IGNORED:
        return ""
    if c in FORBIDDEN or category(c) in ("Cn", "Co", "Cc", "Cs", "Zl", "Zp"):
        return None
    x = normalize("NFKC", normalize("NFD", c).casefold())
    return normalize("NFKC", x.casefold())


def _transparent(c):
    return category(c) in ("Mn", "Me", "Cf") and c not in "\u200c\u200d\U0001171e" or c == "\U0001e94b"


def _joiners(label):
    for i, c in enumerate(label):
        if c != "\u200c" and c != "\u200d":
            continue
        if i and combining(label[i - 1]) == 9:
            continue
        if c == "\u200d":
            return False
        j = i - 1
        while j >= 0 and _transparent(label[j]):
            j -= 1
        if j < 0 or not (label[j] in DUAL or label[j] in LEFT):
            return False
        j = i + 1
        while j < len(label) and _transparent(label[j]):
            j += 1
        if j == len(label) or not (label[j] in DUAL or label[j] in RIGHT):
            return False
    return True


def _bidi(label):
    """RFC 5893, section 2."""
    kinds = [bidirectional(c) for c in label]
    first = kinds[0]
    end = len(kinds)
    while end and kinds[end - 1] == "NSM":
        end -= 1
    last = kinds[end - 1]
    if first in ("R", "AL"):
        for k in kinds:
            if k not in ("R", "AL", "AN", "EN", "ES", "CS", "ET", "ON", "BN", "NSM"):
                return False
        return last in ("R", "AL", "EN", "AN") and not ("EN" in kinds and "AN" in kinds)
    if first != "L":
        return False
    for k in kinds:
        if k not in ("L", "EN", "ES", "CS", "ET", "ON", "BN", "NSM"):
            return False
    return last in ("L", "EN")


def decode_label(label):
    """The text of what follows xn--, None = not Punycode."""
    try:
        r = punycode_decode(label.encode("ascii"), "strict")
        return r if punycode_encode(r).decode("ascii") == label else None
    except (UnicodeError, ValueError, OverflowError):
        return None


def to_ascii(data):
    """The name as it goes on the network, None = not valid."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return None
    if text.isascii():
        text = text.lower()
        if "xn--" not in text:
            return text if DENIED.isdisjoint(text) else None
    else:
        r = []
        for c in text:
            if c < "\x80":
                r.append(c.lower())
            else:
                c = mapped(c)
                if c is None:
                    return None
                r.append(c)
        text = normalize("NFC", "".join(r))
    if not DENIED.isdisjoint(text):
        return None
    labels = text.split(".")
    shown = []
    for x in labels:
        if x.startswith("xn--"):
            y = decode_label(x[4:])
            if not y or y.isascii() or normalize("NFC", y) != y:
                return None
            for c in y:
                if c >= "\x80" and mapped(c) != c or c in DENIED or "A" <= c <= "Z":
                    return None
        else:
            y = x
        if not y.isascii() and (category(y[0])[0] == "M" or not _joiners(y)):
            return None
        shown.append(y)
    for x in shown:
        if not x.isascii() and any(bidirectional(c) in ("R", "AL", "AN") for c in x):
            for y in shown:
                if y and not _bidi(y):
                    return None
            break
    return ".".join(x if x.isascii() else "xn--" + punycode_encode(x).decode("ascii") for x in labels)

"""tiktoken in a program, for test_packages.py: a small vocabulary made here, so nothing is downloaded."""
import hashlib
import pickle
import random

import tiktoken
from tiktoken import _tiktoken
from tiktoken_ext import openai_public


def shown(f, *a, **k):
    try:
        return f(*a, **k)
    except BaseException as e:
        return type(e).__name__, str(e), getattr(e, "__notes__", None)


def trained(text, size):
    """The ranks that byte pair encoding learns from a text."""
    ranks, words = {bytes([i]): i for i in range(256)}, [[bytes([b]) for b in w] for w in text.encode().split(b"|")]
    while len(ranks) < size:
        pairs = {}
        for w in words:
            for a, b in zip(w, w[1:]):
                pairs[a, b] = pairs.get((a, b), 0) + 1
        if not pairs:
            break
        a, b = max(sorted(pairs), key=pairs.get)
        ranks[a + b] = len(ranks)
        for w in words:
            i = 0
            while i + 1 < len(w):
                if w[i] == a and w[i + 1] == b:
                    w[i:i + 2] = [a + b]
                i += 1
    return ranks


TEXT = "the| quick| brown| fox| jumps| over| the| lazy| dog|'s|'t| don|'t| it|'s|\n\n|  |   |\r\n| 123| 456|789|...| (|)|);\n|citt\u00e0| perch\u00e9| \u4f60\u597d|\u4e16\u754c| \u043f\u0440\u0438\u0432\u0435\u0442|\U0001f600|the| then| there| these| other| another|ing| thing| nothing|000|0000| =| ==|a|aa|aaaa|aaaaaaaa|    |        |\n    |\n        "
RANKS = trained(TEXT, 420)
o200k = "|".join([r"[^\r\n\p{L}\p{N}]?[\p{Lu}\p{Lt}\p{Lm}\p{Lo}\p{M}]*[\p{Ll}\p{Lm}\p{Lo}\p{M}]+(?i:'s|'t|'re|'ve|'m|'ll|'d)?", r"[^\r\n\p{L}\p{N}]?[\p{Lu}\p{Lt}\p{Lm}\p{Lo}\p{M}]+[\p{Ll}\p{Lm}\p{Lo}\p{M}]*(?i:'s|'t|'re|'ve|'m|'ll|'d)?",
                  r"\p{N}{1,3}", r" ?[^\s\p{L}\p{N}]+[\r\n/]*", r"\s*[\r\n]+", r"\s+(?!\S)", r"\s+"])
PATTERNS = {"r50k": openai_public.r50k_pat_str, "o200k": o200k,
            "cl100k": r"""'(?i:[sdmt]|ll|ve|re)|[^\r\n\p{L}\p{N}]?+\p{L}++|\p{N}{1,3}+| ?[^\s\p{L}\p{N}]++[\r\n]*+|\s++$|\s*[\r\n]|\s+(?!\S)|\s""",
            "gpt2": r"""'s|'t|'re|'ve|'m|'ll|'d| ?[\p{L}]+| ?[\p{N}]+| ?[^\s\p{L}\p{N}]+|\s+(?!\S)|\s+""",
            "han": r"[\p{Han}]+|[^\r\n\p{L}\p{N}]?[\p{Lu}\p{Lt}\p{Lm}\p{Lo}\p{M}&&[^\p{Han}]]*[\p{Ll}\p{Lm}\p{Lo}\p{M}&&[^\p{Han}]]+|\p{N}{1,3}| ?[^\s\p{L}\p{N}]+[\r\n]*|\s+"}
SPECIAL = {"<|end|>": 1000, "<|a|>": 1001, "\u00e9<": 1002}
encodings = {name: tiktoken.Encoding(name, pat_str=p, mergeable_ranks=RANKS, special_tokens=SPECIAL) for name, p in PATTERNS.items()}
r = random.Random(3)
ALPHABET = ["the", " quick", "'s", "'S", "'\u017f", "'LL", "'t", " ", "  ", "\n", "\r\n", "\t", "\xa0", "\x85", "\u2028", "1", "23", "\u0663", "\u00bd", "A", "\u00c9", "\u01c5", "\u02b0", "\u0301", "\u4f60", "\u597d", "\U0001f600", "\U0002a6df", "...", "(", "/", "_", "<|end|>", "<|a|>", "<|", "\u00e9<", "aaaa", "\x00", "\U0010ffff", "\u1c8a", "\u0345"]
for name, e in encodings.items():
    h = hashlib.sha256()
    for _ in range(1500):
        text = "".join(r.choices(ALPHABET, k=r.randrange(12)))
        a, b, c = e.encode_ordinary(text), e.encode(text, allowed_special="all"), e.encode(text, allowed_special={"<|a|>"}, disallowed_special=())
        assert name == "han" or e.decode(a) == e.decode(b) == e.decode(c) == text and e.decode_with_offsets(a)[0] == text          # han leaves out some letters
        stable, more = e.encode_with_unstable(text, allowed_special="all")
        h.update(repr((a, b, c, e.decode_with_offsets(b)[1], stable, sorted(more), e._encode_bytes(text.encode()[:-1]), e._encode_bytes(b"\xff" + text.encode()))).encode())
    print(name, h.hexdigest())
    print(e.encode("The quick brown fox's 12345 citt\u00e0\n\n  don't  \u4f60\u597d", disallowed_special=()), e.encode_batch(["the", "", " dog"]), e.decode_batch([[97], [98, 1000]]), e.decode_tokens_bytes([256, 280, 1001]))
    for big in "a" * 20000, " " * 5000 + "x", "\n" * 3000, "0" * 1000, "^" * 5000, "ab c" * 99:
        t = e.encode(big)
        assert name == "han" or e.decode(t) == big
        print(len(t), end=" ")
    print(e, e.n_vocab, e.max_token_value, sorted(e.special_tokens_set), e.is_special_token(1000), shown(lambda: e.eot_token))
e = encodings["cl100k"]
print(shown(e.encode, "x<|end|>"), shown(e.encode, "x<|end|>", disallowed_special={"<|a|>"}), e.encode("\ud83d\ude00\ud83d"), shown(e.encode_single_token, "nope"), e.encode_single_token("the"), e.encode_single_token("<|a|>"), shown(e.decode, [5000]), shown(e.decode_single_token_bytes, 5000),
      e._encode_single_piece("thequick"), e.decode([0xff, 97]), shown(e.decode, [255], "strict"), len(e.token_byte_values()), e.token_byte_values()[97:103])
print(tiktoken.Encoding.__name__, type(e._core_bpe).__name__, e._core_bpe._encode_bytes(b""), bytes(memoryview(e._core_bpe.encode_to_tiktoken_buffer("the fox", set()))))
again = pickle.loads(pickle.dumps(e))
print(again, again.encode("hello <|a|>", allowed_special="all") == e.encode("hello <|a|>", allowed_special="all"))
print(tiktoken.list_encoding_names(), tiktoken.encoding_name_for_model("gpt-4o"), tiktoken.encoding_name_for_model("gpt-3.5-turbo-0301"), shown(tiktoken.encoding_for_model, "nothing"), shown(tiktoken.get_encoding, "nothing")[0], shown(tiktoken.get_encoding, 5))

ALL = "".join(map(chr, (c for c in range(0x110000) if not 0xD800 <= c < 0xE000)))
BYTES = {bytes([i]): i for i in range(256)}
for p in (r"\p{L}+", r"\p{N}", r"\P{L}+", r"\p{M}", r"\p{Lu}|\p{Lt}", r"\p{Lowercase_Letter}", r"\p{P}", r"\p{S}", r"\p{Z}", r"\p{C}+", r"\s", r"\S+", r"\w+", r"\d", r"\p{Han}", r"[^\s\p{L}\p{N}]", r"\pL", r"\p{^L}+", r"[\p{L}&&[^\p{Han}]]", r"[\w--\d]", r"[a-z&&[^aeiou]~~[x-z]]", r"[[:alpha:]\-_]", "(?i:[k-s])", ".+"):
    print(p, hashlib.sha256(bytes(_tiktoken.CoreBPE(BYTES, {}, p).encode_ordinary(ALL))).hexdigest()[:16])
for p in ("a|ab", "ab|a", "(?:a|ab)c", "(?>a|ab)c", "a+?b", "a*+b", "a*b", "(?:ab)+", "(?:ab?)*?c", "(?:a|b){2,3}", "(?:a|b){2,3}?", "(?:a|b)++c", "(?<=a)b", "(?<!a|c)b", "(?=ab)a", "(?!ab)a", r"\bab", r"b\B", "^a", "c$", "(?m)^.", "(?s)c.", "(?i)AB", "a(?i)B(?-i)C", "(?P<n>a)b", "(?#no)a", "a{2}", "a{2,}", "a{,2}b", "a{x}", "]", "[]a]", "[^]a]", "[a-]", r"\x41|\x{42}|\u0043", r"\-", "(?:(?:a*)*)b", "(?:a|b*)*c",
          "(", "a)", "[", "[b-a]", "*a", "a**", "a+++", r"\q", "\\", r"[\w-a]", "", "a*"):
    core = shown(_tiktoken.CoreBPE, BYTES, {}, p)
    if type(core) is tuple:
        print(ascii(p), core)
        continue
    out = shown(core.encode_ordinary, "abcaab\nABC-abbcaaab]{x} a")
    print(ascii(p), core.decode_bytes(out) if type(out) is list else out)
c = _tiktoken.CoreBPE(BYTES, {}, ".")
for f in (lambda: c.encode(5, set()), lambda: c.encode("a", [1]), lambda: c.encode("a", {1}), lambda: c.decode_bytes([-1]), lambda: c.decode_bytes([2**32]), lambda: c.decode_bytes(5), lambda: c.decode_bytes("a"), lambda: c.decode_bytes(range(97, 99)), lambda: c.decode_bytes([True]), lambda: c.decode_bytes([1.5]),
          lambda: c.decode_single_token_bytes("a"), lambda: c.encode_ordinary("\ud800"), lambda: _tiktoken.CoreBPE({b"a": -1}, {}, "."), lambda: _tiktoken.CoreBPE({"a": 1}, {}, "."), lambda: _tiktoken.CoreBPE({b"a": 1}, {1: 2}, "."), lambda: _tiktoken.CoreBPE([], {}, "."), lambda: _tiktoken.CoreBPE({}, {}, 5), lambda: _tiktoken.CoreBPE({b"a": 0, b"b": 0}, {}, "."),
          lambda: _tiktoken.CoreBPE({b"a": 0}, {}, ".").encode_ordinary("b"), lambda: c.encode_single_token("a"), lambda: setattr(c, "x", 1), lambda: pickle.dumps(c), lambda: type("X", (_tiktoken.CoreBPE,), {})):
    print(shown(f))

"""jellyfish: its compiled half is one of Viper's own; for test_packages.py."""
import itertools
import random
import jellyfish as J

random.seed(5)
w = ["ß", "ŉ", "e\u0301a", "a\x1cb c", "Ⅷ", "\u0301", "ⓐb", "한국어", "👨‍👩‍👧x", "🇮🇹🇫🇷", "क्षत्रिय", "MACK", "MAC", "KN", "PH", "PF", "SCH", "IE", "ND", "KIE", "schhh", "whale", "tia", "tch", "xia", "dge", "gh", "gn", "cia", "sio", "thumb", "climb", "ghost", "  a  b", "a  a", "s", "as", "ay", "\r\n\r\n", "aes"] + ["".join(random.choice("aàe\u0301ı ߀ⅣK\u0915\u094d\u0937👨\u200d🇮") for _ in range(random.randint(1, 8))) for _ in range(100)] + ["".join(random.choice("abcdeghkmnpstwxyzi ") for _ in range(random.randint(2, 9))) for _ in range(600)]
def t(f, *a):
    try: r = f(*a)
    except Exception as e: r = type(e).__name__, str(e)
    print(f.__name__, *map(ascii, a), ascii(r))
for x in w:
    for f in (J.soundex, J.metaphone, J.nysiis, J.match_rating_codex): t(f, x)
for x, y in itertools.product(w[:60], w[:60]):
    for f in (J.levenshtein_distance, J.damerau_levenshtein_distance, J.hamming_distance, J.jaro_similarity, J.jaro_winkler_similarity, J.match_rating_comparison, J.jaccard_similarity): t(f, x, y)
    t(J.jaro_winkler_similarity, x, y, True); t(J.jaccard_similarity, x, y, 2)
for f, *a in ((J.soundex, 1), (J.levenshtein_distance, "a", 2), (J.soundex, "\ud800"), (J.jaccard_similarity, "a", "b", -1), (J.jaccard_similarity, "a", "b", 1.5), (J.jaro_winkler_similarity, "a", "b", 1)): t(f, *a)

"""tokenizers in a program, for test_packages.py: small models that the trainers of the original made, so nothing is downloaded."""
import asyncio
import hashlib
import os
import pickle
import random
import tempfile

from tokenizers import AddedToken, Regex, Tokenizer, decoders, models, normalizers, pre_tokenizers, processors
from tokenizers.decoders import DecodeStream
from tokenizers.implementations import BertWordPieceTokenizer

BPE = [('! " # $ % & \' ( ) * + , - . / 0 1 2 3 4 5 6 7 8 9 : ; < = > ? @ A B C D E F G H I J K L M N O P Q R S T U V W X Y Z [ \\ ] ^ _ ` a b c d e f g h i j k l m n o p q r s t u v w x y z { | } ~ \xa1 \xa2 \xa3 \xa4 \xa5 \xa6 \xa7 \xa8 \xa9 \xaa \xab \xac \xae \xaf \xb0 \xb1 '
    '\xb2 \xb3 \xb4 \xb5 \xb6 \xb7 \xb8 \xb9 \xba \xbb \xbc \xbd \xbe \xbf \xc0 \xc1 \xc2 \xc3 \xc4 \xc5 \xc6 \xc7 \xc8 \xc9 \xca \xcb \xcc \xcd \xce \xcf \xd0 \xd1 \xd2 \xd3 \xd4 \xd5 \xd6 \xd7 \xd8 \xd9 \xda \xdb \xdc \xdd \xde \xdf \xe0 \xe1 \xe2 \xe3 \xe4 \xe5 \xe6 \xe7 \xe8 \xe9 \xea \xeb \xec \xed \xee \xef \xf0 \xf1 \xf2 \xf3 \xf4 \xf5 \xf6 \xf7 \xf8 \xf9 \xfa \xfb \xfc \xfd \xfe \xff \u0100 \u0101 \u0102 \u0103 \u0104 \u0105 \u0106 \u0107 \u0108 \u0109 \u010a \u010b \u010c \u010d \u010e \u010f \u0110 \u0111 \u0112 \u0113 \u0114 \u0115 \u0116 \u0117 \u0118 \u0119 \u011a \u011b \u011c \u011d \u011e \u011f '
    "\u0120 \u0121 \u0122 \u0123 \u0124 \u0125 \u0126 \u0127 \u0128 \u0129 \u012a \u012b \u012c \u012d \u012e \u012f \u0130 \u0131 \u0132 \u0133 \u0134 \u0135 \u0136 \u0137 \u0138 \u0139 \u013a \u013b \u013c \u013d \u013e \u013f \u0140 \u0141 \u0142 \u0143 er \u0120t el ke \xe3\u0123 \xe3\u0124 in oke un \u0120h \u0120r \u0120w ell oken al ap ch es he it iz \xd0\xb8 \xd1\u0122 \u01201 \u0120b \u0120c \u0120f \u0120\xd0 \u0120token \xe3\u0124\xab ing unn \u0120hap \u0120runn \u0120wal ello ch\xc3 \u0120happ 's 't ): "
    '34 67 89 Hello It La St The ab at az a\xc3 bel ck de do et ev her il io is ick iev ju king ld le laz mp no or os ov ow ox per qu rn ra\xc3 row sch\xc3 t\xc3'),
    ("e r \u0120 t e l k e \xe3 \u0123 \xe3 \u0124 i n o ke u n \u0120 h \u0120 r \u0120 w el l oke n a l a p c h e s h e i t i z \xd0 \xb8 \xd1 \u0122 \u0120 1 \u0120 b \u0120 c \u0120 f \u0120 \xd0 \u0120t oken \xe3\u0124 \xab in g un n \u0120h ap \u0120r unn \u0120w al ell o ch \xc3 \u0120hap p ' s ' t ) : 3 4 6 7 8 9 H ello I t L a S t T "
    'he a b a t a z a \xc3 b el c k d e d o e t e v h er i l i o i s i ck i ev j u k ing l d l e l az m p n o o r o s o v o w o x p er q u r n r a\xc3 r ow s ch\xc3 t \xc3')]
CHARS = [("<unk> <s> </s> ! ' , 1 6 7 8 : ? H a b c d e f g h i j k l n o p q r s t u v w x y z \xec \xf6 \u0438 \u0440 \u2581 \u3002 \u3093 \u30ab \u4f60 \U0001f600 \u2581t er el e\u2581 ke s\u2581 \u2581\u2581 g\u2581 in oke un \u2581w \u2581toke ell \u2581token ,\u2581 :\u2581 al ap ch es he\u2581 hap it iz n\u2581 run \u2581b \u2581d ing\u2581 \u2581wal ello "
    "\u2581tokeniz happ runn !\u2581t 't 's\u2581 1\u2581 1\u2581\u2581 67 ?\u2581t Hello ab at az a\u2581 a\u2581t ae\u2581 a,\u2581 bel ck co cit d,\u2581 d\u2581wal ef et ev e!\u2581t fo fx her hello il io is ick iev ju king\u2581 le\u2581"),
    ("\u2581 t e r e l e \u2581 k e s \u2581 \u2581 \u2581 g \u2581 i n o ke u n \u2581 w \u2581t oke el l \u2581toke n , \u2581 : \u2581 a l a p c h e s h e\u2581 h ap i t i z n \u2581 r un \u2581 b \u2581 d in g\u2581 \u2581w al ell o \u2581token iz hap p run n ! \u2581t ' t ' s\u2581 1 \u2581 1 \u2581\u2581 6 7 ? \u2581t H ello a b a t a z a "
    '\u2581 a \u2581t a e\u2581 a ,\u2581 b el c k c o c it d ,\u2581 d \u2581wal e f e t e v e !\u2581t f o f x h er h ello i l i o i s i ck i ev j u k ing\u2581 l e\u2581')]
WORDPIECE = ("[PAD] [UNK] [CLS] [SEP] [MASK] ! ' + , 1 3 : ? a b c d e f g h i j k l m n o p r s t u v w x y z \u0432 \u0435 \u0438 \u0440 \u0442 \u1161 \u11ab \u306b \u306f \u30ab \u30ca \U0001f600 ##e ##t ##u ##r ##n ##o ##g ##c ##h ##f ##i ##a ##l ##d ##k ##z ##\u306b ##\u306f ##\u0440 ##\u0438 ##\u0432 ##\u0435 ##\u0442 ##b ##v "
    '##s ##p ##\u30ab ##\u30ca ##y ##x ##w ##m ##\u1161 ##\u11ab ##er ##el ##ke to th ##ni ##ell toke ha hell it la ru wa ##es ##ng ##on ##ch ##pi ##ppi the ##niz tokeniz happi hello run wal br bell co ci de do fo is ju no ov per re st sch tes '
    'un wo \u30ab\u30ab ##ev ##tt ##tu ##ti ##ui ##rn ##ra ##rl ##ns ##ner ##nes ##ow ##ck ##ing ##iev ##ab ##ati ##le ##ly')
UNIGRAM = ('<pad> 0.0 </s> 0.0 <unk> 0.0 \u2581 -1.8877 o -3.0842 t -3.3153 s -3.3852 n -3.4215 e -3.6298 a -3.7457 r -3.9101 i -4.0396 er -4.0775 l -4.2819 u -4.2885 x -4.328 g -4.328 d -4.5461 ell -4.7008 p -4.7625 v -4.7625 : -4.7625 '
    "\u0438 -4.7625 ' -4.7625 ? -4.7625 \u30ab -4.7625 y -4.7625 , -4.7625 \u0440 -4.7625 ch -4.7645 \u2581walk -4.7683 \u2581runn -4.7684 \u2581happi -4.7689 \u2581tokeniz -4.7695 \u2581the -4.7719 \u25811 -4.7813 bel -4.834 in -4.8593 la -4.9029 \u2581f -4.9072 it -4.9299 "
    're -4.9453 \u2581c -4.9692 es -5.0384 \u2581d -5.0389 c -5.2009 f -5.2882 b -5.3154 w -5.3335 z -5.5458 \u2581token -5.5458 k -5.5458 T -5.5458 6 -5.5458 \u3093 -5.5458 ( -5.5458 \u4f60 -5.5458 \ud55c -5.5458 \u0442 -5.5458 3 -5.5458 \u754c -5.5458 4 -5.5458 \u0432 '
    '-5.5458 + -5.5458 \u3061 -5.5458 \xf6 -5.5458 \xe9 -5.5458 \u043c -5.5458 j -5.5458 2 -5.5458 \u30ca -5.5458 \u0435 -5.5458 L -5.5458 \u30bf -5.5458 \xec -5.5458 ! -5.5458 5 -5.5458 . -5.5458 \u306b -5.5458 \U0001f600 -5.5458 \u3053 -5.5458 7 -5.5458 \xe8 -5.5458 \u4e16 -5.5458 S '
    '-5.5458 H -5.5458 ) -5.5458 \u306f -5.5458 \xe0 -5.5458 q -5.5458 \xdf -5.5458 I -5.5458 \u597d -5.5458 9 -5.5458 \u3002 -5.5458 m -5.5458 8 -5.5458 \uae00 -5.5458 \u041f -5.5458 he -5.5493 \u2581b -5.6606 un -5.691 \u2581h -5.7139 \u2581w -5.8149 \u2581i -6.4185 1 '
    '-7.1094 h -7.1095 \u2581t -7.1095')
WORDS = ("[UNK] [PAD] ' , ? hello it the x ! ( ): + . 1 12 345 6789 : a bella brown citt\xe0 cos\xec def dog f fox happily happiness isn jumps la lazy no over perch\xe9 quick return runner running s sch\xf6n stra\xdfe t test there tokenization "
    'tokenizer tokens unbelievable walked walking world \xe8 \u043c\u0438\u0440 \u043f\u0440\u0438\u0432\u0435\u0442 \u3002 \u3053\u3093\u306b\u3061\u306f \u30ab\u30bf\u30ab\u30ca \u4e16\u754c \u4f60\u597d \ud55c\uae00 \U0001f600')

def pairs(s):
    w = s.split(" ")
    return list(zip(w[::2], w[1::2]))


def numbered(s):
    return {w: i for i, w in enumerate(s.split(" "))}


def tried(f, *a, **k):
    try:
        return f(*a, **k)
    except BaseException as e:
        return type(e).__name__, str(e), getattr(e, "__notes__", None)


def show(name, e):
    print(name, e.ids, e.tokens, e.offsets, e.type_ids, e.attention_mask, e.special_tokens_mask, e.word_ids, e.sequence_ids, [(o.ids, o.offsets) for o in e.overflowing])


LLAMA3 = r"(?i:'s|'t|'re|'ve|'m|'ll|'d)|[^\r\n\p{L}\p{N}]?\p{L}+|\p{N}{1,3}| ?[^\s\p{L}\p{N}]+[\r\n]*|\s*[\r\n]+|\s+(?!\S)|\s+"
made = {}
t = made["gpt2"] = Tokenizer(models.BPE(numbered(BPE[0]), pairs(BPE[1])))
t.pre_tokenizer, t.decoder, t.post_processor = pre_tokenizers.ByteLevel(add_prefix_space=False), decoders.ByteLevel(), processors.ByteLevel(trim_offsets=False)
t.add_special_tokens(["<|endoftext|>"])
t = made["roberta"] = Tokenizer(models.BPE(numbered(BPE[0]), pairs(BPE[1])))
t.pre_tokenizer, t.decoder = pre_tokenizers.ByteLevel(), decoders.ByteLevel()
t.add_special_tokens(["<s>", "</s>", AddedToken("<mask>", lstrip=True)])
t.post_processor = processors.RobertaProcessing(("</s>", t.token_to_id("</s>")), ("<s>", t.token_to_id("<s>")))
t = made["llama3"] = Tokenizer(models.BPE(numbered(BPE[0]), pairs(BPE[1]), ignore_merges=True))
t.normalizer, t.decoder = normalizers.NFC(), decoders.ByteLevel()
t.pre_tokenizer = pre_tokenizers.Sequence([pre_tokenizers.Split(Regex(LLAMA3), "isolated"), pre_tokenizers.ByteLevel(False, True, False)])
t.add_special_tokens(["<|begin|>"])
t.post_processor = processors.Sequence([processors.ByteLevel(), processors.TemplateProcessing("<|begin|> $A", "<|begin|> $A <|begin|>:1 $B:1", [("<|begin|>", t.token_to_id("<|begin|>"))])])
t = made["llama2"] = Tokenizer(models.BPE({**numbered(CHARS[0]), **{f"<0x{b:02X}>": 1000 + b for b in range(256)}}, pairs(CHARS[1]), unk_token="<unk>", fuse_unk=True, byte_fallback=True))
t.normalizer = normalizers.Sequence([normalizers.Prepend("\u2581"), normalizers.Replace(" ", "\u2581")])
t.decoder = decoders.Sequence([decoders.Replace("\u2581", " "), decoders.ByteFallback(), decoders.Fuse(), decoders.Strip(" ", 1, 0)])
t.add_special_tokens(["<s>", "</s>"])
t = made["bert"] = Tokenizer(models.WordPiece(numbered(WORDPIECE), unk_token="[UNK]"))
t.normalizer, t.pre_tokenizer, t.decoder = normalizers.BertNormalizer(), pre_tokenizers.BertPreTokenizer(), decoders.WordPiece()
t.post_processor = processors.TemplateProcessing("[CLS] $A [SEP]", "[CLS] $A [SEP] $B:1 [SEP]:1", [("[CLS]", 2), ("[SEP]", 3)])
t.add_special_tokens(["[PAD]", "[UNK]", "[CLS]", "[SEP]", "[MASK]"])
t = made["t5"] = Tokenizer(models.Unigram([(a, float(b)) for a, b in pairs(UNIGRAM)], 2))
t.normalizer, t.pre_tokenizer, t.decoder = normalizers.Sequence([normalizers.Nmt(), normalizers.NFKC(), normalizers.Replace(Regex(" {2,}"), " ")]), pre_tokenizers.Metaspace(), decoders.Metaspace()
t.post_processor = processors.TemplateProcessing("$A </s>", "$A </s> $B </s>", [("</s>", 1)])
t.add_tokens([AddedToken("<extra>", lstrip=True, rstrip=True), AddedToken("fox", single_word=True)])
t = made["words"] = Tokenizer(models.WordLevel(numbered(WORDS), unk_token="[UNK]"))
t.normalizer, t.decoder = normalizers.Sequence([normalizers.NFD(), normalizers.StripAccents(), normalizers.Lowercase(), normalizers.Strip()]), decoders.CTC("[PAD]")
t.pre_tokenizer = pre_tokenizers.Sequence([pre_tokenizers.Whitespace(), pre_tokenizers.Digits(True), pre_tokenizers.UnicodeScripts(), pre_tokenizers.Punctuation()])

r = random.Random(5)
POOL = list("abcdefghijTHE  \n\t'.,!?0123456789") + ["ing", "token", " the", "un", "\u00e8", "\u00c9", "e\u0301", "\u00df", "\u4e16", "\u754c", "\u3002", "\u30ab", "\u306e", "\ud55c", "\U0001f600", "\u200d", "\ufe0f", "\u0300", "\u00a0", "\u3000", "\ufb01", "\u00bd", "\u0663", "\u0436", "<s>", "</s>", "<mask>",
                                                           "[CLS]", "<|endoftext|>", "\u2581", "fox", "<extra>", "\x00", "\x85", "\u0130"]
TEXTS = ["", " ", "Hello world", " Hello  tokenization\n\n world\r\n\tx", "It's a test: ISN'T it?", "La citt\u00e0 \u00e8 cosi\u0300, perche\u0301?", "\u4f60\u597d\uff0c\u4e16\u754c\u3002 \u3053\u3093\u306b\u3061\u306f \u30ab\u30bf \ud55c\uae00", "<s> hi <mask> [MASK] a <extra> fox foxy <|endoftext|>", "1234567 \u00b2 \u00bd", "def f(x):\n    return x+1\n", "\U0001f468\u200d\U0001f469 \u2764\ufe0f"]
for name, t in made.items():
    print("==", name, t.get_vocab_size(), t.get_vocab_size(False))
    s = t.to_str()
    print(hashlib.md5(s.encode()).hexdigest(), hashlib.md5(t.to_str(pretty=True).encode()).hexdigest(), str(t)[:400])
    t = Tokenizer.from_str(s)
    assert t.to_str() == s == pickle.loads(pickle.dumps(t)).to_str()
    for x in TEXTS:
        e = t.encode(x)
        show(repr(x), e)
        print(repr(t.decode(e.ids)), repr(t.decode(e.ids, skip_special_tokens=False)))
    h = hashlib.md5()
    for _ in range(400):
        x, y = ("".join(r.choice(POOL) for _ in range(r.randrange(30))) for _ in range(2))
        for e in t.encode_batch([x, (x, y)]) + t.encode_batch([x.split(" ")], is_pretokenized=True, add_special_tokens=False):
            h.update(repr((e.ids, e.tokens, e.offsets, e.type_ids, e.word_ids, e.special_tokens_mask, e.sequence_ids, t.decode(e.ids))).encode())
    print(h.hexdigest())
    t.enable_truncation(10, stride=1, strategy="longest_first", direction="right")
    t.enable_padding(length=12, pad_id=1, pad_token="<p>", direction="left")
    for e in t.encode_batch(TEXTS[2:6]) + [t.encode(TEXTS[3], TEXTS[4])]:
        show("cut", e)
    print(t.truncation, t.padding, hashlib.md5(t.to_str().encode()).hexdigest())
    t.no_truncation()
    t.enable_padding(pad_to_multiple_of=4)
    print([e.tokens for e in t.encode_batch_fast(TEXTS[:4])])
    print(type(t.normalizer), type(t.pre_tokenizer), type(t.post_processor), type(t.decoder), type(t.model), t.post_processor, t.decoder)

print("== parts")
for b in ("removed", "isolated", "merged_with_previous", "merged_with_next", "contiguous"):
    print([pre_tokenizers.Split(p, b, i).pre_tokenize_str("the-final--countdown, yes") for p in ("-", Regex(r"\w+(?=-)")) for i in (False, True)], pre_tokenizers.Punctuation(b).pre_tokenize_str("Hey!? you"))
for p in (pre_tokenizers.WhitespaceSplit(), pre_tokenizers.BertPreTokenizer(), pre_tokenizers.CharDelimiterSplit("n"), pre_tokenizers.FixedLength(5), pre_tokenizers.Metaspace("_", "first", False), pre_tokenizers.Digits()):
    print(p, p.pre_tokenize_str("Hey, man 123 \u00e8  n\u4e16"))
for n in (normalizers.NFKD(), normalizers.Prepend("x"), normalizers.Strip(right=False), normalizers.ByteLevel(), normalizers.Replace(Regex("[aeiou]+"), "*"), normalizers.BertNormalizer(strip_accents=False)):
    print(n, repr(n.normalize_str("  \u00c8 questa\u0301 \ufb01ne\x00 ")))
s = normalizers.Sequence([normalizers.NFC(), normalizers.Strip()])
s[1].left = False
s[0] = normalizers.Lowercase()
print(s, len(s), s[1].right, tried(lambda: s[4]), tried(s.__setitem__, 0, s))


class Custom:
    def normalize(self, n):
        n.replace("a", "AA")
        n.filter(lambda c: c != "x")

    def split(self, i, n):
        return n.split(",", "removed")

    def pre_tokenize(self, p):
        p.split(self.split)
        p.normalize(lambda n: n.uppercase())

    def decode_chain(self, tokens):
        return [x + "." for x in tokens]


t = Tokenizer(models.WordLevel({"?": 0, "AAB": 1, "C": 2}, "?"))
t.normalizer, t.pre_tokenizer, t.decoder = normalizers.Normalizer.custom(Custom()), pre_tokenizers.PreTokenizer.custom(Custom()), decoders.Decoder.custom(Custom())
show("custom", t.encode("xabx,c,,d"))
print(t.decode([1, 2]), tried(t.to_str))
e = made["bert"].encode("Hello running world", "tokens!")
print([e.word_to_tokens(i) for i in range(4)], [e.char_to_token(i) for i in range(12)], [e.token_to_chars(i) for i in range(len(e))], e.char_to_word(2, 1), e.word_to_chars(0, sequence_index=1), e)
ids = made["llama2"].encode("Hi \U0001f600 \u4e16 world").ids
d = DecodeStream(skip_special_tokens=True)
print([d.step(made["llama2"], i) for i in ids])


async def later():
    a, b = await asyncio.gather(made["bert"].async_encode("hello world"), made["bert"].async_encode_batch(["a", ("b", "c")]))
    print(a.tokens, [x.ids for x in b], await made["bert"].async_decode_batch([a.ids]))


asyncio.run(later())
with tempfile.TemporaryDirectory() as folder:
    for name in ("gpt2", "bert", "t5", "words"):
        t = made[name]
        files = t.model.save(folder, name)
        t.save(folder + "/tokenizer.json")
        print([os.path.basename(f) for f in files], Tokenizer.from_file(folder + "/tokenizer.json").to_str() == t.to_str())
    m = models.BPE.from_file(folder + "/gpt2-vocab.json", folder + "/gpt2-merges.txt")
    print([x.as_tuple() for x in m.tokenize("hello")], [x.value for x in models.WordPiece.from_file(folder + "/bert-vocab.txt").tokenize("walking")])
b = BertWordPieceTokenizer(numbered(WORDPIECE))
print(b, b.encode("Hello THE token", "x").tokens, b.decode([2, 30, 31, 3]))
t = made["words"]
for f in (lambda: t.encode(3), lambda: t.encode(["a"]), lambda: t.encode_batch([("a", "b", "c")]), lambda: t.encode("\ud800"), lambda: t.decode([-1]), lambda: t.add_tokens([3]), lambda: t.enable_truncation(3, stride=3), lambda: t.enable_padding(direction="up"), lambda: Tokenizer.from_str("{}"), lambda: Tokenizer.from_str('{"model": {"type": "WordLevel", "vocab": {}}}'), lambda: Regex("(a"),
          lambda: models.BPE({"a": 0}, [("a", "b")]), lambda: models.BPE({"a": "b"}, []), lambda: processors.TemplateProcessing("$A x"), lambda: normalizers.Normalizer(), lambda: pre_tokenizers.Metaspace("__"), lambda: pre_tokenizers.Split(3, "removed"), lambda: pre_tokenizers.Split(" ", "x")):
    print(tried(f))

import io
import token
import tokenize

SRC = '''# coding: utf-8
import os  # note
def f(a, *b, c=0x1F, **d) -> "é":
    """two
    lines"""
    if a != 1_000.5e-3j and b"x" or R'\\d':
\treturn
    x = [1,
         2, \\
         3]
    y = f"{a!r:>{c}} {{}} {b=}" f\'\'\'
  {x}\'\'\'
    π = a ** 2 // 3; z := ...

class C: pass'''
SRC = SRC.replace("\treturn", "        return")
for t in tokenize.generate_tokens(io.StringIO(SRC).readline):
    print(token.tok_name[t.type], token.tok_name[t.exact_type], repr(t.string), t.start, t.end, repr(t.line))
toks = list(tokenize.tokenize(io.BytesIO(SRC.encode()).readline))
print(toks[0], len(toks))
print(tokenize.untokenize(toks).decode() == SRC + "\n" or tokenize.untokenize(toks).decode() == SRC)
print(tokenize.untokenize([(t.type, t.string) for t in toks if t.type != tokenize.COMMENT])[:60])
for bad in ("(1,", "'abc", '"""abc\n', "if x:\n    a\n  b\n", "a \\ b", "0b12", "x = 5 $ 3", "f'{a", "1__0", "if x:\n\ta\n        b\n", "\x01"):
    try:
        print([t.string for t in tokenize.generate_tokens(io.StringIO(bad).readline)])
    except (tokenize.TokenError, SyntaxError) as e:
        print(type(e).__name__, e, getattr(e, "lineno", None))
print(tokenize.detect_encoding(io.BytesIO(b"# -*- coding: latin-1 -*-\n").readline), tokenize.NAME, tokenize.OP, tokenize.N_TOKENS, tokenize.LPAR == token.LPAR)

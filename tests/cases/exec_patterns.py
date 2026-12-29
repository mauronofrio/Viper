# compile(): what it refuses in the patterns of `match`, and where it says so.
def check(*cases, subject="..."):
    text = f"match {subject}:\n" + "".join(f"    case {c}:\n        pass\n" for c in cases)
    try: compile(text, "<test>", "exec")
    except SyntaxError as e: print(" / ".join(cases), "->", e.msg, (e.lineno, e.offset, e.end_lineno, e.end_offset))
    else: print(" / ".join(cases), "-> ok")


for c in ('"a" | a', "[a, [b] | [c] | [d]]", "a | 'a'", "[a] | [a]", "[a, b] | [b, a]", "[a, a] | [a, b]", "Class(a=_, a=_)", "Class(a=_, b=_, a=1)", "0+0", "{0+0: _}", "0+0j", "-1-2.5j", "0j+0", "0j+0j", "{0j+0: _}", "{0j+0j: _}", "0 + 0j + 0", "-0j+1", "1+-1j",
          '{**rest, "key": value}', '{"first": first, **rest, "last": last}', "{**_}", "{**rest}", '{"a": 1, **rest,}', "42 as _", "42 as a.b", "42 as 5", "(*x)", "(*x,)", "[*x]", "*x", "*x,", '{f"": _}', "a, a", '{"k": a, "l": a}', "MyClass(x, x)", "MyClass(x=x, y=x)", "MyClass(x, y=x)", "a as a",
          "[a, *a]", "{'x': a, **a}", "a as b", "[_ as x, x]", "*a, b, *c, d, *e", "a, *b, c, *d, e", "*_, 1, *_", 'f""', 'f"{x}"', "x | [_ as x] if x", "_ | _", "(_ as x) | [x]", "_ | _ if y", "(None | _) | _", "_ | (True | False)", "None | _", "[_ | 1]", "[(x | 1)]", "[1 | x]",
          '{"a": _, "a": _}', "{0: _, False: _}", "{0: _, 0.0: _}", "{0: _, -0: _}", "{0: _, 0j: _}", "{None: 1, None: 2}", "{1+1j: 1, 1+1j: 2}", "{a.b: 1, a.b: 2}", "{'a': 1, b'a': 2}", "{'a' 'b': 1, 'ab': 2}", "{a: 1}", "{1: a, 1: a}", "C(a, a=1, b)", "C(x.y)", "C(a.b=1)", "-a", "-'a'", "1 + a", "a.b as c", "a + 1", "a()", "a()()", "()", "[]", "{}", "a.b.c", "a.b(1)",
          "0 * 0j", "0j / 0", "-0j % 0", "0 ** 0j", "a b", "1 2", "lambda: 1", "not a", "a[0]", "True.x", "None()", "...", "x := 1", "[a if b]"): check(c)
check("x", "y"); check("x", "[x] if x"); check("x", "_"); check("_", "None"); check("x if y", "_"); check("1 | x", "_"); check("(x)", "_"); check("[x]", "[x]", "x"); check("_ as z", "1"); check("x", "x", subject="42")
for text in ("match x:\n    case 1:\n        break\n", "for a in b:\n    match x:\n        case 1:\n            continue\n", "match x:\ncase 1:\n    pass\n", "match x:\n    pass\n", "match x:\n    case 1:\n    pass\n", "match = 1\ncase = 2\nmatch.x if 0 else match\n", "match(1)\n", "match (1):\n    case (1): y = 1\n", "match x, y:\n    case 1, 2: pass\n", "match *x, y:\n    case 1, 2: pass\n", "match *x:\n    case 1: pass\n"):
    try: compile(text, "<test>", "exec"); print(repr(text), "ok")
    except SyntaxError as e: print(repr(text), type(e).__name__, e.msg, (e.lineno, e.offset))

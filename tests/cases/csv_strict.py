import csv, io, random
def show(f, *a, **k):
    try: r = f(*a, **k)
    except Exception as e: print(type(e).__name__, e); return
    print(repr(r))
def rd(text, **k): return list(csv.reader(io.StringIO(text, newline=""), **k))
for t in ('a,"b"c,d\n', 'a,"b', 'a,"b\n', '"a""b",c\n', 'a"b,c\n', '"a" ,b\n', 'a\\', 'a\\\n', '"a\\"b"\n', "a\rb\n", "a\r\nb\r", "\n\n", ",\n", '""\n', ' "a", b\n', "a\0b\n"):
    for k in ({}, {"strict": True}, {"escapechar": "\\"}, {"escapechar": "\\", "strict": True}, {"doublequote": False}, {"skipinitialspace": True}, {"quoting": csv.QUOTE_NONE}, {"quoting": csv.QUOTE_NONNUMERIC}, {"quoting": csv.QUOTE_STRINGS}, {"quoting": csv.QUOTE_NOTNULL}):
        print(repr(t), k, end=" "); show(rd, t, **k)
print(csv.field_size_limit()); show(rd, "x" * 131072 + "\n" and "x" * 131073); old = csv.field_size_limit(5); print(old); show(rd, "12345,1\n"); show(rd, "123456\n"); show(rd, '"12345\n6"\n'); csv.field_size_limit(old)
show(csv.field_size_limit, "5"); show(csv.field_size_limit, 5.0); show(csv.field_size_limit, 1, 2)
for k in ({"delimiter": ""}, {"delimiter": ",,"}, {"delimiter": 5}, {"delimiter": None}, {"delimiter": "\n"}, {"delimiter": " ", "skipinitialspace": True}, {"quotechar": ""}, {"quotechar": "ab"}, {"quotechar": None}, {"quotechar": None, "quoting": csv.QUOTE_NONE}, {"quotechar": ","}, {"escapechar": "ab"}, {"escapechar": ","},
          {"lineterminator": None}, {"lineterminator": 5}, {"quoting": 9}, {"quoting": "x"}, {"quoting": None}, {"nothing": 1}, {"dialect": "nope"}, {"doublequote": 0}, {"strict": 1}, {"quotechar": "\r"}, {"escapechar": "\n"}, {"dialect": 5}):
    print(k, end=" "); show(rd, "a,b\n", **k)
class D(csv.Dialect): delimiter = ";"; quotechar = "'"; quoting = csv.QUOTE_MINIMAL; lineterminator = "\n"
show(rd, "a;'b;c'\n", dialect=D); show(rd, "a;b\n", dialect=D()); show(rd, "a:b\n", dialect=D, delimiter=":")
class Bad(csv.Dialect): delimiter = ";;"
show(Bad); r = csv.reader([], strict=True); d = r.dialect; print(d.strict, d.delimiter, d.quotechar, d.escapechar, d.quoting, d.lineterminator.encode(), d.doublequote, d.skipinitialspace)
def wr(rows, **k): f = io.StringIO(newline=""); w = csv.writer(f, **k); n = [w.writerow(x) for x in rows]; return n, f.getvalue()
rows = [["a", 1, 2.5, None, ""], ["b,c", 'd"e', "f\ng", " h", "\r"], [""], [None], [], ["\\"], "xy", (True, 1e300)]
for k in ({}, {"quoting": csv.QUOTE_ALL}, {"quoting": csv.QUOTE_NONNUMERIC}, {"quoting": csv.QUOTE_NONE}, {"quoting": csv.QUOTE_NONE, "escapechar": "\\"}, {"quoting": csv.QUOTE_STRINGS}, {"quoting": csv.QUOTE_NOTNULL}, {"doublequote": False}, {"doublequote": False, "escapechar": "\\"}, {"delimiter": " ", "skipinitialspace": True}, {"lineterminator": "!"}, {"escapechar": "\\"}):
    for x in rows: print(k, x, end=" "); show(wr, [x], **k)
show(wr, [5]); show(csv.writer, 5); show(lambda: csv.writer(io.StringIO()).writerows(5)); show(lambda: rd(None) if 0 else list(csv.reader([b"a"]))); show(lambda: list(csv.reader([5]))); show(csv.reader, 5)
r = csv.reader(["a,\"b\n", "c\"\n", "d\n"]); print(next(r), r.line_num, next(r), r.line_num)
for name in ("excel", "unix", 5): show(csv.get_dialect, name) if name == 5 else print(csv.get_dialect(name).delimiter)
show(csv.unregister_dialect, "no"); show(csv.register_dialect, 5); show(csv.register_dialect, "x", 5); csv.register_dialect("p", delimiter="|"); print(sorted(csv.list_dialects())); show(rd, "a|b\n", dialect="p")
q = random.Random(4)
for i in range(1500):
    t = "".join(q.choice('ab,"\\\r\n \'1.') for _ in range(q.randrange(1, 14))); k = {}
    if q.random() < .5: k["strict"] = True
    if q.random() < .4: k["escapechar"] = "\\"
    if q.random() < .3: k["doublequote"] = False
    if q.random() < .3: k["skipinitialspace"] = True
    k["quoting"] = q.randrange(6); print(i, end=" "); show(rd, t, **k)

import codecs, hashlib, random
names = "iso2022_jp iso2022_jp_1 iso2022_jp_2 iso2022_jp_3 iso2022_jp_2004 iso2022_jp_ext iso2022_kr hz".split()
for n in names:
    diff, good = [], 0
    h = hashlib.md5()
    for c in [*range(0x80, 0xD800), *range(0xE000, 0x10000), *range(0x20000, 0x2A700)]:
        try: b = chr(c).encode(n)
        except UnicodeEncodeError: continue
        good += 1
        h.update(b"%d:%s;" % (c, b))
    print(n, "chars", good, h.hexdigest())
    r = random.Random(7); h = hashlib.md5(); marks = [b"\x1b$B", b"\x1b(B", b"\x1b$@", b"\x1b(J", b"\x1b(I", b"\x1b$(D", b"\x1b$(O", b"\x1b$(P", b"\x1b$(Q", b"\x1b$A", b"\x1b$(C", b"\x1b.A", b"\x1b.F", b"\x1bN", b"\x1b$)C", b"\x0e", b"\x0f", b"~{", b"~}", b"~~", b"~\n", b"\n", b"\x1b&@\x1b$B", b"\x1b", b"\x1b[31m", b"\x90"]
    for k in range(700):
        b = b"".join(r.choice(marks) if r.random() < .3 else bytes((r.randrange(0x20, 0x7F),)) * 1 for _ in range(r.randrange(1, 14)))
        for er in ("strict", "replace", "ignore", "backslashreplace"):
            try: t = b.decode(n, er)
            except UnicodeDecodeError as e: t = f"{e.start} {e.end} {e.reason} {e.encoding}"
            h.update(t.encode("utf-8", "surrogatepass"))
        d = codecs.getincrementaldecoder(n)("replace"); out = ""
        for i in range(0, len(b), 3): out += d.decode(b[i:i + 3])
        out += d.decode(b"", True); h.update(out.encode())
    print(n, "decode", h.hexdigest())
    h = hashlib.md5(); pool = "abc\n¥‾日本語ひらかカキ゚アｱｲ한국中国丂α€é𠂉\\＼～"
    for k in range(400):
        s = "".join(r.choice(pool) for _ in range(r.randrange(1, 9)))
        for er in ("strict", "replace", "ignore", "backslashreplace", "xmlcharrefreplace"):
            try: b = s.encode(n, er)
            except UnicodeEncodeError as e: b = f"{e.start} {e.end} {e.reason} {e.encoding}".encode()
            h.update(b)
        c = codecs.getincrementalencoder(n)("ignore"); o = b"".join(c.encode(x) for x in s) + c.encode("", True); h.update(o)
    print(n, "encode", h.hexdigest())
for s in ("~~", "日~", "日\n", "~", "a~日~b"):
    for er in ("strict", "replace"): print(s.encode("hz", er))
for er in ("strict", "replace", "ignore", "backslashreplace", "xmlcharrefreplace"):
    for s in ("한", "日한日", "日é", "é日"):
        try: print(er, s, s.encode("hz", er))
        except UnicodeError as e: print(e)
c = codecs.getincrementalencoder("hz")("ignore"); print(c.encode("日"), c.encode("~"), c.encode("한"), c.encode("本"), c.encode("", True), c.encode("本"))
import io
from email.mime.text import MIMEText
from email.header import Header, decode_header
import email
m = MIMEText("こんにちは", "plain", "iso-2022-jp"); m["Subject"] = Header("日本語の件名", "iso-2022-jp"); print(m.as_string())
b = email.message_from_string(m.as_string()); print(b.get_payload(decode=True).decode(b.get_content_charset()), decode_header(b["Subject"]))
f = io.TextIOWrapper(io.BytesIO(), encoding="iso2022_jp", newline=""); f.write("日"); f.write("本\nabc 語"); f.flush(); print(f.buffer.getvalue()); f.seek(0); print(f.read(1), f.read(2) == "本\n", f.read())
d = codecs.getincrementaldecoder("iso2022_kr")(); print(d.decode(b"\x1b$)C\x0eG"), d.getstate()[0], d.decode(b"Q\x0f"))

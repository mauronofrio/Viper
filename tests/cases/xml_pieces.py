# Documents that arrive in pieces: what is reported and when, and hostile ones that must not take forever.
import random, time
from xml.parsers import expat
from xml.etree import ElementTree as ET


def events(data, size, defer=None):
    p = expat.ParserCreate(); out = []; p.buffer_text = False
    if defer is not None: p.SetReparseDeferralEnabled(defer)
    for n in ("StartElementHandler", "EndElementHandler", "CharacterDataHandler", "CommentHandler", "ProcessingInstructionHandler", "StartCdataSectionHandler"):
        setattr(p, n, lambda *a, n=n: now.append((n[:3], *map(str, a))))
    for i in range(0, len(data), size):
        now = []; p.Parse(data[i:i + size]); out.append(now)
    now = []; p.Parse(b"", True); out.append(now); return p.GetReparseDeferralEnabled(), out


doc = b"<doc a='1'><!-- a comment that is long --><item name='some longer value'>text &amp; more</item><?pi data?><![CDATA[raw]]></doc>"
for size in (1, 2, 3, 7, 20, 64):
    print(size, *events(doc, size)); print(size, *events(doc, size, False))
r = random.Random(3)
for k in range(60):
    parts = [b"<r>"] + [r.choice((b"<a x='%s'/>", b"<!--%s-->", b"<b>%s</b>", b"<?p %s?>")) % (b"v" * r.choice((1, 5, 60, 900, 3000, 9000))) for _ in range(r.randrange(1, 9))] + [b"</r>"]
    size = r.choice((5, 50, 333, 1024, 2000, 5000)); _, out = events(b"".join(parts), size)
    print(k, size, [(i, [(e[0], len(str(e))) for e in x]) for i, x in enumerate(out) if x])
p = ET.XMLPullParser(("start", "end")); shown = []
for c in ("<a", ">", "<b ", "x='1'", "/>", "</a>"): p.feed(c); shown.append([(e, x.tag) for e, x in p.read_events()])
print(shown); p.flush(); print([(e, x.tag) for e, x in p.read_events()]); p.close()

t = time.time(); N = 20000; big = b"v" * 1500000
def many(data, size=0):
    p = expat.ParserCreate(); got = []; p.StartElementHandler = lambda n, a: got.append(len(a))
    try:
        for i in range(0, len(data), size or len(data)): p.Parse(data[i:i + (size or len(data))])
        p.Parse(b"", True)
    except expat.ExpatError as e: return str(e)
    return got
names = b" ".join(b'x%d="1"' % i for i in range(N)); decl = b" ".join(b'x%d NMTOKEN "1"' % i for i in range(N))
print(many(b"<a " + names + b"/>"), many(b"<a " + names + b' x5="2"/>')[:20], many(b"<!DOCTYPE a [<!ATTLIST a " + decl + b">]><a " + names + b"/>"))
for a, b in ((b'<a x="', b'"/>'), (b"<a><!--", b"--></a>"), (b"<a><?p ", b"?></a>"), (b'<!DOCTYPE a [<!ENTITY e "', b'">]><a/>')): print(many(a + big + b, 200))
print("fast", time.time() - t < 6)

e = ET.Element("a")                      # the address is written as for every other object
print(len(repr(e)) == len("<Element 'a' at >") + len(object.__repr__(e).partition(" at ")[2]) - 1)

"""lxml: its modules written in Cython, on libxml2 and libxslt, whose own messages depend on their version and are not shown."""
import io, re, copy, pickle
from lxml import etree, objectify, html
from lxml.builder import E, ElementMaker
from lxml.cssselect import CSSSelector
def t(name, f):
    try: r = f()
    except Exception as e: r = (type(e).__mro__[0].__name__, str(e))
    print(name, re.sub(r"0x[0-9a-f]+", "0x", repr(r)))
def kind(f):
    try: return f()
    except etree.LxmlError as e: return type(e).__name__, isinstance(e, etree.Error), len(e.error_log) > 0
X = b"""<?xml version="1.0" encoding="utf-8"?><r xmlns:n="urn:n" a="1"><!-- c --><?pi data?><n:x>caff\xc3\xa8</n:x><y k="v">t1<z/>t2</y><y k="w"/></r>"""
root = etree.fromstring(X)
t("iter", lambda: [str(e.tag)[:12] for e in root.iter()])
t("xpath", lambda: root.xpath("//y/@k")); t("xpath2", lambda: [(type(x).__name__, x.is_attribute, x.getparent().tag, x.attrname) for x in root.xpath("//y/@k")])
t("xpath3", lambda: root.xpath("string(//n:x)", namespaces={"n": "urn:n"})); t("xpath4", lambda: root.xpath("count(//y)")); t("xpath5", lambda: kind(lambda: root.xpath("//y["))); t("xpath6", lambda: kind(lambda: root.xpath("//q:y"))); t("xptext", lambda: [(x, x.is_text, x.is_tail) for x in root.xpath("//text()")])
t("find", lambda: (root.find("y").attrib, root.findall("y")[1].get("k"), root.findtext("{urn:n}x"), root.find("no"), root.findall(".//z")))
t("ser", lambda: etree.tostring(root, encoding="unicode")); t("ser2", lambda: etree.tostring(root, pretty_print=True, xml_declaration=True, encoding="iso-8859-1")); t("c14n", lambda: etree.tostring(root, method="c14n")); t("text", lambda: etree.tostring(root, method="text", encoding="utf8"))
t("bad", lambda: kind(lambda: etree.fromstring("<a><b></a>"))); t("bad2", lambda: kind(lambda: etree.fromstring(""))); t("tagname", lambda: etree.Element("1 a")); t("none", lambda: etree.fromstring(None))
def err():
    try: etree.fromstring("<a>\n<b></a>")
    except etree.XMLSyntaxError as e: return e.lineno, e.code, isinstance(e, SyntaxError), e.error_log[-1].domain_name
t("err", err)
def build():
    r = etree.Element("root", {"b": "2"}, a="1", nsmap={None: "urn:d"}); c = etree.SubElement(r, "c"); c.text = "é<&>"; c.tail = "T"; r.insert(0, etree.Comment("hey")); r.append(etree.ProcessingInstruction("p", "q")); r.set("z", "3"); del r.attrib["a"]; r[1].addnext(etree.Element("d")); r.remove(r[-1]); return etree.tostring(r), len(r), r.nsmap, r.items(), r.index(c), c.getnext().tag, c.getprevious(), c in r, r[0:2]
t("build", build)
t("copy", lambda: etree.tostring(copy.deepcopy(root)) == etree.tostring(root))
t("iterparse", lambda: [(ev, el if isinstance(el, tuple) else el.tag) for ev, el in etree.iterparse(io.BytesIO(X), events=("start", "end", "start-ns"))])
t("tree", lambda: (etree.parse(io.BytesIO(X)).docinfo.encoding, etree.parse(io.BytesIO(X)).getroot().tag, etree.ElementTree(root).getpath(root[4][0]), etree.parse(io.BytesIO(X)).docinfo.xml_version))
class Tgt:
    def __init__(self): self.ev = []
    def start(self, tag, attrib): self.ev.append(("s", tag, dict(attrib)))
    def end(self, tag): self.ev.append(("e", tag))
    def data(self, d): self.ev.append(d)
    def close(self): return self.ev
t("target", lambda: etree.XML(X, etree.XMLParser(target=Tgt())))
def feed():
    p = etree.XMLPullParser(events=("end",)); p.feed("<a><b/>"); r = [e.tag for _, e in p.read_events()]; p.feed("</a>"); return r + [e.tag for _, e in p.read_events()] + [p.close().tag]
t("feed", feed)
xsl = etree.XSLT(etree.XML("""<xsl:stylesheet version="1.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform"><xsl:param name="p"/><xsl:template match="/"><o><xsl:value-of select="$p"/><xsl:for-each select="//y"><i><xsl:value-of select="@k"/></i></xsl:for-each></o></xsl:template></xsl:stylesheet>"""))
t("xslt", lambda: str(xsl(root, p="'hey'"))); t("xslt2", lambda: xsl(root, p=etree.XSLT.strparam("a'b")).getroot()[0].tag)
xsd = etree.XMLSchema(etree.XML("""<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"><xs:element name="a" type="xs:integer"/></xs:schema>"""))
t("xsd", lambda: (xsd.validate(etree.XML("<a>5</a>")), xsd.validate(etree.XML("<a>x</a>")), [e.message for e in xsd.error_log])); t("xsd2", lambda: xsd.assertValid(etree.XML("<b/>")))
rng = etree.RelaxNG(etree.XML("""<element name="a" xmlns="http://relaxng.org/ns/structure/1.0"><zeroOrMore><element name="b"><text/></element></zeroOrMore></element>""")); t("rng", lambda: (rng(etree.XML("<a><b/></a>")), rng(etree.XML("<a><c/></a>")), rng.error_log.last_error.message))
t("dtd", lambda: (lambda d: (d.validate(etree.XML("<a><b/></a>")), d.validate(etree.XML("<b/>")), [e.name for e in d.iterelements()]))(etree.DTD(io.StringIO("<!ELEMENT a (b)><!ELEMENT b EMPTY>"))))
ns = etree.FunctionNamespace("urn:f"); ns["up"] = lambda ctx, s: "".join(s).upper() if isinstance(s, list) else s.upper()
t("extfn", lambda: root.xpath("f:up(string(//y))", namespaces={"f": "urn:f"}))
def boom(ctx): raise ValueError("boom")
ns["boom"] = boom; t("extfn2", lambda: root.xpath("f:boom()", namespaces={"f": "urn:f"}))
class My(etree.ElementBase):
    @property
    def nice(self): return "nice " + self.tag
def cls():
    p = etree.XMLParser(); p.set_element_class_lookup(etree.ElementDefaultClassLookup(element=My)); r = etree.XML("<q><w/></q>", p); return r.nice, r[0].nice, type(r[0]).__name__
t("cls", cls)
h = html.fromstring("<div class='a b'><p>One <b>two</b><p>Three<a href='/x'>l</a><br><form action=go><input name=i value=5><select name=s><option value=1 selected>1</select></form></div>")
t("html", lambda: html.tostring(h)); t("links", lambda: [l[1:] for l in h.iterlinks()]); t("css", lambda: [e.tag for e in h.cssselect("div.a p b, a[href]")]); t("sel", lambda: CSSSelector("p > a").path); t("forms", lambda: h.forms[0].form_values()); t("tc", lambda: h.text_content())
def ab(): h.make_links_absolute("http://e.com/"); return h.xpath("//a")[0].get("href")
t("abs", ab);
o = objectify.fromstring("<r><a>1</a><a>2.5</a><b>txt</b><c><d>true</d></c></r>")
t("obj", lambda: (o.a, o.a[1] + 1, o.b, o.c.d, bool(o.c.d), type(o.a).__name__, len(o.a), o.b.pyval, [x.text for x in o.a])); t("obj2", lambda: o.zz); t("dump", lambda: objectify.dump(o))
def oset(): o.n = 5; o.c.e = "x"; objectify.deannotate(o, cleanup_namespaces=True); return etree.tostring(o)
t("oset", oset)
t("E", lambda: etree.tostring(E.a(E.b("x", k="1"), "y"))); t("EM", lambda: etree.tostring(ElementMaker(namespace="urn:q", nsmap={"q": "urn:q"}).a()))
buf = io.BytesIO()
def xf():
    with etree.xmlfile(buf, encoding="utf-8") as f:
        f.write_declaration()
        with f.element("a", k="v"): f.write(etree.Element("b")); f.write("txt")
    return buf.getvalue()
t("xmlfile", xf)
t("qn", lambda: (etree.QName("{u}a").localname, etree.QName("u", "a").text, etree.QName(root[2]).namespace)); t("strip", lambda: (etree.strip_tags(root, "z"), etree.strip_elements(root, etree.Comment), etree.tostring(root))[2]); t("ws", lambda: root.getroottree().write(io.BytesIO())); t("ver", lambda: etree.LXML_VERSION[:2])
t("attrerr", lambda: root.nope); t("badset", lambda: root.set("a", 5)); t("ctrl", lambda: setattr(root, "text", "a\0b")); t("eventwalk", lambda: [(a, b.tag) for a, b in etree.iterwalk(etree.XML("<a><b/></a>"), events=("start", "end"))]); t("entity", lambda: etree.tostring(etree.Entity("amp"))); t("huge", lambda: len(etree.XML("<a>" + "<b/>" * 20000 + "</a>")))
import array, inspect, sys, tempfile
def big():
    e = etree.XML("<a><b0/><b1/><b2/></a>"); return [x.tag for x in e[1::sys.maxsize << 64]], [x.tag for x in e[::-(sys.maxsize << 64)]], [x.tag for x in e[-(1 << 70):1 << 70]]
t("big", big)
x = etree.XSLT(etree.XML('<xsl:stylesheet version="1.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform"><xsl:template match="/"><o>é</o></xsl:template></xsl:stylesheet>'))(etree.XML("<a/>"))
t("bytes", lambda: bytes(x)); t("ba", lambda: bytearray(x)); t("mv", lambda: bytes(memoryview(x)))
t("arr", lambda: etree.fromstring(array.array("B", b"<doc>t</doc>")).tag)
t("arr1", lambda: etree.fromstring(memoryview(b"<doc>t</doc>")).tag)
def tmp():
    with tempfile.TemporaryFile() as f:
        f.write(b"<a><b/></a>"); f.seek(0); return etree.parse(f).getroot().tag
t("tmp", tmp)
def two():
    with tempfile.TemporaryFile() as f:
        f.write(b"<a>" + b"<b/>" * 100000 + b"</a>"); f.seek(0)
        try: return len(etree.parse(f).getroot())
        finally: f.seek(0)
t("two", two)
t("sub", lambda: etree._ElementTree[int]); t("sub2", lambda: etree.ElementTree[int])
def g(a: etree.Element): pass
t("ann", lambda: inspect.get_annotations(g, eval_str=True) == {"a": etree.Element})
o = objectify.fromstring("<r><c1>x</c1></r>")
t("vars", lambda: list(vars(o))); t("dir", lambda: "c1" in dir(o)); t("dir2", lambda: "c1" in o.__dir__())
from lxml import isoschematron                      # it reads files of its own, which libxml2 opens
s = isoschematron.Schematron(etree.XML('<schema xmlns="http://purl.oclc.org/dsdl/schematron"><pattern id="p"><rule context="a"><assert test="@k">no k</assert></rule></pattern></schema>'))
t("schematron", lambda: (s.validate(etree.XML("<a k='1'/>")), s.validate(etree.XML("<a/>"))))
import threading
def work(n):
    for _ in range(50): out[n] = str(xsl(etree.XML(X), p=str(n)))
out = {}; ts = [threading.Thread(target=work, args=(n,)) for n in range(4)]; [x.start() for x in ts]; [x.join() for x in ts]
t("threads", lambda: sorted(out.items()))

import xml.etree.ElementTree as ET, xml.dom.minidom, xml.sax, xml.sax.handler, io, plistlib, xmlrpc.client, datetime
from xml.parsers import expat
def t(f):
    try: print(repr(f()))
    except Exception as e: print(type(e).__name__, e, getattr(e, "code", ""), getattr(e, "lineno", ""), getattr(e, "offset", ""), getattr(e, "position", ""))
NAMES = ["StartElementHandler", "EndElementHandler", "CharacterDataHandler", "CommentHandler", "ProcessingInstructionHandler", "StartNamespaceDeclHandler", "EndNamespaceDeclHandler", "StartCdataSectionHandler", "EndCdataSectionHandler", "XmlDeclHandler", "StartDoctypeDeclHandler", "EndDoctypeDeclHandler", "ElementDeclHandler", "AttlistDeclHandler", "EntityDeclHandler", "NotationDeclHandler", "UnparsedEntityDeclHandler", "SkippedEntityHandler", "ExternalEntityRefHandler", "DefaultHandler", "DefaultHandlerExpand", "NotStandaloneHandler"]
def events(doc, sep=None, only=None, step=0, ordered=False, buffer=False, prefixes=False, encoding=None):
    p = expat.ParserCreate(encoding, sep); out = []
    p.ordered_attributes, p.buffer_text, p.namespace_prefixes = ordered, buffer, prefixes
    def mk(n):
        def h(*a): out.append((n.replace("Handler", ""), *a, p.CurrentLineNumber, p.CurrentColumnNumber, p.CurrentByteIndex)); return 1
        return h
    for n in only or NAMES[:19]: setattr(p, n, mk(n))
    try:
        if step:
            for i in range(0, len(doc), step): p.Parse(doc[i:i + step], False)
            p.Parse(doc[:0], True)
        else: p.Parse(doc, True)
    except expat.ExpatError as e: out.append((str(e), e.code, e.lineno, e.offset, p.ErrorByteIndex))
    return out
def show(*a, **k): print(*events(*a, **k), sep="\n"); print("--")
show("<a><b x='1' y=\"2&amp;3 &#65;&#x42;\">hi &lt;there&gt;\nline2\r\nline3</b><!-- c --><?pi some data?><e/><![CDATA[a<b]]]></a>")
show('<?xml version="1.0" encoding="utf-8" standalone="yes"?>\n<r xmlns="urn:d" xmlns:p="urn:p" p:a="1" b="2"><p:c xmlns=""/></r>', " ")
show('<r xmlns:p="urn:p" p:a="1"><p:c/></r>', "|", ["StartElementHandler", "EndElementHandler"], prefixes=True, ordered=True)
show('<!DOCTYPE r PUBLIC "-//X//Y" "http://x/y.dtd" [\n<!ELEMENT r (a,(b|c+)?)*>\n<!ELEMENT m (#PCDATA|z)*><!ELEMENT e EMPTY><!ELEMENT y ANY><!ATTLIST r a CDATA "def" b (x|y) #REQUIRED c ID #IMPLIED d NMTOKENS #FIXED " q  w ">\n<!ENTITY e1 "text &#38; <b>in</b>"><!ENTITY e2 SYSTEM "f.txt"><!ENTITY e3 SYSTEM "g.gif" NDATA gif><!NOTATION gif PUBLIC "gifview"><!ENTITY % pe "x"><!-- c --><?p i?>\n]>\n<r b="x">&e1;&e2;&unk;</r>')
show('<!DOCTYPE r [<!ENTITY e "v">]><r a="&e;"><!-- c -->&e;</r>', None, ["DefaultHandler"]); show('<!DOCTYPE r [<!ENTITY e "v">]><r a="&e;"><!-- c -->&e;</r>', None, ["DefaultHandlerExpand", "CharacterDataHandler"])
show("<a>" + "xy\n" * 3 + "&amp;z</a>", None, ["CharacterDataHandler"], buffer=True); show("<a>h\u00e9llo \u20ac \U0001f600<b\u00e9/></a>", step=1)
for bad in ("", " ", "<a>", "<a></b>", "<a", "hello", "<a/>x", "<a/><b/>", "<a b=1/>", "<a b='1' b='2'/>", "<a>&foo;</a>", "<a>&#0;</a>", "<a><</a>", "<a>]]></a>", "<a b='<'/>", " <?xml version='1.0'?><a/>", "<a>\x01</a>", "<a>\n\n  <b>\n</a>", "<a><![CDATA[x</a>", "<!-- a -- b --><a/>", "<a:b/>", "<a xmlns:xml='x'/>", "<a xmlns:p=''/>", "<!DOCTYPE a [<!ENTITY x '&y;'><!ENTITY y '&x;'>]><a>&x;</a>", "<a b='1'c='2'/>", "<a>&amp</a>", "<!DOCTYPE a [<!ELEMENT a>]><a/>"):
    print(repr(bad), events(bad.encode(), "}")[-1])
show("<?xml version='1.0' encoding='iso-8859-1'?><a>\xe9</a>".encode("latin-1")); show("<?xml version='1.0' encoding='cp1252'?><a>\u20ac</a>".encode("cp1252")); show("<?xml version='1.0' encoding='utf-16'?><a>\u20ac</a>".encode("utf-16")); show("\ufeff<a>\u20ac</a>".encode("utf-8"))
r = ET.fromstring('<data xmlns:x="u:x"><country name="A &amp; B"><rank x:u="1">1</rank>tail</country><country name="C"/></data>')
print(r.tag, [c.attrib for c in r], r.find("country/rank").attrib, r[0][0].tail, [e.tag for e in r.iter()], len(r.findall(".//country[@name='C']"))); print(ET.tostring(r)); ET.indent(r); print(ET.tostring(r, encoding="unicode"))
t(lambda: ET.fromstring("<a><b></a>")); t(lambda: ET.fromstring("<a>&nbsp;</a>")); t(lambda: ET.fromstring("<!DOCTYPE a SYSTEM 'x'><a>&nbsp;</a>")); t(lambda: ET.fromstring(""))
t(lambda: events(b"<?xml version='1.0' encoding='nope'?><a/>"))
print([(e, x.tag if e in ("start", "end") else x if e != "comment" else x.text) for e, x in ET.iterparse(io.BytesIO(b"<a xmlns='z'><b>1</b><!--k--></a>"), ("start", "end", "start-ns", "end-ns", "comment"))])
p = ET.XMLPullParser(["end"]); p.feed("<a><b/>"); print([x.tag for _, x in p.read_events()]); p.feed("</a>"); p.close(); print([x.tag for _, x in p.read_events()])
tree = ET.parse(io.StringIO("<a><b k='v'>t</b></a>")); o = io.BytesIO(); tree.write(o, encoding="utf-8", xml_declaration=True); print(o.getvalue(), ET.canonicalize("<a z='1' b='2'><c/></a>"))
d = xml.dom.minidom.parseString("<!DOCTYPE r [<!ENTITY q 'w'>]><r a='1' xmlns:k='u:k'><!--c--><k:x>t&q;</k:x><![CDATA[cd]]><?p d?></r>")
print(d.toxml()); print(d.documentElement.toprettyxml(indent=" ")); print([n.nodeType for n in d.documentElement.childNodes], d.getElementsByTagNameNS("u:k", "x")[0].firstChild.data, d.doctype.name)
class H(xml.sax.ContentHandler):
    def startDocument(self): print("sd")
    def endDocument(self): print("ed")
    def startElement(self, n, a): print("se", n, dict(a), self._loc.getLineNumber(), self._loc.getColumnNumber())
    def endElement(self, n): print("ee", n)
    def characters(self, s): print("ch", repr(s))
    def processingInstruction(self, a, b): print("pi", a, b)
    def setDocumentLocator(self, l): self._loc = l
xml.sax.parseString(b"<a k='v'>x<b>y&amp;z</b>\n<?p q?></a>", H()); t(lambda: xml.sax.parseString("<a>", H()))
class N(xml.sax.ContentHandler):
    def startElementNS(self, n, q, a): print(n, q, dict(a))
q = xml.sax.make_parser(); q.setFeature(xml.sax.handler.feature_namespaces, 1); q.setContentHandler(N()); q.parse(io.StringIO("<a xmlns='u' xmlns:p='w' p:k='1'/>"))
x = {"a": 1, "b": [1.5, True, "s\u00e9"], "d": datetime.datetime(2020, 1, 2, 3, 4, 5), "e": b"bytes", "f": {}}
print(plistlib.dumps(x).decode()); print(plistlib.loads(plistlib.dumps(x)) == x, plistlib.loads(plistlib.dumps(x, fmt=plistlib.FMT_BINARY)) == x)
s = xmlrpc.client.dumps((1, "a<b", [1.5, None], {"k": True}), "m", allow_none=True); print(s); print(xmlrpc.client.loads(s)); t(lambda: xmlrpc.client.loads(xmlrpc.client.dumps(xmlrpc.client.Fault(4, "bad"), methodresponse=True)))
print(expat.ErrorString(4), expat.errors.XML_ERROR_SYNTAX, expat.errors.codes["mismatched tag"], expat.errors.messages[3], expat.model.XML_CTYPE_SEQ, expat.version_info > (2, 0), expat.native_encoding)
import array
print(ET.fromstring(array.array("B", b"<a>x</a>")).text, ET.fromstring(memoryview(b"<a>y</a>")).text)
try: ET.fromstring(5)
except TypeError as e: print(e)

from pathlib import Path, PurePosixPath
import xml.etree.ElementTree as ET, html.parser, queue
p = Path("pd") / "sub"; p.mkdir(parents=True, exist_ok=True); f = p / "a.tar.gz"; f.write_text("ciao\nè", encoding="utf-8")
print(f.name, f.stem, f.suffix, f.suffixes, f.parent.as_posix(), f.exists(), f.is_file(), p.is_dir(), f.read_text(encoding="utf-8"), f.with_suffix(".x").name, len(f.parts), f.stat().st_size > 5)
print(sorted(x.name for x in Path("pd").iterdir()), [x.as_posix() for x in sorted(Path("pd").rglob("*.gz"))], PurePosixPath("/a/b/../c").parts, PurePosixPath("/a/b").relative_to("/a"), PurePosixPath("a") < PurePosixPath("b"), repr(PurePosixPath("x")), Path("a") == Path("a"))
with f.open("rb") as h: print(h.read(4))
f.unlink(); p.rmdir(); Path("pd").rmdir(); print(Path("pd").exists())
r = ET.fromstring("<a x='1'><b>t</b><b/></a>") if False else ET.Element("a", x="1"); ET.SubElement(r, "b").text = "t<"; print(ET.tostring(r).decode(), [c.tag for c in r])
class P(html.parser.HTMLParser):
    def handle_starttag(self, t, a): print("S", t, a)
    def handle_data(self, d): print("D", repr(d))
    def handle_endtag(self, t): print("E", t)
P().feed("<p class='x'>hi &amp; <b>y</b></p>"); q = queue.Queue(); q.put(1); print(q.get(), q.empty())

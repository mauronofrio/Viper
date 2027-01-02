"""scrapy: crawlers against a server of their own on 127.0.0.1; selectors, loaders, pipelines, exporters."""
import os, tempfile; folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True); os.chdir(folder.name)
import json, sys, threading, gzip, zlib, os, logging
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
ITEMS = [(i, f"Thing {i}", i * 1.25, ["red", "blue", "green"][i % 3]) for i in range(1, 13)]
hits = []
class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def send(self, body, code=200, ctype="text/html; charset=utf-8", **h):
        if isinstance(body, str): body = body.encode()
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body)))
        for k, v in h.items(): self.send_header(k.replace("_", "-"), v)
        self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        p = self.path; hits.append((self.command, p.split("?")[0], self.headers.get("User-Agent")))
        if p == "/robots.txt": return self.send("User-agent: *\nDisallow: /private\n", ctype="text/plain")
        if p.startswith("/list"):
            n = int(p.partition("page=")[2] or 1); rows = ITEMS[(n - 1) * 5:n * 5]
            nxt = f'<a class="next" href="?page={n + 1}">next è</a>' if n * 5 < len(ITEMS) else ""
            return self.send(f"<html><head><title>Page {n} &amp; more</title></head><body>" + "".join(f'<div class="p" id="i{i}"><a href="/item/{i}">{t}</a><span class="price">€ {c:.2f}</span></div>' for i, t, c, k in rows) + nxt + '<a href="/private/x">no</a><a href="http://offsite.test/">off</a></body></html>')
        if p.startswith("/item/"):
            i, t, c, k = ITEMS[int(p[6:]) - 1]; body = f"<html><body><h1> {t} </h1><ul><li>{k}</li><li>size {i}</li></ul></body></html>".encode()
            return self.send(gzip.compress(body), Content_Encoding="gzip") if i % 2 else self.send(zlib.compress(body), Content_Encoding="deflate")
        if p == "/redirect": return self.send("", 302, Location="/latin", Set_Cookie="a=1; Path=/")
        if p == "/latin": return self.send(f"<meta charset=iso-8859-1><p>caff\xe8 {self.headers.get('Cookie')}</p>".encode("latin-1"), ctype="text/html")
        if p == "/refresh": return self.send('<html><head><meta http-equiv="refresh" content="0; url=/list?page=3"></head></html>')
        if p == "/json": return self.send(json.dumps({"a": [1, {"b": "è"}]}), ctype="application/json")
        if p == "/xml": return self.send("<?xml version='1.0'?><r xmlns:x='u'><x:e n='1'>one</x:e><e n='2'>two</e></r>", ctype="application/xml")
        if p == "/flaky": return self.send("busy", 503) if sum(h[1] == "/flaky" for h in hits) < 3 else self.send("<p>at last</p>")
        self.send("nothing", 404)
    def do_POST(self):
        b = self.rfile.read(int(self.headers["Content-Length"])); hits.append(("POST", self.path, None)); self.send(json.dumps({"got": b.decode(), "type": self.headers["Content-Type"]}), ctype="application/json")
srv = ThreadingHTTPServer(("127.0.0.1", 0), H); srv.daemon_threads = True; threading.Thread(target=srv.serve_forever, daemon=True).start(); B = f"http://127.0.0.1:{srv.server_port}"
import scrapy
from scrapy.crawler import CrawlerProcess
from scrapy.exceptions import DropItem
from scrapy.http import HtmlResponse, TextResponse, FormRequest, JsonRequest, Request, XmlResponse
from scrapy.linkextractors import LinkExtractor
from scrapy.loader import ItemLoader
from scrapy.selector import Selector
from scrapy.spiders import CrawlSpider, Rule
from itemloaders.processors import Compose, Join, MapCompose, TakeFirst
def say(*a, **k): print(*[str(x).replace(str(srv.server_port), "PORT") for x in a], **k)
class Thing(scrapy.Item):
    name = scrapy.Field(output_processor=TakeFirst()); price = scrapy.Field(); tags = scrapy.Field(output_processor=Join("|")); url = scrapy.Field()
class Loader(ItemLoader): default_item_class = Thing; default_input_processor = MapCompose(str.strip)
got = []
class Keep:
    def process_item(self, item, spider=None):
        if item.get("name") == "Thing 7": raise DropItem("no seven")
        got.append(dict(item)); return item
class ListSpider(scrapy.Spider):
    name = "list"; start_urls = [B + "/list"]; allowed_domains = ["127.0.0.1"]
    def parse(self, r):
        say("page", r.status, r.css("title::text").get(), r.xpath("count(//div)").get())
        for d in r.css("div.p"): yield r.follow(d.css("a")[0], self.item, cb_kwargs={"price": d.css(".price::text").re_first(r"[\d.]+")})
        yield from r.follow_all(css="a.next", callback=self.parse); yield r.follow("/private/x", self.never); yield Request("http://offsite.test/", self.never)
    def never(self, r): say("never", r.url)
    def item(self, r, price):
        l = Loader(response=r); l.add_css("name", "h1::text"); l.add_xpath("tags", "//li/text()"); l.add_value("price", price); l.add_value("url", r.url.replace(B, "")); yield l.load_item()
class Odd(scrapy.Spider):
    name = "odd"; custom_settings = {"ROBOTSTXT_OBEY": False, "RETRY_TIMES": 3}
    async def start(self):
        for p in ("/redirect", "/refresh", "/json", "/xml", "/flaky", "/none"): yield Request(B + p, getattr(self, "on_" + p[1:]), errback=self.bad)
        yield FormRequest(B + "/post", formdata={"a": "1", "b": ["x", "è"]}, callback=self.on_post); yield JsonRequest(B + "/post2", data={"k": [1]}, callback=self.on_post)
    def note(self, *a): got.append(("odd", *a))
    def on_redirect(self, r): self.note("redirect", r.url.replace(B, ""), r.encoding, r.css("p::text").get(), [x.replace(B, "") for x in r.meta["redirect_urls"]])
    def on_refresh(self, r): self.note("refresh", r.url.replace(B, ""), r.css("h1,title::text").get())
    def on_json(self, r): self.note("json", r.json(), r.jmespath("a[1].b").get())
    def on_xml(self, r): self.note("xml", type(r).__name__, r.xpath("//e/text()").getall(), r.xpath("//x:e/@n", namespaces={"x": "u"}).getall())
    def on_flaky(self, r): self.note("flaky", r.text, r.meta.get("retry_times"))
    def on_none(self, r): self.note("none?")
    def on_post(self, r): self.note("post", r.json())
    def bad(self, f): self.note("error", f.type.__name__, f.value.response.status)
class Crawl(CrawlSpider):
    name = "crawl"; start_urls = [B + "/list?page=2"]; rules = (Rule(LinkExtractor(allow=r"page=\d"), follow=True), Rule(LinkExtractor(allow=r"/item/\d+$", restrict_css="div.p"), callback="item"))
    def item(self, r): got.append(("crawl", r.url.replace(B, ""), r.meta["link_text"]))
if os.path.exists("out.jl"): os.remove("out.jl")
p = CrawlerProcess({"LOG_ENABLED": False, "ROBOTSTXT_OBEY": True, "USER_AGENT": "me/1", "TELNETCONSOLE_ENABLED": False, "ITEM_PIPELINES": {Keep: 1}, "RETRY_PRIORITY_ADJUST": 0, "DOWNLOAD_DELAY": 0, "FEEDS": {"out_%(name)s.jl": {"format": "jsonlines", "overwrite": True}, "out_%(name)s.csv": {"format": "csv", "overwrite": True}, "out_%(name)s.xml": {"format": "xml", "overwrite": True}}, **(json.loads(sys.argv[1]) if sys.argv[1:] else {})})
cs = [p.create_crawler(x) for x in (ListSpider, Odd, Crawl)]
for c in cs: p.crawl(c)
p.start()
for x in sorted(got, key=repr): say(x)
for c in cs:
    s = c.stats.get_stats(); say(c.spidercls.name, *[f"{k}={s[k]}" for k in sorted(s) if k.startswith(("item_", "downloader/re", "robots", "dupefilter", "retry", "offsite", "httperror", "finish_reason", "request_depth", "feedexport")) and "bytes" not in k], sep="\n  ")
for e in ("jl", "csv", "xml"):
    t = open(f"out_list.{e}", encoding="utf-8").read(); say(e, len(t)); print(*sorted(t.splitlines())[:4], sep="\n")
print(sorted(set(hits), key=repr))
r = HtmlResponse("http://h/a/b.html", body="<base href='/x/'><form id=f action=go method=post><input name=q value=1><select name=s><option value=a><option value=b selected></select><textarea name=t>hi</textarea><input type=submit name=ok value=OK></form><a href='c d?é=1' rel=nofollow>L <b>k</b></a><img src=i.png>".encode(), encoding="utf-8")
f = FormRequest.from_response(r, formid="f", formdata={"q": "new"}); print(f.url, f.method, f.body, f.headers.to_unicode_dict()); print(LinkExtractor().extract_links(r), LinkExtractor(tags="img", attrs="src", deny_extensions=()).extract_links(r)); print(r.urljoin("z"), r.css("a").attrib, r.follow("q").url)
s = Selector(text="<div a=1><p>x<!--c--></p><p class='k l'>y</p></div>"); print(s.css("p.k::text").getall(), s.xpath("//p[has-class('l')]").get(), s.css("div").attrib, s.re(r"<p>(\w)")); print(repr(s.css("p")))
q = Request("http://h/?b=2&a=1#f", headers={"X": "1"}, meta={"m": 1}, priority=3, dont_filter=True, cookies={"c": "d"}); from scrapy.utils.request import fingerprint, request_from_dict; print(fingerprint(q).hex(), {k: v for k, v in q.to_dict().items() if k != 'id'}, q.replace(url="http://h2/"), request_from_dict(q.to_dict()).url)
t = Thing(name="n"); print(t, sorted(t.fields), t.copy());
try: t["zz"] = 1
except KeyError as e: print(e)
try: Request("nope")
except ValueError as e: print(e)

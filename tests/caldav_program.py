"""caldav against a small CalDAV server of its own on 127.0.0.1."""
import datetime, re, sys, threading, uuid, warnings
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from xml.etree import ElementTree as ET
warnings.simplefilter("ignore")
D, C = "{DAV:}", "{urn:ietf:params:xml:ns:caldav}"
store = {"/cal/me/": {}}                              # calendar -> {name: text}
names = {"/cal/me/": "Home"}; etag = [0]; tags = {}; seen = []
class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def reply(self, code, body=b"", **h):
        self.send_response(code)
        for k, v in h.items(): self.send_header(k.replace("_", "-"), v)
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def multi(self, items):
        out = ['<?xml version="1.0" encoding="utf-8"?><d:multistatus xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav" xmlns:cs="http://calendarserver.org/ns/">']
        for href, props in items: out.append(f"<d:response><d:href>{href}</d:href><d:propstat><d:prop>{props}</d:prop><d:status>HTTP/1.1 200 OK</d:status></d:propstat></d:response>")
        self.reply(207, "".join(out + ["</d:multistatus>"]).encode(), Content_Type="application/xml; charset=utf-8", DAV="1, 3, calendar-access")
    def props(self, path, full=True):
        if path in store: return f"<d:resourcetype><d:collection/><c:calendar/></d:resourcetype><d:displayname>{names[path]}</d:displayname><cs:getctag>{etag[0]}</cs:getctag><c:supported-calendar-component-set><c:comp name=\"VEVENT\"/><c:comp name=\"VTODO\"/><c:comp name=\"VJOURNAL\"/></c:supported-calendar-component-set><d:current-user-principal><d:href>/me/</d:href></d:current-user-principal><c:calendar-home-set><d:href>/cal/</d:href></c:calendar-home-set>"
        if path in ("/", "/me/", "/cal/"): return "<d:resourcetype><d:collection/></d:resourcetype><d:displayname>Ann</d:displayname><d:current-user-principal><d:href>/me/</d:href></d:current-user-principal><c:calendar-home-set><d:href>/cal/</d:href></c:calendar-home-set><c:calendar-user-address-set><d:href>mailto:me@example.org</d:href></c:calendar-user-address-set>"
        base, name = path.rsplit("/", 1); return f'<d:getetag>"{tags[path]}"</d:getetag>' + ("<c:calendar-data>" + store[base + "/"][name].replace("&", "&amp;").replace("<", "&lt;") + "</c:calendar-data>" if full else "")
    def do(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0)); p = self.path; m = self.command; base, name = p.rsplit("/", 1); base += "/"
        seen.append((m, p if p.endswith("/") else base + "*", self.headers.get("Depth"), (self.headers.get("Authorization") or "")[:6]))
        if not self.headers.get("Authorization"): return self.reply(401, b"no", WWW_Authenticate='Basic realm="x"')
        if m == "OPTIONS": return self.reply(200, DAV="1, 3, calendar-access", Allow="PROPFIND, REPORT")
        if m == "PROPFIND":
            kids = [x for x in store if x != p and x.startswith(p)] if self.headers.get("Depth") == "1" else []
            if p in store and self.headers.get("Depth") == "1": kids = [p + n for n in store[p]]
            if p not in store and p not in ("/", "/me/", "/cal/") and name not in store.get(base, ()): return self.reply(404)
            return self.multi([(x, self.props(x, False)) for x in [p, *sorted(kids)]])
        if m == "MKCALENDAR":
            t = ET.fromstring(body); store[p] = {}; names[p] = t.findtext(f".//{D}displayname"); return self.reply(201)
        if m == "PROPPATCH":
            names[p] = ET.fromstring(body).findtext(f".//{D}displayname") or names[p]; return self.multi([(p, "<d:displayname/>")])
        if m == "PUT":
            new = name not in store[base]; etag[0] += 1; store[base][name] = body.decode(); tags[p] = f"e{etag[0]}"; return self.reply(201 if new else 204, ETag=f'"{tags[p]}"')
        if m == "GET":
            if name not in store.get(base, ()): return self.reply(404)
            return self.reply(200, store[base][name].encode(), Content_Type="text/calendar; charset=utf-8", ETag=f'"{tags[p]}"')
        if m == "DELETE":
            if p in store: del store[p]
            elif name in store.get(base, ()): del store[base][name]
            else: return self.reply(404)
            return self.reply(204)
        if m == "REPORT":
            t = ET.fromstring(body); hrefs = [x.text for x in t.iter(D + "href")]
            if t.tag.endswith("multiget"): return self.multi([(x, self.props(x)) for x in hrefs])
            kind = [x.get("name") for x in t.iter(C + "comp-filter")]; r = t.find(f".//{C}time-range"); found = []
            for n, text in sorted(store[p].items()):
                if len(kind) > 1 and f"BEGIN:{kind[1]}" not in text: continue
                s = re.search(r"DTSTART[^:]*:(\d{8}T?\d*)", text)
                if r is not None and s and "RRULE" not in text and not (r.get("start", "0") <= s[1] < r.get("end", "9")): continue
                found.append((p + n, self.props(p + n)))
            return self.multi(found)
        self.reply(501)
    do_OPTIONS = do_PROPFIND = do_MKCALENDAR = do_PROPPATCH = do_PUT = do_GET = do_DELETE = do_REPORT = do
srv = ThreadingHTTPServer(("127.0.0.1", 0), H); srv.daemon_threads = True; threading.Thread(target=srv.serve_forever, daemon=True).start()
port = srv.server_port
def clean(x): return re.sub(r"[0-9a-f]{8}-[0-9a-f-]{27}", "UUID", str(x).replace(str(port), "PORT"))
import caldav
from caldav.lib.error import NotFoundError, AuthorizationError
from caldav.lib.url import URL
from caldav.elements import dav, cdav, ical
import icalendar
print(caldav.__version__)
with caldav.DAVClient(url=f"http://127.0.0.1:{port}/", username="ann", password="pw") as client:
    me = client.principal(); print(clean(me.url), type(me).__name__, clean(me.calendar_home_set.url))
    for c in me.calendars(): print(clean(c.url), c.get_display_name() if hasattr(c, "get_display_name") else c.name)
    cal = me.make_calendar(name="Work", cal_id="work"); print(clean(cal.url), cal.get_properties([dav.DisplayName()]))
    u = datetime.timezone.utc; T = lambda d, h=9: datetime.datetime(2024, 5, d, h, tzinfo=u)
    e = cal.save_event(dtstart=T(1), dtend=T(1, 10), summary="Meeting <&> è", location="Room", uid="ev-1", description="a, b; c"); print(clean(e.url), e.id)
    cal.save_event(dtstart=T(3), dtend=T(3, 11), summary="Daily", rrule={"FREQ": "DAILY", "COUNT": 4}, uid="ev-2")
    cal.save_event("""BEGIN:VCALENDAR\nVERSION:2.0\nPRODID:-//x//y//EN\nBEGIN:VEVENT\nUID:ev-3\nDTSTAMP:20240101T000000Z\nDTSTART;VALUE=DATE:20240510\nDTEND;VALUE=DATE:20240512\nSUMMARY:Trip\nEND:VEVENT\nEND:VCALENDAR\n""")
    t = cal.save_todo(summary="Pay", due=datetime.date(2024, 5, 20), uid="td-1", priority=3); cal.save_todo(summary="Call", uid="td-2"); cal.save_journal(dtstart=datetime.date(2024, 5, 2), summary="Diary", uid="jo-1")
    def brief(o):
        c = o.icalendar_component; return [o.__class__.__name__, *(f"{k}={c[k].to_ical().decode() if hasattr(c[k], 'to_ical') else c[k]}" for k in ("UID", "SUMMARY", "DTSTART", "DTEND", "DUE", "STATUS", "RECURRENCE-ID") if k in c)]
    for what, q in (("events", lambda: cal.events()), ("todos", lambda: cal.todos()), ("range", lambda: cal.search(start=T(1, 0), end=T(6, 0), event=True)), ("expand", lambda: cal.search(start=T(4, 0), end=T(6, 0), event=True, expand=True)), ("summary", lambda: cal.search(event=True, summary="Trip")), ("journals", lambda: cal.journals())):
        try: print(what, *sorted(map(brief, q())), sep="\n  ")
        except Exception as x: print(what, type(x).__name__, clean(x)[:300])
    e = cal.event_by_uid("ev-1") if hasattr(cal, "event_by_uid") else cal.get_event_by_uid("ev-1"); e.load()
    with e.edit_icalendar_instance() if hasattr(e, "edit_icalendar_instance") else e.edit_icalendar_component() as c: (c.walk("VEVENT")[0] if c.name == "VCALENDAR" else c)["SUMMARY"] = "Changed"
    e.save(); print(brief(cal.event_by_uid("ev-1"))); print(e.data.replace("\r", "").split("DTSTAMP")[0], e.get_duration())
    t.complete(); print(brief(t), [brief(x) for x in cal.todos()], len(cal.todos(include_completed=True)))
    cal.set_properties([dav.DisplayName("Job")]); print(cal.get_properties([dav.DisplayName()]))
    e.delete()
    for f in (lambda: cal.event_by_uid("ev-1"), lambda: cal.event_by_url(cal.url.join("none.ics")), lambda: client.request(f"http://127.0.0.1:{port}/nowhere", "PROPFIND").status):
        try: print(clean(f()))
        except (NotFoundError, AuthorizationError) as x: print(type(x).__name__, clean(x)[:200])
    print(len(cal.get_objects_by_sync_token() if hasattr(cal, "get_objects_by_sync_token") else []) if 0 else len(cal.events())); cal.delete(); print([clean(c.url) for c in me.calendars()])
try:
    with caldav.DAVClient(url=f"http://127.0.0.1:{port}/") as c: c.principal().calendars()
except Exception as x: print(type(x).__name__, clean(x)[:200])
a = URL("http://u:p@h/a b/"); print(a, a.canonical(), a.join("c/d"), a.unauth(), a == URL("http://h/a%20b/"), a.username)
q = cdav.CalendarQuery() + [dav.Prop() + [cdav.CalendarData()], cdav.Filter() + (cdav.CompFilter("VCALENDAR") + (cdav.CompFilter("VEVENT") + cdav.TimeRange(T(1), T(2))))]; print(q)
import asyncio
from caldav import aio
async def more():
    async with aio.AsyncDAVClient(url=f"http://127.0.0.1:{port}/", username="ann", password="pw") as c:
        p = await c.principal() if hasattr(c, "principal") else await aio.AsyncPrincipal.create(c); cs = await (p.get_calendars() if hasattr(p, "get_calendars") else p.calendars()); print([clean(x.url) for x in cs])
        k = cs[0]; ev = await k.save_event(dtstart=T(9), dtend=T(9, 12), summary="Async", uid="as-1"); print([brief(x) for x in await k.events()])
try: asyncio.run(more())
except Exception as x: print("async", type(x).__name__, clean(x)[:300])
print(*seen, sep="\n"); srv.shutdown()

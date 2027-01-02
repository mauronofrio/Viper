"""Django: numbers and safe strings in templates, Local, the ORM on SQLite, requests; Viper has its own versions of some of its small functions."""
import asyncio
import decimal
import fractions
import threading
import django
from django.conf import settings

settings.configure(DEBUG=False, ALLOWED_HOSTS=["*"], ROOT_URLCONF=__name__, SECRET_KEY="test", DEFAULT_AUTO_FIELD="django.db.models.AutoField", USE_TZ=True,
                   DATABASES={"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": "file:prog?mode=memory&cache=shared", "OPTIONS": {"uri": True}}},
                   MIDDLEWARE=["django.middleware.common.CommonMiddleware", "django.middleware.csrf.CsrfViewMiddleware"],
                   TEMPLATES=[{"BACKEND": "django.template.backends.django.DjangoTemplates"}])
django.setup()
from asgiref.local import Local
from django.db import connection, models
from django.http import HttpResponse, JsonResponse
from django.template import engines
from django.template.defaultfilters import floatformat
from django.urls import path
from django.utils import translation
from django.utils.functional import lazystr
from django.utils.html import conditional_escape, escape, format_html
from django.utils.safestring import SafeString, mark_safe


def shown(f, *a):
    try:
        r = f(*a)
        return type(r).__name__, r
    except Exception as e:
        return type(e).__name__, str(e)


# --- floatformat
class F(float):
    def __str__(self): return "7.77"


NUMBERS = [0.0, -0.0, 1.0, -1.0, 0.5, 1.5, 2.5, -2.5, 0.05, 0.15, 0.25, -0.04, -0.05, 34.23234, 34.0, 34.26, 1e15, 1e16, 1.5e16, 1e22, 1e300, 1e-5, 1.5e-7, 5e-324, 123456789.987654321, 0.1 + 0.2, 999.995, 999.9999,
           9999999999999.995, 1.005, 2.675, float("nan"), float("inf"), float("-inf"), 0, 1, -1, 7, 10 ** 15, 10 ** 16, 10 ** 30, -10 ** 19, True, False, None, "", "12.345", "-0.001", "abc", "1e3", " 5 ", "nan",
           decimal.Decimal("1.005"), decimal.Decimal("-0.00"), decimal.Decimal("1E+5"), fractions.Fraction(1, 3), F(1.25), lazystr("3.14159"), [1]]
for x in NUMBERS:
    print(str(x)[:30], [shown(floatformat, x, p)[1] for p in (-1, 0, 1, 2, 3, -3, "2", "-2", 20, 25)], shown(floatformat, x, 2)[0], shown(floatformat, x))
for x in 6666.6666, 10000, 1234567.891, -1234.5, 0.004:
    print([shown(floatformat, x, p) for p in ("2g", "g", "2u", "-2gu", "ug", "x", "", 200)])
for i in range(-60, 60):
    print(floatformat(i / 8, 2), floatformat(i * 1.005, 2), floatformat(i / 7), floatformat(i, -2), end=" ")
print()
for language in "de", "it", "pl", "en":
    with translation.override(language):
        print(language, translation.get_language(), [floatformat(x, p) for x in (1234567.891, 5, -0.5) for p in (2, "2g", "2u", 0)])
print(translation.get_language())
with decimal.localcontext() as c:
    c.prec = 3
    print([floatformat(x, 2) for x in (34.23234, 1234.5678, 5)])
    c.traps[decimal.Inexact] = True
    print([shown(floatformat, x, 2) for x in (34.23234, 1234.5678, 5)])

# --- safe strings
class Html:
    def __html__(self): return "<b>html</b>"
    def __repr__(self): return "Html()"
    def __str__(self): return "<text>"


class Sub(str):
    pass


for x in "plain", "<a href='x'>\"&\"</a>", "", "è <ü>", SafeString("<i>"), Sub("<sub>"), Html(), 5, 1.5, None, lazystr("<lazy>"), mark_safe("<ok>"), [1, "<"]:
    print([shown(f, x) for f in (conditional_escape, escape, mark_safe)][:2 if type(x).__name__ == "__proxy__" else 3])
s = conditional_escape("<x>")
print(type(s + "<y>").__name__, type(s + mark_safe("<y>")).__name__, s.__html__() is s, hash(s) == hash(str(s)), s == "&lt;x&gt;", len(s), s[1:3], s.upper(), {s: 1}["&lt;x&gt;"], repr(s), hasattr(s, "__dict__"), isinstance(s, str))
print(format_html("<b>{}</b>{x}", "<", x=mark_safe("<i>")), mark_safe(lambda: "<f>")(), escape(escape("<")))
print(type(escape(lazystr("<z>"))).__name__, str(escape(lazystr("<z>"))), shown(escape), shown(lambda: escape(text="<k>")))

# --- Local
one, critical = Local(), Local(thread_critical=True)
for o in one, critical:
    print(hasattr(o, "x"), getattr(o, "x", "none"))
    o.x = 1
    print(o.x, hasattr(o, "y"))
    del o.x
    try:
        o.x
    except AttributeError as e:
        print(type(e).__name__, type(e.__context__).__name__, str(e).split(" at 0x")[0], str(e).rpartition(">")[2])


async def inside(n):
    one.n = critical.n = n
    await asyncio.sleep(0.001 * (3 - n))
    return one.n, critical.n, hasattr(one, "m")


async def several(): return await asyncio.gather(*(inside(i) for i in range(3)))
print(asyncio.run(several()), hasattr(one, "n"))
one.t = "main"
seen = []
t = threading.Thread(target=lambda: seen.append((getattr(one, "t", None), getattr(critical, "t", None))))
t.start(); t.join()
print(seen, one.t)


# --- pages
class Item(models.Model):
    name = models.CharField(max_length=50)
    price = models.FloatField(null=True)
    made = models.DateField(null=True)
    class Meta: app_label = "prog"
    def label(self): return f"<{self.name}>"
    @property
    def broken(self): raise AttributeError("in the property")


PAGE = engines["django"].from_string("""{% for x in items %}{% cycle 'odd' 'even' %} {{ forloop.counter }} {{ x.name }} {{ x.price|floatformat:2 }} {{ x.price|floatformat }} {{ x.label }} {{ x.name|safe }} {{ x.none }} {{ x.made|date:"Y-m-d" }}
{% empty %}nothing{% endfor %}{{ d.key }} {{ d.items }} {{ l.1 }} {{ text|upper }} {{ text|safe }} {{ n }} {{ f }} {{ missing|default:"<dflt>" }} {{ d.no.no }}{% if n > 3 %} big{% endif %}""")
FAILS = engines["django"].from_string("{{ x.broken }}")


def page(request): return HttpResponse(PAGE.render({"items": Item.objects.order_by("name"), "d": {"key": "<v>"}, "l": [1, "<two>"], "text": "<t> & 'q'", "n": 1234567, "f": 1234.5}, request))
def data(request, n): return JsonResponse({"items": list(Item.objects.filter(id__lte=n).values("id", "name", "price")), "q": request.GET.get("q"), "all": request.GET.getlist("q"), "none": request.GET.get("zz", "dflt"), "head": request.headers.get("X-No"), "it": "x-yes" in request.headers})
def fails(request): return HttpResponse(FAILS.render({"x": Item()}))


urlpatterns = [path("page", page), path("json/<int:n>", data), path("fails", fails)]
keep = connection.cursor()
with connection.schema_editor() as editor:
    editor.create_model(Item)

from django.test import Client
client = Client(raise_request_exception=True)
print(client.get("/page").content.decode())
import datetime
Item.objects.bulk_create(Item(name=f"item <{i}>", price=i * 1.005 if i % 3 else None, made=datetime.date(2026, 1, 1 + i) if i % 2 else None) for i in range(7))
print(client.get("/page").content.decode())
print(client.get("/json/3?q=a&q=%3Cb%3E", headers={"X-Yes": "1"}).content.decode(), client.get("/json/0").json(), client.get("/none").status_code)
try:
    client.get("/fails")
except AttributeError as e:
    print("AttributeError", e)
x = Item.objects.get(name="item <3>")
x.price = 2.5
x.save()
print(Item.objects.filter(price__gt=2).count(), Item.objects.aggregate(models.Sum("price")), Item.objects.values_list("name", flat=True).last(), list(Item.objects.only("name")[:1])[0].price)
try:
    Item.objects.get(name="none")
except Item.DoesNotExist as e:
    print(type(e).__name__, e)
try:
    Item(nothing=1)
except TypeError as e:
    print(e)

# --- what a template finds for a name
from django.template import Context
from django.test import override_settings
from django.utils import formats, numberformat


class Odd:
    held = "class"

    def __init__(self):
        self.asked = []
        self.held2 = "own"
        self.call = lambda: "called"

    @property
    def fails(self):
        self.asked.append("fails")
        raise AttributeError("inside")

    @property
    def wrong(self): raise TypeError("inside")
    @property
    def value(self): return "<property>"
    def method(self): return "method & more"
    def needs(self, x): return x
    def deletes(self): return "deleted"
    deletes.alters_data = True

    def __getattr__(self, name):
        if name.startswith("made"):
            return name
        raise AttributeError(name)


class Items(Odd):
    def __getitem__(self, key):
        if key == "held2":
            return "item"
        raise KeyError(key)


class Texts(dict):
    def __contains__(self, key): return key != "no" and super().__contains__(key)


class Slots:
    __slots__ = ("a", "b")

    def __init__(self): self.a = 1


def rendered(text, values, **more):
    try:
        return engines["django"].engine.from_string(text).render(Context(values, **more))
    except Exception as e:
        return type(e).__name__, str(e)


for o in Odd(), Items():
    for name in "held", "held2", "call", "fails", "wrong", "value", "method", "needs", "deletes", "made_up", "nothing", "asked", "__class__", "_x":
        print(name, rendered("[{{ o." + name + " }}]", {"o": o}))
print(rendered("{{ s.a }}{{ s.b }}|{{ d.keys }}|{{ d.items.0 }}|{{ l.1 }}|{{ l.9 }}|{{ t.no }}{{ t.yes }}", {"s": Slots(), "d": {"keys": "k"}, "l": "ab", "t": Texts(no=1, yes=2)}))
print(rendered("{{ no }}{{ yes }}{% with yes=3 %}{{ yes }}{{ dicts }}{{ template }}{% endwith %}{{ autoescape }}{{ None }}{{ True }}", Texts(no=1, yes=2)))
c = Context({"a": 1, "b": None})
c.push(a=2)
print(c["a"], c["b"], "a" in c, "z" in c, c.get("z", 5), [k in c for k in ("True", 1, None)])
for key in "z", 1, []:
    try:
        print(c[key])
    except Exception as e:
        print(type(e).__name__, e)
values = {"i": 1234567, "f": 1234567.5, "t": True, "n": None, "s": "<é>", "m": mark_safe("<b>"), "d": decimal.Decimal("1234.50"), "z": lazystr("<z>"), "l": [1, "<"], "h": Html() if "Html" in globals() else ""}
for more in {}, {"autoescape": False}, {"use_l10n": False}, {"use_l10n": True, "use_tz": False}:
    print(rendered("{{ i }} {{ f }} {{ t }} {{ n }} {{ s }} {{ m }} {{ d }} {{ z }} {{ l }}", values, **more))

# --- numbers
for number in "", "0", "-1.5", "12", "12.", ".5", "-", "1.2.3", "é.1", "1234567.125", 1234567, 12.5, decimal.Decimal("0.001"), mark_safe("1.25"), None:
    print(number, [shown(numberformat.format, number, sep, places) for sep in (".", ",") for places in (None, 0, 2, 5)], shown(numberformat.format, number, ",", 2, 3, ".", True), shown(numberformat.format, number, ",", -1))
print(formats.number_format(1234.5, 2), formats.number_format("1234.5", 2, use_l10n=False), formats.number_format(1234.5, 2, force_grouping=True))
for language in "de", "en", "it":
    with translation.override(language):
        print(formats.number_format(1234.5, 2), rendered("{{ f }} {{ f|floatformat:2 }}", values))
        with override_settings(USE_THOUSAND_SEPARATOR=True):
            print(formats.number_format(1234.5, 2), rendered("{{ f }} {{ f|floatformat:2 }} {{ i }}", values))
        with override_settings(THOUSAND_SEPARATOR="_", DECIMAL_SEPARATOR="!", USE_THOUSAND_SEPARATOR=True):
            print(formats.number_format(1234.5, 2), formats.number_format(1234.5, 2, use_l10n=False))
translation.deactivate_all()
print(translation.get_language(), formats.number_format(1234.5, 2))
translation.deactivate()

# --- settings and signals
print(hasattr(settings, "NOT_THERE"), getattr(settings, "NOT_THERE", 1), settings.USE_TZ, type(settings.DATABASES).__name__, settings.is_overridden("USE_TZ"))
try:
    settings.NOT_THERE
except AttributeError as e:
    print(e)
seen = []


def before(sender, args, kwargs, **more): seen.append(("before", sender.__name__, args, sorted(kwargs)))
def after(sender, instance, **more): seen.append(("after", instance.name))


Kind = next(m for m in vars().copy().values() if isinstance(m, type) and issubclass(m, models.Model))
models.signals.pre_init.connect(before)
models.signals.post_init.connect(after, sender=Kind)
Kind(name="one")
row = Kind.objects.order_by("pk").first()
print(seen[0], seen[1], len(seen), row._state.adding, row._state.db, row._state.fields_cache)
models.signals.pre_init.disconnect(before)
models.signals.post_init.disconnect(after, sender=Kind)
Kind(name="two")
print(len(seen))
local = Local()
print(getattr(local, "x", 5), hasattr(local, "x"))
try:
    local.x
except AttributeError as e:
    print(str(e).split(" at ")[0], str(e).split("> ")[-1])
local.x = 6
print(local.x, getattr(local, "x", 5))

# --- LazyObject: its __getattribute__ is Viper's own
from django.utils.functional import LazyObject, SimpleLazyObject, cached_property, empty
class Inner:
    kind = "inner"; text = "t"
    def __init__(self): self.n = 1; self.made = 0
    def who(self): return "inner who"
    def __len__(self): return 7
    def __eq__(self, o): return "eq"
    @cached_property
    def once(self): self.made += 1; return [self.made]
class Lazy(LazyObject):
    own = 5
    def _setup(self): self._wrapped = Inner()
    @property
    def prop(self): return ("prop", self._wrapped is empty)
    @property
    def bad(self): raise AttributeError("inside")
    @property
    def worse(self): raise ValueError("inside")
    def meth(self): return "outer", self.own
class Proxy(Lazy):
    def __getattribute__(self, n): return "mine" if n == "special" else super().__getattribute__(n)
for make in Lazy, Proxy, lambda: SimpleLazyObject(Inner):
    o = make()
    for name in "own", "prop", "kind", "text", "n", "who", "meth", "bad", "worse", "none", "special", "once", "__class__", "__len__", "_wrapped", "__dict__", "own":
        r = shown(getattr, o, name); print(name, r[0], "" if name in ("__len__", "_wrapped", "__dict__") or callable(r[1]) else r[1], hasattr(o, name) if name != "worse" else "")
    print(len(o), o == 3, bool(o), o.who(), sorted(o.__dict__), o.once is o.once, o._wrapped.made); o.n = 9; print(o._wrapped.n, o.__dict__.get("n")); del o.n; print(shown(getattr, o, "n")); o.extra = 1; print("extra" in o._wrapped.__dict__)
    print(type(o.__dict__).__name__, shown(lambda: o.meth()), dir(o)[-3:])
print(settings.DEBUG, settings.configured, shown(getattr, settings, "NOPE"), settings.ALLOWED_HOSTS); settings.DEBUG = True; print(settings.DEBUG, settings.is_overridden("DEBUG")); settings.DEBUG = False
from django.test import override_settings
with override_settings(DEBUG=True, NEW=[1]): print(settings.DEBUG, settings.NEW)
print(settings.DEBUG, hasattr(settings, "NEW"))
from django.core.handlers.wsgi import WSGIRequest
import io
for n in (None, "", "5", "x", "-1"):
    e = {"REQUEST_METHOD": "POST", "wsgi.input": io.BytesIO(b"abcdefgh"), "SERVER_NAME": "h", "SERVER_PORT": "80"}
    if n is not None: e["CONTENT_LENGTH"] = n
    print(n, WSGIRequest(e).body)
# --- what a LazyObject does not have itself is asked of the object inside it
from django.utils.regex_helper import _lazy_re_compile
import traceback
class Within:
    at = "class"; _private = "p"
    def __init__(self): self.own = 1; self.n = 0
    def count(self, by=1, *, more=0): self.n += by + more; return self.n
    @classmethod
    def cm(cls): return cls.__name__
    @staticmethod
    def sm(a): return a
    @property
    def pr(self): return "pr", self.n
    @property
    def bad(self): raise AttributeError("bad")
    def fails(self): raise ValueError("inside")
    def __getattr__(self, n): return "asked " + n if n != "nothing" else object.__getattribute__(self, n)
class Sub(SimpleLazyObject):
    here = "of the proxy"
    def count(self): return "count of the proxy"
class Asks(SimpleLazyObject):
    def __getattr__(self, n): return "its own " + n
def sure(f):
    try: return f()
    except Exception as e: return type(e).__name__, str(e)
made = []
for T in SimpleLazyObject, Sub, Asks:
    z = T(lambda: made.append(1) or Within())
    for turn in range(3):
        print(T.__name__, [sure(f) for f in (lambda: z.count(), lambda: z.count(2), lambda: z.count(by=3, more=1), lambda: z.count(1, 2), lambda: z.cm(), lambda: z.sm(4), lambda: z.pr, lambda: z.bad, lambda: z.at, lambda: z.own, lambda: z._private, lambda: z.other, lambda: z.nothing, lambda: z.fails(), lambda: z.here, lambda: z.__class__.__name__)], len(made))
        if turn == 0 and T is not Asks: z.own = 2; z.late = "late"; z._wrapped.sm = lambda a: ("own sm", a); print(z.late, z.own)
        if turn == 1: m = z.count; z._wrapped = Within(); print(sure(m), z.own)
    Within.count = lambda self, by=1, *, more=0: "changed"; print(sure(lambda: z.count())); del Within.count; print(type(z.count).__name__)
    def count(self, by=1, *, more=0): self.n += by + more; return self.n
    Within.count = count
z = SimpleLazyObject(Within); z.own
try: z.fails()
except ValueError as e: print([f.name for f in traceback.extract_tb(e.__traceback__)])
r = _lazy_re_compile(r"(\w)(\d)"); print(r.match("a1").groups(), r.search("  b2").group(), r.sub("x", "c3d4"), r.pattern, r.groups, sure(lambda: r.nothing), sure(lambda: r.match()), list(r.finditer("a1b2"))[1].span())
print(SimpleLazyObject(lambda: [3, 1]).count(3), SimpleLazyObject(lambda: "text").upper(), SimpleLazyObject(lambda: SimpleLazyObject(Within)).count(5), sure(lambda: SimpleLazyObject(lambda: 5).nothing), sure(lambda: SimpleLazyObject(lambda: None).x))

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

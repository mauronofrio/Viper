"""Django: a page with 50 rows from SQLite and a JSON answer. Arguments: `calls N` measures without network, `serve PORT` starts the server."""
import sys
import time
import django
from django.conf import settings

settings.configure(DEBUG=False, ALLOWED_HOSTS=["*"], ROOT_URLCONF=__name__, SECRET_KEY="benchmark", DEFAULT_AUTO_FIELD="django.db.models.AutoField",
                   DATABASES={"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": "file:bench?mode=memory&cache=shared", "OPTIONS": {"uri": True}}},
                   MIDDLEWARE=["django.middleware.security.SecurityMiddleware", "django.middleware.common.CommonMiddleware", "django.middleware.csrf.CsrfViewMiddleware"],
                   TEMPLATES=[{"BACKEND": "django.template.backends.django.DjangoTemplates"}])
django.setup()
from django.db import connection, models
from django.http import HttpResponse, JsonResponse
from django.template import engines
from django.urls import path


class Item(models.Model):
    name = models.CharField(max_length=50)
    price = models.FloatField()

    class Meta:
        app_label = "bench"


PAGE = engines["django"].from_string("""<!doctype html><title>{{ title }}</title><ul>{% for x in items %}<li class="{% cycle 'odd' 'even' %}">
{{ x.name }}: {{ x.price|floatformat:2 }}</li>{% endfor %}</ul>""")


def page(request): return HttpResponse(PAGE.render({"title": "Items", "items": Item.objects.order_by("name")}, request))
def data(request, n): return JsonResponse({"items": list(Item.objects.filter(id__lte=n).values("id", "name", "price")), "q": request.GET.get("q")})


urlpatterns = [path("page", page), path("json/<int:n>", data)]
keep = connection.cursor()                  # the database in memory lives as long as this connection
with connection.schema_editor() as editor:
    editor.create_model(Item)
Item.objects.bulk_create(Item(name=f"item <{i}>", price=i * 1.5) for i in range(50))

if sys.argv[1] == "serve":
    from django.core.servers.basehttp import WSGIRequestHandler, run
    from django.core.wsgi import get_wsgi_application
    WSGIRequestHandler.log_message = lambda *a: None
    run("127.0.0.1", int(sys.argv[2]), get_wsgi_application(), threading=True)
else:
    from django.test import Client
    client, n = Client(), int(sys.argv[2])
    for url in ("/page", "/json/20?q=a"):
        size, t = len(client.get(url).content), time.perf_counter()
        for _ in range(n):
            assert client.get(url).status_code == 200
        print(url.split("?")[0], size, n / (time.perf_counter() - t))

"""Flask: escaping with markupsafe, templates, requests, sessions and errors; Viper has its own version of the small functions of markupsafe."""
import markupsafe
from flask import Flask, abort, jsonify, make_response, redirect, render_template_string, request, session, url_for
from markupsafe import Markup, escape, escape_silent, soft_str


class Html:
    def __html__(self): return "<b>html</b>"
    def __str__(self): return "<text>"


class Sub(str):
    pass


class Text:
    def __str__(self): return Markup("<text>")


class Mine(Markup):
    pass


def shown(f, *a, **k):
    try:
        r = f(*a, **k)
        return type(r).__name__, r
    except Exception as e:
        return type(e).__name__, str(e)


for x in "plain", "<a href='x'>\"&\"</a>", "", "è <ü>", "\U0001f600<", Markup("<i>"), Sub("<sub>"), Html(), Text(), Mine("<m>"), 5, 1.5, 10 ** 30, -1e300, float("inf"), True, None, [1, "<"], b"<b>":
    print([shown(f, x) for f in (escape, escape_silent, soft_str, Markup, Mine, Markup.escape, Mine.escape)])
print(shown(escape), shown(escape, s="x"), shown(Markup), shown(Markup, b"x\xc3\xa8", "utf-8"), shown(Markup, b"x\xff", "ascii", "ignore"), shown(Markup, "x", "utf-8"), shown(Markup, 1, 2, 3, 4), shown(Markup, object="<o>"))
m = escape("<x>")
print(type(m + "<y>").__name__, m + "<y>", "<z>" + m, m * 2, m % (), Markup("<b>%s</b> %d") % ("<", 3), Markup("{} {x}").format("<", x=Markup("<")), Markup("-").join(["<", m]), m.unescape(), Markup("<b>a</b> c").striptags())
print(m == "&lt;x&gt;", hash(m) == hash("&lt;x&gt;"), len(m), type(m[1:]).__name__, type(m.upper()).__name__, {m: 1}["&lt;x&gt;"], repr(m), m.__html__() is m, isinstance(m, str), hasattr(m, "__dict__"), m.split("l"))
Mine("<").note = "attributes work"

app = Flask(__name__)
app.secret_key = "test"
PAGE = """{% macro li(x) %}<li>{{ x }}</li>{% endmacro %}<h1>{{ title }}</h1>{% for x in items %}{{ loop.index }}/{{ loop.length }} {{ x.name|e }} {{ x.name }} {{ "%.2f"|format(x.price) }} {{ li(x.name) }}
{% else %}none{% endfor %}{{ missing }}{{ html }}{{ html|safe }}{{ [1, "<"]|join("<br>"|safe) }}{{ "<"|upper }}{{ d["key"] }}{{ d.key }}{{ d.items()|list }}{% set y = "<q>" ~ html %}{{ y }}"""


@app.route("/page/<name>")
def page(name): return render_template_string(PAGE, title=name, items=[{"name": f"<{i}>", "price": i * 1.005} for i in range(int(request.args.get("n", 3)))], html=Markup("<i>x</i>"), d={"key": "<v>"})


@app.route("/json/<int:n>", methods=["GET", "POST"])
def data(n): return jsonify(n=n, q=request.args.get("q"), all=request.args.getlist("q"), head=request.headers.get("X-No", "none"), it="X-Yes" in request.headers, form=request.form.get("f"), url=request.url)


@app.route("/count")
def count():
    session["n"] = session.get("n", 0) + 1
    return str(session["n"])


@app.route("/go")
def go(): return redirect(url_for("page", name="a b", n=0))


@app.route("/args")
def args(): return request.args["must"]


@app.route("/stop")
def stop(): abort(418, "a <teapot>")


@app.errorhandler(404)
def missing(e): return make_response(f"no {escape(request.path)}", 404)


c = app.test_client()
for url in "/page/<h>", "/page/x?n=0", "/json/5?q=a&q=%3Cb%3E", "/count", "/count", "/go", "/args", "/args?must=1", "/stop", "/none/<x>", "/json/x":
    r = c.get(url, headers={"X-Yes": "1"})
    print(url, r.status, r.headers.get("Location"), r.get_data(as_text=True))
print(c.post("/json/1", data={"f": "<form>"}, base_url="http://xn--e1aybc.example").get_json(), c.post("/count").status)
with app.test_request_context("/x?y=1"):
    print(url_for("data", n=3, _external=True), request.args)

# --- addresses and headers: Viper has a shorter way for the common ones
from werkzeug.datastructures import Headers
from werkzeug.urls import iri_to_uri, uri_to_iri


def shown(f, *a, **k):
    try:
        return f(*a, **k)
    except Exception as e:
        return type(e).__name__, str(e)


for url in ("http://localhost/", "http://xn--n3h.net/p%C3%A5th?q=%C3%A8ry%DF", "http://XN--N3H.net/", "http://a.xn--zzzz9999.b/", "http://\u2603.net/p\xe5th?q=\xe8ry%DF", "/a%2Fb%20c%25?x=%26&y=1#f%41", "//u%40s:p%3A@h:80/", "http://[::1]:5000/x",
            "http://a..b/", "http://" + "a" * 64 + ".it/", "http://" + "a" * 63 + ".it./", "", "?%zz%4", "http://h:0/%E2%82", "HTTP://User@EXAMPLE.com:8/A?B#C", "http://h:x/"):
    print(url, shown(uri_to_iri, url), shown(iri_to_uri, url))


class Mine(Headers):
    def _get_key(self, key): return "mine " + key if key != "none" else super()._get_key(key)


for h in Headers([("Content-Type", "a"), ("X-N", "5"), ("x-n", "6"), ("X-Bad", "z")]), Mine([("none", "1")]), Mine(), Headers():
    print([shown(h.get, k) for k in ("content-type", "X-N", "no", "none", "")], shown(h.get, "x-n", type=int), shown(h.get, "x-bad", 7, type=int), shown(h.get, "zz", 8, int), ["X-n" in h, "no" in h, "none" in h], shown(h.get, 5), shown(lambda: 5 in h), shown(lambda: h["no"]))

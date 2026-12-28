"""Flask: a page with a template and a JSON answer. Arguments: `calls N` measures without network, `serve PORT` starts the server."""
import sys
import time
from flask import Flask, jsonify, request

app = Flask(__name__)
ITEMS = [{"id": i, "name": f"item <{i}>", "price": i * 1.5} for i in range(50)]
PAGE = app.jinja_env.from_string("""<!doctype html><title>{{ title }}</title><ul>{% for x in items %}<li class="{{ 'odd' if loop.index % 2 else 'even' }}">
{{ x.name|e }}: {{ "%.2f"|format(x.price) }}</li>{% endfor %}</ul>""")


@app.route("/page")
def page(): return PAGE.render(title="Items", items=ITEMS)


@app.route("/json/<int:n>")
def data(n): return jsonify(items=ITEMS[:n], q=request.args.get("q"))


if sys.argv[1] == "serve":
    import logging
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    app.run("127.0.0.1", int(sys.argv[2]), threaded=True)
else:
    client, n = app.test_client(), int(sys.argv[2])
    for path in ("/page", "/json/20?q=a"):
        size, t = len(client.get(path).data), time.perf_counter()
        for _ in range(n):
            assert client.get(path).status_code == 200
        print(path.split("?")[0], size, n / (time.perf_counter() - t))

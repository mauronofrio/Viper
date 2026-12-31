"""FastAPI: a page with a template and a JSON answer made of pydantic models. Arguments: `calls N` measures without network, `serve PORT` starts uvicorn."""
import asyncio
import sys
import time
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from jinja2 import Environment
from pydantic import BaseModel


class Item(BaseModel):
    id: int
    name: str
    price: float


class Items(BaseModel):
    items: list[Item]
    q: str | None = None


app = FastAPI()
ITEMS = [{"id": i, "name": f"item <{i}>", "price": i * 1.5} for i in range(50)]
PAGE = Environment(autoescape=True).from_string("""<!doctype html><title>{{ title }}</title><ul>{% for x in items %}<li class="{{ 'odd' if loop.index % 2 else 'even' }}">
{{ x.name|e }}: {{ "%.2f"|format(x.price) }}</li>{% endfor %}</ul>""")


@app.get("/page", response_class=HTMLResponse)
async def page(): return PAGE.render(title="Items", items=ITEMS)


@app.get("/json/{n}")
async def data(n: int, q: str | None = None) -> Items: return {"items": ITEMS[:n], "q": q}


async def call(path):
    """One request, as a server hands it to the application."""
    path, _, query = path.partition("?")
    parts = []

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(m):
        parts.append(m)
    await app({"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "GET", "scheme": "http", "path": path, "raw_path": path.encode(), "query_string": query.encode(),
               "root_path": "", "headers": [(b"host", b"127.0.0.1")], "client": ("127.0.0.1", 1), "server": ("127.0.0.1", 80)}, receive, send)
    assert parts[0]["status"] == 200
    return b"".join(x.get("body", b"") for x in parts[1:])


async def calls(n):
    for path in ("/page", "/json/20?q=a"):
        size, t = len(await call(path)), time.perf_counter()
        for _ in range(n):
            await call(path)
        print(path.split("?")[0], size, n / (time.perf_counter() - t))


if __name__ == "__main__":
    if sys.argv[1] == "serve":
        import uvicorn
        uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[2]), log_level="error", access_log=False)
    else:
        asyncio.run(calls(int(sys.argv[2])))

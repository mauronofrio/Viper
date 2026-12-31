"""litestar, with msgspec for its data: a site with all its parts; for test_packages.py."""
import asyncio
from dataclasses import dataclass
from typing import Annotated, Any
import msgspec
from litestar import Controller, Litestar, Request, Response, delete, get, post, put, websocket, WebSocket
from litestar.di import Provide
from litestar.dto import DataclassDTO, DTOConfig, MsgspecDTO
from litestar.exceptions import HTTPException, NotFoundException
from litestar.middleware import DefineMiddleware, AbstractMiddleware
from litestar.params import Parameter, Body, FromPath
from litestar.testing import TestClient
from litestar.status_codes import HTTP_201_CREATED, HTTP_202_ACCEPTED
from litestar.enums import RequestEncodingType


class Boom(Exception): pass


class Item(msgspec.Struct):
    name: str
    price: Annotated[float, msgspec.Meta(gt=0)]
    tags: list[str] = []


@dataclass
class User:
    id: int
    name: str
    password: str = "x"


class UserDTO(DataclassDTO[User]):
    config = DTOConfig(exclude={"password"}, rename_strategy="camel")


@get("/")
async def index() -> dict[str, str]:
    return {"hello": "world"}


@get("/items/{item_id:int}")
async def read_item(item_id: int, q: str | None = None, limit: Annotated[int, Parameter(ge=1, le=10)] = 5) -> dict[str, Any]:
    if item_id == 0:
        raise NotFoundException("no zero")
    return {"id": item_id, "q": q, "limit": limit}


@post("/items")
async def create_item(data: Item) -> Item:
    data.tags.append("new")
    return data


@post("/form", status_code=HTTP_202_ACCEPTED)
async def form(data: Annotated[dict[str, str], Body(media_type=RequestEncodingType.URL_ENCODED)]) -> dict[str, str]:
    return data


@get("/user", return_dto=UserDTO)
async def user() -> User:
    return User(1, "Ann", "secret")


async def db(token: str = "none") -> dict:
    return {"token": token}


class Books(Controller):
    path = "/books"
    dependencies = {"db": Provide(db)}

    @get()
    async def all(self, db: dict) -> list[dict]:
        return [db]

    @delete("/{name:str}")
    async def remove(self, name: str) -> None:
        return None

    @put("/{name:str}")
    async def change(self, name: str, request: Request) -> Response[str]:
        body = await request.json()
        return Response(f"{name}={body}", status_code=200, headers={"x-a": "b"}, media_type="text/plain")


@get("/sync", sync_to_thread=False)
def sync() -> str:
    return "text"


@get("/boom")
async def boom() -> None:
    raise Boom("bad")


def on_boom(request: Request, exc: Boom) -> Response:
    return Response({"error": str(exc), "path": request.url.path}, status_code=418)


@websocket("/ws")
async def ws(socket: WebSocket) -> None:
    await socket.accept()
    data = await socket.receive_json()
    await socket.send_json({"got": data})
    await socket.close()


class Mid(AbstractMiddleware):
    async def __call__(self, scope, receive, send):
        async def out(message):
            if message["type"] == "http.response.start":
                message["headers"] = list(message["headers"]) + [(b"x-mid", b"1")]
            await send(message)
        await self.app(scope, receive, out)


app = Litestar([index, read_item, create_item, form, user, Books, sync, boom, ws], exception_handlers={Boom: on_boom}, middleware=[DefineMiddleware(Mid)])


def show(r):
    print(r.status_code, r.headers.get("content-type"), r.headers.get("x-mid"), r.headers.get("x-a"), r.text)


with TestClient(app) as c:
    show(c.get("/"))
    show(c.get("/items/3?q=a&limit=7"))
    show(c.get("/items/3?limit=70"))
    show(c.get("/items/0"))
    show(c.get("/items/x"))
    show(c.post("/items", json={"name": "a", "price": 2}))
    show(c.post("/items", json={"name": "a", "price": -2}))
    show(c.post("/items", json={"price": 2}))
    show(c.post("/form", data={"a": "1", "b": "é"}))
    show(c.get("/user"))
    show(c.get("/books?token=t"))
    show(c.delete("/books/x"))
    show(c.put("/books/x", json=[1]))
    show(c.post("/"))
    show(c.get("/sync"))
    show(c.get("/boom"))
    show(c.get("/nowhere"))
    with c.websocket_connect("/ws") as s:
        s.send_json([1, 2])
        print(s.receive_json())
schema = app.openapi_schema.to_schema()
print(sorted(schema["paths"]), sorted(schema["components"]["schemas"]))
print(msgspec.json.encode(schema["components"], order="sorted").decode())

# FastAPI: called directly, with its test client, and served by uvicorn on 127.0.0.1
import asyncio, json
from typing import Annotated
from enum import Enum
from fastapi import FastAPI, Query, Path, Body, Depends, Header, HTTPException, Request, Response, status, APIRouter, Cookie, BackgroundTasks
from fastapi.responses import JSONResponse, HTMLResponse, PlainTextResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, EmailStr
class Kind(str, Enum):
    a = 'a'; b = 'b'
class Item(BaseModel):
    name: str = Field(min_length=2, examples=['pen'])
    price: float = Field(gt=0)
    tags: list[str] = []
    kind: Kind = Kind.a
class Out(BaseModel):
    id: int
    item: Item
app = FastAPI(title='Shop', version='1.2')
app.add_middleware(CORSMiddleware, allow_origins=['*'])
db: dict[int, Item] = {}
def user(x_token: Annotated[str | None, Header()] = None):
    if x_token != 'secret': raise HTTPException(status.HTTP_401_UNAUTHORIZED, 'who are you?')
    return 'ann'
async def pages(skip: int = 0, limit: Annotated[int, Query(le=100)] = 10):
    yield {'skip': skip, 'limit': limit}
@app.get('/')
async def root(): return {'hello': 'wörld'}
@app.post('/items/{item_id}', response_model=Out, status_code=201)
def create(item_id: Annotated[int, Path(ge=1)], item: Item, who: str = Depends(user)):
    db[item_id] = item
    return {'id': item_id, 'item': item, 'secret': 1}
@app.get('/items')
async def listing(page: dict = Depends(pages), kind: Kind | None = None, q: Annotated[list[str] | None, Query()] = None):
    return {'page': page, 'kind': kind, 'q': q, 'items': [i for i in db.values() if kind is None or i.kind == kind]}
r = APIRouter(prefix='/r', tags=['R'])
@r.get('/{p:path}')
def rest(p: str, request: Request): return PlainTextResponse(f'{request.method} {p} {request.url.query}', headers={'x-a': '1'})
app.include_router(r)
@app.exception_handler(ValueError)
async def bad(request, exc): return JSONResponse({'oops': str(exc)}, 418)
@app.get('/boom')
def boom(): raise ValueError('kettle')
@app.get('/stream')
def stream():
    async def g():
        for i in range(3): yield f'{i};'
    return StreamingResponse(g(), media_type='text/x')
log = []
@app.get('/bg')
def bg(t: BackgroundTasks): t.add_task(log.append, 'ran'); return len(log)
async def call(method, path, body=None, headers=()):
    path, _, qs = path.partition('?'); sent = []
    data = json.dumps(body).encode() if body is not None else b''
    scope = {'type': 'http', 'asgi': {'version': '3.0'}, 'http_version': '1.1', 'method': method, 'path': path, 'raw_path': path.encode(), 'query_string': qs.encode(), 'root_path': '', 'scheme': 'http', 'client': ('1.1.1.1', 1), 'server': ('t', 80),
             'headers': [(b'host', b't'), (b'content-type', b'application/json'), (b'content-length', str(len(data)).encode()), *[(k.encode(), v.encode()) for k, v in headers]]}
    asked = []
    async def receive():
        if asked: await asyncio.Event().wait()
        asked.append(1); return {'type': 'http.request', 'body': data, 'more_body': False}
    async def send(m): sent.append(m)
    try: await app(scope, receive, send)
    except Exception as e: print('raised', repr(e))
    print(method, path, sent[0]['status'], sorted(sent[0]['headers']), b''.join(m.get('body', b'') for m in sent[1:]).decode())
async def main():
    await call('GET', '/'); T = [('x-token', 'secret')]
    await call('POST', '/items/3', {'name': 'pen', 'price': '1.5', 'tags': ['x']}, T)
    await call('POST', '/items/3', {'name': 'pen', 'price': 1.5})
    await call('POST', '/items/0', {'name': 'p', 'price': -1, 'kind': 'z'}, T)
    await call('GET', '/items?skip=2&q=a&q=b&kind=a'); await call('GET', '/items?limit=1000&skip=x')
    await call('GET', '/r/a/b?z=1'); await call('GET', '/nope'); await call('PUT', '/'); await call('GET', '/boom'); await call('GET', '/stream'); await call('GET', '/bg'); print(log)
    await call('GET', '/', headers=[('origin', 'http://q')]); await call('GET', '/openapi.json'); await call('GET', '/docs')
asyncio.run(main())


# ---- the test client and a real server
import threading, time, socket, json, http.client, io, os, tempfile
from contextlib import asynccontextmanager
from typing import Annotated
from fastapi import FastAPI, File, Form, UploadFile, WebSocket, WebSocketDisconnect, Depends, Request
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.security import OAuth2PasswordBearer, HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles
from fastapi.testclient import TestClient
from pydantic import BaseModel
import uvicorn
ev = []
@asynccontextmanager
async def life(app): ev.append('up'); yield {'s': 1}; ev.append('down')
app = FastAPI(lifespan=life)
class P(BaseModel): x: int; y: float = 1.5
@app.post('/p')
async def p(p: P): return p
@app.post('/up')
async def up(f: UploadFile, note: Annotated[str, Form()], raw: Annotated[bytes, File()]): return {'n': f.filename, 't': f.content_type, 'l': len(await f.read()), 'note': note, 'raw': raw.decode()}
@app.websocket('/ws')
async def ws(w: WebSocket, q: int = 0):
    await w.accept()
    try:
        while True: await w.send_json({'got': await w.receive_text(), 'q': q})
    except WebSocketDisconnect as e: ev.append(e.code)
@app.get('/me')
def me(t: Annotated[str, Depends(OAuth2PasswordBearer(tokenUrl='token'))]): return t
@app.get('/basic')
def basic(c: Annotated[HTTPBasicCredentials, Depends(HTTPBasic())]): return [c.username, c.password]
@app.get('/go')
def go(): return RedirectResponse('/p2')
@app.get('/p2')
def p2(r: Request): return {'c': r.cookies, 'state': r.state.s, 'h': r.headers.get('accept')}
d = tempfile.mkdtemp(); open(d + '/a.txt', 'w').write('file text'); app.mount('/static', StaticFiles(directory=d))
@app.get('/file')
def file(): return FileResponse(d + '/a.txt', filename='b.txt')
@app.middleware('http')
async def mw(request, nxt):
    r = await nxt(request); r.headers['x-m'] = request.method; return r
with TestClient(app) as c:
    for r in (c.post('/p', json={'x': '4'}), c.post('/p', content=b'{bad'), c.post('/up', data={'note': 'né'}, files={'f': ('q.bin', b'12345', 'a/b'), 'raw': b'zz'}), c.get('/me'), c.get('/me', headers={'Authorization': 'Bearer tt'}),
              c.get('/basic', auth=('u', 'p')), c.get('/go', cookies={'k': 'v'}), c.get('/static/a.txt'), c.get('/static/no'), c.get('/file'), c.get('/file', headers={'Range': 'bytes=1-3'})):
        print(r.status_code, r.headers.get('content-type'), r.headers.get('x-m'), r.text, [h.status_code for h in r.history])
    with c.websocket_connect('/ws?q=3') as w:
        w.send_text('a'); print(w.receive_json()); w.send_text('b'); print(w.receive_json())
print(ev)
s = socket.socket(); s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]; s.close()
srv = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=port, log_level='warning'))
t = threading.Thread(target=srv.run); t.start()
while not srv.started: time.sleep(0.01)
h = http.client.HTTPConnection('127.0.0.1', port)
for i in range(3):
    h.request('POST', '/p', json.dumps({'x': i}), {'Content-Type': 'application/json'}); r = h.getresponse(); print(r.status, r.getheader('x-m'), r.getheader('server'), r.read())
h.close(); srv.should_exit = True; t.join(); print(ev)

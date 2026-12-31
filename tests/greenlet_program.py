"""greenlet, of which Viper has its own compiled half, and SQLAlchemy with asyncio, that runs on it."""
import asyncio
import contextvars
import gc
import sys
import threading
import greenlet
from greenlet import getcurrent, GreenletExit
from sqlalchemy import ForeignKey, select, func, String
from sqlalchemy.ext.asyncio import AsyncAttrs, async_sessionmaker, create_async_engine, AsyncSession
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, selectinload

main = getcurrent()


def attempt(f, *a, **k):
    try:
        print(repr(f(*a, **k)))
    except BaseException as e:
        print(type(e).__name__, str(e).split(" 0x")[0].split("\n")[0])


def steps(x, *, k=0):
    print("in", x, k, getcurrent().parent is main)
    print("back", main.switch(x + 1))
    try:
        main.switch(1, 2, z=3)
    except ValueError as e:
        print("got", e)
    return (1,)


g = greenlet.greenlet(steps)
print(bool(g), g.dead, g.gr_frame, g.gr_context)
print(g.switch(1, k=5), bool(g), g.switch("a"), g.throw(ValueError("v")), g.dead, bool(g), g.switch(7), g.switch(a=1), g.switch(), g.switch(1, b=2))
attempt(g.throw)
attempt(g.throw, KeyError, "k")
attempt(g.throw, 5)
attempt(g.throw, ValueError(1), 2)
attempt(g.throw, ValueError, 2, 3)
attempt(setattr, g, "run", 1)
attempt(setattr, g, "parent", 1)
attempt(setattr, main, "parent", g)
attempt(setattr, g, "gr_context", 1)
attempt(lambda: g.run)
attempt(greenlet.greenlet().switch)
attempt(greenlet.greenlet(lambda: 1 / 0).switch)
attempt(greenlet.greenlet(lambda: sys.exit(3)).switch)
attempt(greenlet.greenlet(lambda: getcurrent().throw(GreenletExit("x"))).switch)
a = greenlet.greenlet(lambda x: x * 10)
b = greenlet.greenlet(lambda: 2, a)
attempt(setattr, a, "parent", b)
print(b.parent is a, b.switch(), a.dead, b.dead)

# generators, exceptions being handled and recursion belong to their own stack
seen = []


def walker(n):
    try:
        raise KeyError(n)
    except KeyError:
        main.switch(n)
        seen.append(repr(sys.exception()))
    gen = (main.switch(i) for i in range(3))
    return list(gen)


w = [greenlet.greenlet(walker) for _ in range(3)]
print([x.switch(i) for i, x in enumerate(w)], sys.exception(), [x.switch() for x in w], seen)
print([[x.switch(r) for x in w] for r in "abc"])


def deep(n): return main.switch("bottom") if n == 0 else deep(n - 1) + 1


ds = [greenlet.greenlet(deep) for _ in range(20)]
print({d.switch(400) for d in ds}, [d.switch(i) for i, d in enumerate(ds)])


# a greenlet nobody can reach any more ends
def waits(n):
    try:
        main.switch()
    except GreenletExit as e:
        print("killed", n, e)
        raise
    finally:
        print("finally", n)


g = greenlet.greenlet(waits)
g.switch(1)
del g
g = greenlet.greenlet(waits)
g.switch(2)
g = None
gc.collect()

# every greenlet has its own context
var = contextvars.ContextVar("var", default="none")
var.set("main")


def own(v):
    print(var.get())
    var.set(v)
    main.switch()
    print(var.get(), getcurrent().gr_context[var])


cs = [greenlet.greenlet(own) for _ in range(2)]
cs[1].gr_context = contextvars.copy_context()
for i, c in enumerate(cs):
    c.switch(i)
print(var.get(), [c.gr_context[var] for c in cs])
for c in cs:
    c.switch()


class Sub(greenlet.greenlet):
    def run(self, *a): return self.tag, a


s = Sub()
s.tag = "tag"
print(s.switch(1, 2), s.__dict__, isinstance(s, greenlet.greenlet))

events = []
old = greenlet.settrace(lambda *a: events.append((a[0], [x is main for x in a[1]])))
greenlet.greenlet(lambda: main.switch()).switch()
attempt(greenlet.greenlet(lambda: 1).throw)
greenlet.settrace(old)
print(old, events)


def elsewhere():
    attempt(g.switch)
    print(getcurrent() is main, getcurrent().parent, greenlet.greenlet(lambda x: x * 2).switch(21))


g = greenlet.greenlet(waits)
g.switch(3)
t = threading.Thread(target=elsewhere)
t.start()
t.join()
print(g.dead)
g.throw()


class Base(AsyncAttrs, DeclarativeBase): pass


class A(Base):
    __tablename__ = "a"
    id: Mapped[int] = mapped_column(primary_key=True)
    data: Mapped[str] = mapped_column(String(30))
    bs: Mapped[list["B"]] = relationship()


class B(Base):
    __tablename__ = "b"
    id: Mapped[int] = mapped_column(primary_key=True)
    a_id: Mapped[int] = mapped_column(ForeignKey("a.id"))
    n: Mapped[int]


async def program():
    e = create_async_engine("sqlite+aiosqlite://")
    async with e.begin() as c: await c.run_sync(Base.metadata.create_all)
    S = async_sessionmaker(e, expire_on_commit=False)
    async with S() as s:
        async with s.begin(): s.add_all([A(data=f"a{i}", bs=[B(n=i * j) for j in range(3)]) for i in range(4)])
    async with S() as s:
        for a in (await s.scalars(select(A).order_by(A.id).options(selectinload(A.bs)))): print(a.id, a.data, [b.n for b in a.bs])
        a = await s.get(A, 2); print([b.n for b in await a.awaitable_attrs.bs])
        print((await s.execute(select(func.sum(B.n)))).scalar_one())
        r = await s.stream(select(B.n).order_by(B.id)); print([x async for x in r.scalars()])
        try: await s.execute(select(func.nope(1)))
        except Exception as x: print(type(x).__name__, str(x)[:80])
    await e.dispose()


asyncio.run(program())

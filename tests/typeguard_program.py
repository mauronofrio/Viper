"""typeguard checks what a function gets and returns, without its source code; for test_packages.py."""
from typing import Optional, Iterator
from typeguard import typechecked, TypeCheckError
@typechecked
def f(a: int, *b: str, c: Optional[list[int]] = None, **k: float) -> str: return "x" * a if a else 3
@typechecked
class K:
    def m(self, x: "K") -> "K": return x
    @staticmethod
    def s(x: int) -> int: return x
    @classmethod
    def c(cls, x: int) -> int: return x
    @property
    def q(self) -> int: return "no"
@typechecked
def g(n: int) -> Iterator[int]:
    yield n
@typechecked
async def h(n: int) -> int: return n
def t(x):
    try: print(x())
    except TypeCheckError as e: print("TypeCheckError", e)
for x in (lambda: f(2), lambda: f("a"), lambda: f(0), lambda: f(1, "a", 2), lambda: f(1, c=["a"]), lambda: f(1, z="a"), lambda: K().m(1), lambda: type(K().m(K())).__name__,
          lambda: K.s("a"), lambda: K.c("a"), lambda: K().q, lambda: list(g(1)), lambda: list(g("a"))): t(x)
import asyncio
t(lambda: asyncio.run(h(1))); t(lambda: asyncio.run(h("a")))
print(f.__name__, K.m.__qualname__)

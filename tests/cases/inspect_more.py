import asyncio
import enum
import inspect


class M(type):
    def meta(cls): pass


class A(metaclass=M):
    data = 1

    def m(self, a, *b, c, **d): pass

    @classmethod
    def k(cls): pass

    @staticmethod
    def s(): pass

    @property
    def p(self): return 1


class B(A):
    def m(self): pass
    more = [2]


for a in inspect.classify_class_attrs(B):
    if not a.name.startswith("__") or a.name in ("__init__", "__new__", "__init_subclass__", "__eq__"):
        print(a.name, a.kind, a.defining_class.__name__)
print(inspect.getclasstree([A, B, int, bool]))
print(inspect.getclasstree([B, A], unique=True))
print(inspect.getargs(A.m.__code__), inspect.formatargvalues(["a", "b"], "c", "d", {"a": 1, "b": "x", "c": (), "d": {}}))
print(inspect.formatannotationrelativeto(A)(A), inspect.formatannotationrelativeto(3)(int))
print(inspect.BufferFlags.FULL, int(inspect.BufferFlags.RECORDS_RO), inspect.BufferFlags.ND | inspect.BufferFlags.FORMAT)


async def agen():
    yield 1
    yield 2


async def main():
    g = agen()
    print(inspect.getasyncgenstate(g))
    await anext(g)
    print(inspect.getasyncgenstate(g), g.ag_running, g.ag_frame is not None)
    await g.aclose()
    print(inspect.getasyncgenstate(g), g.ag_frame)

asyncio.run(main())

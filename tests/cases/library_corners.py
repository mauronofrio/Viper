import builtins
import collections
import io
import pickle
import pkgutil
import sys
import traceback

print(builtins.ExceptionGroup("a", [ValueError(1)]), issubclass(builtins.ExceptionGroup, builtins.BaseExceptionGroup), callable(builtins.anext), builtins.eval("1 + 1"))
traceback.print_list([("f.py", 3, "g", "x = 1")], file=sys.stdout)

for data in (b"abc", bytearray(b"xyz"), memoryview(b"12345678").cast("I")):
    p = pickle.PickleBuffer(data)
    print(p.raw().tobytes(), p.raw().format, bytes(p), pickle.loads(pickle.dumps(p, 5)), end=" ")
    out = []
    d = pickle.dumps([p, 1], 5, buffer_callback=out.append)
    print(len(out), pickle.loads(d, buffers=out)[1])
    try:
        pickle.dumps(p, 4)
    except pickle.PicklingError as e:
        print(e)
    p.release()
    try:
        p.raw()
    except ValueError as e:
        print(e)


class Zero(bytearray):
    def __reduce_ex__(self, protocol):
        return (Zero._make, (pickle.PickleBuffer(self),)) if protocol >= 5 else (Zero, (bytes(self),))

    @classmethod
    def _make(cls, b): return cls(memoryview(b))


z = Zero(b"data")
for proto in (4, 5):
    r = pickle.loads(pickle.dumps(z, proto))
    print(type(r).__name__, r)


@pkgutil.simplegeneric
def show(x): return "default"


@show.register(int)
def _(x): return "int"


print(show(3), show(True), show("a"), show.__name__)
print(pkgutil.find_loader("no_such_module_x"), pkgutil.find_loader("collections") is not None, pkgutil.get_loader("io") is not None, len(list(pkgutil.iter_importers())) > 1)

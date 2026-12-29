# the names of the C halves of standard modules, as some programs import them
import _asyncio
import _datetime
import _io
import _pickle
import _queue
import _signal
import _warnings
import io
import pickle
from _decimal import Decimal
from _io import BytesIO, StringIO

import _pyio

print(_io.BytesIO is io.BytesIO, BytesIO(b"a").read(), StringIO("b").read(), sorted(io.__all__))
print(_pickle.loads(_pickle.dumps([1])), _pickle.Pickler is pickle.Pickler, _datetime.date(2020, 1, 2), Decimal("1.5"), _queue.Empty.__name__, _signal.SIGINT == 2, callable(_warnings.warn), _asyncio.Future.__name__)
b = _pyio.BytesIO(b"one\ntwo\r\nthree")
t = _pyio.TextIOWrapper(b, encoding="ascii", newline=None)
print(t.readlines(), t.newlines)
r = _pyio.BufferedReader(_pyio.BytesIO(b"0123456789"), 4)
print(r.peek(1)[:2], r.read(3), r.tell(), r.read())


class A: pass
class B(A, int): pass
class C(A): __slots__ = ("x",)
class D(A, C if False else dict): pass


print(A.__base__, B.__base__, C.__base__, D.__base__, object.__base__, bool.__base__)

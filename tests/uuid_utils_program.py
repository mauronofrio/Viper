"""uuid_utils and meteorjson: what langsmith (langchain) and elasticsearch ask for; compared with CPython by test_packages.py."""
import copy
import pickle
import time
import uuid

import meteorjson
import uuid_utils
import uuid_utils.compat as compat
from uuid_utils import UUID


def show(f):
    try:
        print(repr(f()))
    except Exception as e:
        print(type(e).__name__, e)


TEXT = "12345678-1234-5678-9234-567812345678"
u = UUID(TEXT)
for name in ("bytes", "bytes_le", "fields", "hex", "int", "urn", "version", "variant", "node", "time", "time_low", "time_mid", "time_hi_version", "clock_seq", "clock_seq_hi_variant", "clock_seq_low", "is_safe"):
    print(name, getattr(u, name))
print(u, repr(u), int(u), hash(u) == hash(uuid.UUID(TEXT)), u == UUID(int=u.int), u == uuid.UUID(TEXT), u != UUID(int=1), u < UUID(int=1), sorted([u, UUID(int=1)]))
print(copy.copy(u), copy.deepcopy(u), pickle.loads(pickle.dumps(u)), {u: 1}[UUID(TEXT)], type(u).__module__, type(u))
for x in (TEXT.replace("-", ""), "{" + TEXT + "}", "urn:uuid:" + TEXT, TEXT.upper(), "x", "", TEXT[:-1], TEXT + "0", "1234567812345678-9234-567812345678", "{" + TEXT.replace("-", "") + "}", "12345678-12345-678-9234-567812345678", "é" * 16):
    show(lambda: UUID(x))
for k in ({"bytes": b"1" * 16}, {"bytes": b"12"}, {"bytes_le": u.bytes_le}, {"fields": u.fields}, {"int": 5}, {"int": -1}, {"int": 1 << 128}, {}, {"hex": TEXT, "int": 3}, {"hex": 5}, {"bytes": "s"}, {"fields": (1, 2)}, {"fields": (1, 2, 3, 4, 5, 1 << 48)},
          {"hex": TEXT, "version": 4}, {"hex": TEXT, "version": 7}, {"hex": TEXT, "version": 9}, {"int": 0, "version": 1}, {"fields": (1 << 32, 2, 3, 4, 5, 6)}):
    show(lambda: UUID(**k))
show(lambda: setattr(u, "x", 1))
show(lambda: u < 3)
show(lambda: u.timestamp)
for x in ("6ba7b810-9dad-11d1-80b4-00c04fd430c8", "1ec9414c-232a-6b00-b3c8-9f6bdeced846", "017f22e2-79b0-7cc3-98c4-dc0c0c07398f", "00000000-0000-0000-c000-000000000001", "00000000-0000-0000-e000-000000000001"):
    v = UUID(x)
    print(x, v.version, v.variant, v.time)
    show(lambda: v.timestamp)
for f in (uuid_utils.uuid3, uuid_utils.uuid5):
    print(f(uuid_utils.NAMESPACE_DNS, "python.org"), f(uuid.NAMESPACE_URL, b"\xff"))
    show(lambda: f("x", "y"))
    show(lambda: f(uuid_utils.NAMESPACE_DNS, 3))
print(compat.uuid5(uuid.NAMESPACE_DNS, "é"), compat.uuid3(uuid.NAMESPACE_DNS, "a"), type(compat.uuid4()) is uuid.UUID, compat.uuid4().version)
print(uuid_utils.uuid8(1, 2, 3), uuid_utils.uuid8(1 << 50, 1 << 13, 1 << 63), uuid_utils.uuid8().version)
a, b = uuid_utils.uuid1(5, 7), uuid_utils.uuid6(5, 7)
print(a.node, a.clock_seq, a.version, b.node, b.clock_seq, b.version, abs(a.timestamp - time.time() * 1000) < 2000, abs(b.timestamp - time.time() * 1000) < 2000, uuid_utils.uuid1().node == uuid_utils.getnode())
show(lambda: uuid_utils.uuid1(1 << 48))
many = [uuid_utils.uuid7() for _ in range(5000)]
print(many == sorted(many), len(set(many)), {x.version for x in many}, {x.variant for x in many}, abs(many[0].timestamp - time.time() * 1000) < 2000)
print(uuid_utils.uuid7(nanoseconds=1645557742000 * 10**6).timestamp, compat.uuid7(nanoseconds=10**18).hex[:12], len({uuid_utils.uuid1() for _ in range(3000)}), len({uuid_utils.uuid6() for _ in range(3000)}))
show(lambda: uuid_utils.uuid7(5))
print(uuid_utils.NIL, uuid_utils.MAX, uuid_utils.NAMESPACE_OID, uuid_utils.NAMESPACE_X500, uuid_utils.RFC_4122, uuid_utils.__version__, uuid_utils.reseed_rng())


class Mine(UUID):
    pass


print(Mine(TEXT), isinstance(Mine(TEXT), UUID), type(Mine(TEXT)).__name__)

print(meteorjson.dumps({"a": [1, 2.5, None], "u": uuid.UUID(TEXT)}, option=meteorjson.OPT_INDENT_2), meteorjson.loads(b'{"x": [1, "\\u00e8"]}'), meteorjson.__version__)
show(lambda: meteorjson.loads("[1,"))
show(lambda: meteorjson.dumps(object))
print(meteorjson.dumps([meteorjson.Fragment(b"[1]")]), meteorjson.JSONDecodeError.__mro__[1].__name__, meteorjson.Fragment)

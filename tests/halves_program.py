"""Packages with a compiled half and one in Python that does the same: msgpack, rapidfuzz, protobuf; for test_packages.py."""
import msgpack, datetime
v = {"a": [1, -1, 2**40, 1.5, None, True, b"xx", "é"], 3: {"n": [[]]}, "big": list(range(300)), "s": "x" * 70000}
b = msgpack.packb(v); print(len(b), b[:60], msgpack.unpackb(b, strict_map_key=False) == v)
u = msgpack.Unpacker(); u.feed(msgpack.packb([1, 2]) + msgpack.packb({"a": 1})[:2]); print(list(u))
class P: pass
print(msgpack.packb([P()], default=lambda o: "P"), msgpack.packb(datetime.datetime(2020, 1, 1, tzinfo=datetime.timezone.utc), datetime=True))
print(msgpack.unpackb(msgpack.packb(msgpack.ExtType(5, b"abc"))), msgpack.unpackb(msgpack.packb(msgpack.Timestamp(5, 7)), timestamp=3))
for bad in (b"", b"\xc1", b"\x92\x01", b"\x01\x02"):
    try: print(msgpack.unpackb(bad))
    except Exception as e: print(type(e).__name__)          # as below
try: msgpack.packb(P())
except TypeError as e: print("TypeError")

from rapidfuzz import fuzz, process, utils
from rapidfuzz.distance import Levenshtein, JaroWinkler, Hamming, Indel, LCSseq, DamerauLevenshtein, OSA
a, b = "fuzzy wuzzy was a bear", "wuzzy fuzzy was a BEAR!"
for f in ("ratio", "partial_ratio", "token_sort_ratio", "token_set_ratio", "token_ratio", "WRatio", "QRatio", "partial_token_sort_ratio"): print(f, getattr(fuzz, f)(a, b), getattr(fuzz, f)(a, b, processor=utils.default_process, score_cutoff=50))
print(process.extract("new york jets", ["Atlanta Falcons", "New York Jets", "New York Giants", "Dallas Cowboys"], scorer=fuzz.WRatio, limit=2, processor=utils.default_process))
print(process.extractOne("cowboys", ["Atlanta Falcons", "New York Jets", "Dallas Cowboys"]))
for m in (Levenshtein, JaroWinkler, Indel, LCSseq, DamerauLevenshtein, OSA): print(m.__name__, m.distance("kitten", "sitting"), m.normalized_similarity("kitten", "sitting"))
print(Levenshtein.editops("kitten", "sitting"), Levenshtein.opcodes("abc", "xbcd"), Hamming.distance("abc", "abd"))

from google.protobuf import struct_pb2, timestamp_pb2, json_format, text_format, descriptor_pb2, descriptor_pool, message_factory, wrappers_pb2, any_pb2
s = struct_pb2.Struct(); s.update({"a": 1, "b": [True, None, "é"], "c": {"d": 2.5}})
b = s.SerializeToString(deterministic=True); print(b); t = struct_pb2.Struct(); t.ParseFromString(b); print(t == s, json_format.MessageToJson(t, sort_keys=True)); print(text_format.MessageToString(wrappers_pb2.StringValue(value="x\n")))
f = descriptor_pb2.FileDescriptorProto(name="p.proto", package="p", syntax="proto3")
m = f.message_type.add(name="Person")
for i, (n, ty, lab) in enumerate((("name", 9, 1), ("age", 5, 1), ("tags", 9, 3), ("score", 1, 1), ("id", 4, 1))): m.field.add(name=n, number=i + 1, type=ty, label=lab)
pool = descriptor_pool.DescriptorPool(); pool.Add(f)
P = message_factory.GetMessageClass(pool.FindMessageTypeByName("p.Person"))
p = P(name="Ada", age=-3, tags=["x", "y"], score=1.5, id=2**63); d = p.SerializeToString(); print(d, P.FromString(d) == p); print(p, repr(p))
print(json_format.MessageToDict(p), json_format.Parse('{"name": "Z", "id": "5"}', P()))
for bad in (lambda: setattr(p, "age", "x"), lambda: setattr(p, "nope", 1), lambda: P.FromString(b"\x0a\xff"), lambda: P(age=2**40)):
    try: bad()
    except Exception as e: print(type(e).__name__)          # the texts of the two halves differ
x = timestamp_pb2.Timestamp(); x.FromJsonString("2020-01-02T03:04:05.5Z"); print(x.ToJsonString(), x.ToDatetime()); a = any_pb2.Any(); a.Pack(x); print(a.type_url, a.Is(timestamp_pb2.Timestamp.DESCRIPTOR))

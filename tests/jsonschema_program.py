# jsonschema, with referencing and Viper's own rpds: the same output as with Python
import pickle
from collections.abc import ItemsView, KeysView, Mapping, Set
import jsonschema
from jsonschema import Draft4Validator, Draft7Validator, Draft202012Validator, FormatChecker, ValidationError, validate
from jsonschema.exceptions import SchemaError, best_match, relevance
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012
from rpds import HashTrieMap, HashTrieSet, List, Queue, Stack

schema = {
    "$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object", "required": ["id", "name"], "additionalProperties": False,
    "properties": {"id": {"type": "integer", "minimum": 1}, "name": {"type": "string", "pattern": "^[a-z]+$", "maxLength": 5}, "tags": {"type": "array", "items": {"$ref": "#/$defs/tag"}, "uniqueItems": True},
                   "kind": {"enum": ["a", "b"]}, "any": {"anyOf": [{"type": "null"}, {"type": "number", "multipleOf": 0.5}]}, "mail": {"type": "string", "format": "email"}, "ip": {"format": "ipv4"}},
    "$defs": {"tag": {"type": "string", "minLength": 2}},
}
v = Draft202012Validator(schema, format_checker=FormatChecker())
for x in ({"id": 1, "name": "ann"}, {"id": 0, "name": "Ann Lee"}, {"name": 5, "tags": ["ab", "c", "ab"]}, [], {"id": 1, "name": "a", "kind": "c", "any": 1.3, "mail": "x", "ip": "1.2.3", "more": 1}, {"id": True, "name": "a", "any": None}):
    print(v.is_valid(x))
    for e in sorted(v.iter_errors(x), key=str):
        print("  ", e.message, list(e.absolute_path), list(e.absolute_schema_path), e.validator, e.validator_value, e.json_path)
    b = best_match(v.iter_errors(x))
    print(b and b.message)
try:
    validate({"id": "x", "name": "ann"}, schema)
except ValidationError as e:
    print(e)
try:
    validate(1, {"type": "nothing"})
except SchemaError as e:
    print(e.message, list(e.path))
for cls in (Draft4Validator, Draft7Validator, Draft202012Validator):
    print(cls.__name__, cls.is_valid(cls({"type": "integer"}), 1.0), cls.META_SCHEMA.get("$id", cls.META_SCHEMA.get("id")), cls.check_schema({"minimum": 1}))
registry = Registry().with_resources([("http://x/a", Resource.from_contents({"$schema": schema["$schema"], "type": "string"})), ("urn:b", DRAFT202012.create_resource({"$id": "urn:b", "$defs": {"z": {"$anchor": "zz", "type": "integer"}}}))])
w = Draft202012Validator({"properties": {"a": {"$ref": "http://x/a"}, "b": {"$ref": "urn:b#zz"}, "c": {"$ref": "http://nowhere"}}}, registry=registry)
print([e.message for e in w.iter_errors({"a": 1, "b": "s"})], w.is_valid({"a": "s", "b": 2}))
try:
    w.is_valid({"c": 1})
except Exception as e:
    print(type(e).__name__, e)
print(registry.resolver().lookup("urn:b#zz").contents, len(registry), sorted(registry))

m = HashTrieMap()
for i in range(1000):
    m = m.insert(i * 16, i)
half = m
for i in range(0, 1000, 2):
    half = half.remove(i * 16)
print(len(m), len(half), m[1600], half.get(1600), half.get(1616), sorted(half)[:3], sum(m.values()), sum(half.values()), m == half, m == HashTrieMap({i * 16: i for i in reversed(range(1000))}), hash(m) == hash(HashTrieMap(m.items())))
print(isinstance(m, Mapping), isinstance(m.keys(), KeysView), isinstance(m.items(), ItemsView), len(HashTrieMap({1: 2}, b=3)), sorted(HashTrieMap({1: 2}).items() | [(3, 4)]), pickle.loads(pickle.dumps(m)) == m)
s = HashTrieSet(range(50))
print(len(s | HashTrieSet(range(40, 60))), sorted(s & HashTrieSet(range(45, 60))), sorted(s ^ HashTrieSet(range(2, 52))), s == set(range(50)), s > {1, 2}, isinstance(s, Set), hash(s) == hash(frozenset(s)))
items = List([1, 2, 3])
print(items.push_front(0), items.rest, items.first, reversed(items), Stack([1, 2]).push(3).peek(), Queue([1, 2]).enqueue(3).dequeue(), list(Queue("ab").enqueue("c")))
for f in (lambda: m[-1], lambda: m.remove("x"), lambda: s.remove(-1), lambda: List().first, lambda: Queue().dequeue(), lambda: Stack().pop(), lambda: HashTrieMap([1]), lambda: hash(HashTrieMap({1: []})), lambda: hash(List([[]]))):
    try:
        print(f())
    except Exception as e:
        print(type(e).__name__, e)
long = List()
for i in range(300000):
    long = long.push_front(i)
print(len(long), sum(long))

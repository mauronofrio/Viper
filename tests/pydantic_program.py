# pydantic 2, with Viper's own pydantic_core: the same output as with Python
from datetime import date
from pydantic import BaseModel, Field, ValidationError, field_validator
class Address(BaseModel):
    city: str
    zip: str = Field(pattern=r'^\d{5}$')
class User(BaseModel):
    id: int
    name: str = Field(min_length=2)
    born: date | None = None
    tags: list[str] = []
    address: Address | None = None
    @field_validator('name')
    @classmethod
    def up(cls, v): return v.title()
u = User(id='3', name='ann lee', born='2020-01-02', tags=('a', 'b'), address={'city': 'Rome', 'zip': '00100'})
print(repr(u)); print(u.model_dump()); print(u.model_dump_json()); print(User.model_validate_json(u.model_dump_json()) == u)
try: User(id='x', name='a', address={'zip': '1'})
except ValidationError as e: print(e); print(e.errors())
print(User.model_json_schema())


# ---- the texts under the fields
from pydantic import BaseModel, ConfigDict, TypeAdapter
from pydantic.dataclasses import dataclass
from typing import TypedDict
class M(BaseModel):
    """doc"""
    model_config = ConfigDict(use_attribute_docstrings=True)
    a: int
    """The a.

        more
    """
    b: str = 'x'
    'the b'
    c: int
    d: int = 3; e_: int = 4
    """not me"""
def f():
    class M(BaseModel):
        model_config = ConfigDict(use_attribute_docstrings=True)
        z: 'int'
        """zed"""
    return M
@dataclass(config=ConfigDict(use_attribute_docstrings=True))
class D:
    q: int
    """queue"""
class Plain(BaseModel):
    a: int
    """no"""
class T(TypedDict):
    __pydantic_config__ = ConfigDict(use_attribute_docstrings=True)
    k: int
    """kk"""
class Sub(M):
    e: int
    """ee"""
for m in (M, f(), Sub, Plain): print({k: v.description for k, v in m.model_fields.items()})
print(TypeAdapter(D).json_schema(), TypeAdapter(T).json_schema())


# ---- type parameters, and names that hide them
from pydantic import BaseModel
import pydantic._internal._fields as F, pydantic._internal._namespace_utils as N
class Model[T](BaseModel):
    type T = int
    t: 'T'
print(Model.__type_params__, Model.__dict__.get('T'), Model.__annotations__, Model.__pydantic_generic_metadata__)
print(type(vars(Model).get('T')), Model.model_fields)
r = N.NsResolver()
with r.push(Model):
    g, l = r.types_namespace
    print(l['T'], type(l['T']), type(l), [sorted(k for k in d if not k.startswith('_'))[:12] if hasattr(d, '__iter__') else type(d) for d in l._namespaces])
print(Model[int].model_fields)
class Page[Item](BaseModel):
    items: list[Item]
PageItem = Page['Item']
class Item(BaseModel):
    id: int
print(PageItem, PageItem.__pydantic_generic_metadata__, PageItem.model_fields)
PageItem.model_rebuild()
print(PageItem.model_fields)


# ---- the values taken and written as they are, next to those that look like them
import json, warnings
from collections import deque
from datetime import datetime, time
from typing import Annotated, Optional, Union


def show(f):
    try: print(repr(f()))
    except Exception as e: print(type(e).__name__, ascii(str(e)))

class Small(BaseModel):
    i: int = 1
    s: str = "x"
    f: float = 1.5
    b: bool = False
    o: Optional[int] = None


class Limits(BaseModel):
    cf: Annotated[float, Field(gt=1)] = 2.0
    ci: Annotated[int, Field(lt=5)] = 1
    cs: Annotated[str, Field(max_length=3)] = "c"
    nf: Annotated[float, Field(allow_inf_nan=False)] = 1.0
    q: deque[int] = deque([1])
    u: Union[date, str, int] = 1
    l: list[int] = []
    small: list[Small] = []


class Num(int):
    pass


for data in ({"cf": 0.5}, {"ci": 7}, {"cs": "long"}, {"nf": float("inf")}, {"l": [1, True, "2", 3.0, Num(4)]}, {"l": [1, 2.5]}, {"u": "2024-01-02"}, {"u": True},
             {"small": [{}, {"i": 2, "s": "é\n", "o": 3}, {"f": 1, "b": 1}]}, {"small": [{"s": 1}]}):
    show(lambda: Limits.model_validate(data))
    show(lambda: Limits.model_validate_json(json.dumps(data)))
for m in (Small(), Small(s='"\x01é😀', f=1e-5, o=2**70), Small(f=1e22), Small.model_construct(s="\ud800"), Small.model_construct(i="no", s=Num(3)), Limits(small=[Small(), Small(o=1)]),
          Limits.model_construct(q=[1, 2], l=(1, 2))):
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        for f in (m.model_dump, m.model_dump_json):
            show(lambda: f())
            show(lambda: f(exclude_none=True))
        show(lambda: m.model_dump_json(indent=1, ensure_ascii=True))
        print([str(x.message) for x in w])
for text in ("2024-02-29T23:59:59.5+05:30", "2024-02-30", "2024-01-01 10:20", "1700000000", "2024-01-01T10:20:30.1234567Z", "0000-01-01"):
    show(lambda: TypeAdapter(datetime).validate_python(text))
    show(lambda: TypeAdapter(date).validate_python(text))
    show(lambda: TypeAdapter(time).validate_python(text[11:]))

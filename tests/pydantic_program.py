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

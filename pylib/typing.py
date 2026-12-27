"""Annotations are ignored by Viper, so typing only needs inert placeholders."""


class _Form:
    def __init__(self, name):
        self._name = name

    def __getitem__(self, item):
        return self

    def __call__(self, *a, **k):
        return self

    def __or__(self, o):
        return self

    def __ror__(self, o):
        return self

    def __repr__(self):
        return "typing." + self._name


class Generic:
    pass


class Protocol:
    pass


class _TypedDictMeta(type):
    def __call__(cls, *a, **k):
        return dict(*a, **k)


class TypedDict(metaclass=_TypedDictMeta):
    pass


class NamedTuple(tuple):
    def __init_subclass__(cls):
        import collections
        ann = cls.__dict__.get("__annotations__")
        if ann is not None:
            collections._setup_namedtuple(cls, list(ann), {k: cls.__dict__[k] for k in ann if k in cls.__dict__})


class TypeVar:
    def __init__(self, name, *constraints, bound=None, covariant=False, contravariant=False, default=None):
        self.__name__ = name

    def __repr__(self):
        return "~" + self.__name__


ParamSpec = TypeVar
Any = _Form("Any")
Optional = _Form("Optional")
Union = _Form("Union")
Callable = _Form("Callable")
ClassVar = _Form("ClassVar")
Final = _Form("Final")
Literal = _Form("Literal")
Annotated = _Form("Annotated")
Type = type
Self = _Form("Self")
NoReturn = _Form("NoReturn")
Never = _Form("Never")
TypeAlias = _Form("TypeAlias")
Concatenate = _Form("Concatenate")
Required = _Form("Required")
NotRequired = _Form("NotRequired")
List = list
Dict = dict
Set = set
FrozenSet = frozenset
Tuple = tuple
Text = str
AnyStr = _Form("AnyStr")
Iterable = _Form("Iterable")
Iterator = _Form("Iterator")
Generator = _Form("Generator")
Sequence = _Form("Sequence")
MutableSequence = _Form("MutableSequence")
Mapping = _Form("Mapping")
MutableMapping = _Form("MutableMapping")
Collection = _Form("Collection")
Container = _Form("Container")
Hashable = _Form("Hashable")
Sized = _Form("Sized")
Reversible = _Form("Reversible")
DefaultDict = _Form("DefaultDict")
Deque = _Form("Deque")
Counter = _Form("Counter")
OrderedDict = _Form("OrderedDict")
IO = _Form("IO")
TextIO = _Form("TextIO")
BinaryIO = _Form("BinaryIO")
Pattern = _Form("Pattern")
Match = _Form("Match")
SupportsInt = _Form("SupportsInt")
SupportsFloat = _Form("SupportsFloat")
TYPE_CHECKING = False


def cast(typ, val):
    return val


def overload(f):
    return f


def final(f):
    return f


def override(f):
    return f


def no_type_check(f):
    return f


def runtime_checkable(c):
    return c


def NewType(name, tp):
    return tp


def assert_never(x):
    raise AssertionError("Expected code to be unreachable, but got: " + repr(x))


def get_type_hints(obj):
    return dict(obj.__annotations__)

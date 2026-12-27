class auto:
    def __init__(self):
        self.value = None


class EnumMeta(type):
    def __iter__(cls):
        return iter(list(cls._member_map_.values()))

    def __len__(cls):
        return len(cls._member_map_)

    def __reversed__(cls):
        return reversed(list(cls._member_map_.values()))

    def __getitem__(cls, name):
        return cls.__members__[name]

    def __contains__(cls, x):
        return isinstance(x, cls) or x in cls._value2member_

    def __call__(cls, value, names=None):
        if names is not None:
            if isinstance(names, str):
                names = names.replace(",", " ").split()
            return type(cls)(value, (cls,), {n: i + 1 for i, n in enumerate(names)})
        if isinstance(value, cls):
            return value
        m = cls._value2member_.get(value)
        if m is None:
            m = cls._missing_(value)
        if m is None:
            raise ValueError(f"{value!r} is not a valid {cls.__name__}")
        return m

    def __repr__(cls):
        return f"<enum {cls.__name__!r}>"


EnumType = EnumMeta


class Enum(metaclass=EnumMeta):
    _member_map_ = {}
    __members__ = {}
    _value2member_ = {}

    def __init_subclass__(cls):
        own = cls.__dict__
        members, by_value, by_name = {}, {}, {}
        last = []
        ns = {}
        for name, value in own.items():
            if name.startswith("_") or callable(value) or isinstance(value, (property, staticmethod, classmethod)) \
                    or hasattr(type(value), "__get__"):
                continue
            ns[name] = value
        for name, value in ns.items():
            if isinstance(value, auto):
                value = cls._generate_next_value_(name, 1, len(last), last)
            if isinstance(value, tuple) and any(isinstance(x, auto) for x in value):
                value = tuple(cls._generate_next_value_(name, 1, len(last), last) if isinstance(x, auto) else x for x in value)
            args = value if isinstance(value, tuple) else (value,)
            m = object.__new__(cls, *args) if cls._data_type_ else object.__new__(cls)
            object.__setattr__(m, "_name_", name)
            object.__setattr__(m, "_value_", value)
            if hasattr(cls, "__init__") and cls._has_init_():
                m.__init__(*args)
            value = m._value_
            last.append(value)
            if value in by_value:
                m = by_value[value]
            else:
                by_value[value] = m
                members[name] = m
            by_name[name] = m
            setattr(cls, name, m)
        cls._member_map_ = members
        cls._value2member_ = by_value
        cls.__members__ = by_name

    _data_type_ = False

    @classmethod
    def _has_init_(cls):
        return any("__init__" in c.__dict__ for c in cls.__mro__ if c is not object)

    @staticmethod
    def _generate_next_value_(name, start, count, last_values):
        return max(last_values) + 1 if last_values else start

    @classmethod
    def _missing_(cls, value):
        return None

    @property
    def name(self):
        return self._name_

    @property
    def value(self):
        return self._value_

    def __repr__(self):
        return f"<{type(self).__name__}.{self._name_}: {self._value_!r}>"

    def __str__(self):
        return f"{type(self).__name__}.{self._name_}"

    def __format__(self, spec):
        return format(str(self), spec)

    def __hash__(self):
        return hash(self._name_)

    def __eq__(self, other):
        return self is other

    def __copy__(self):
        return self

    def __deepcopy__(self, memo):
        return self


class IntEnum(int, Enum):
    _data_type_ = True

    def __str__(self):
        return str(self._value_)

    def __format__(self, spec):
        return format(self._value_, spec)

    def __hash__(self):
        return hash(self._value_)

    def __eq__(self, other):
        return self._value_ == (other._value_ if isinstance(other, Enum) else other)


class StrEnum(str, Enum):
    _data_type_ = True

    @staticmethod
    def _generate_next_value_(name, start, count, last_values):
        return name.lower()

    def __str__(self):
        return self._value_

    def __format__(self, spec):
        return format(self._value_, spec)

    def __hash__(self):
        return hash(self._value_)

    def __eq__(self, other):
        return self._value_ == (other._value_ if isinstance(other, Enum) else other)


class Flag(Enum):
    @staticmethod
    def _generate_next_value_(name, start, count, last_values):
        return 1 << max(v.bit_length() for v in last_values) if last_values else 1

    @classmethod
    def _missing_(cls, value):
        if not isinstance(value, int):
            return None
        parts = [n for n, m in cls._member_map_.items() if m._value_ and m._value_ & value == m._value_]
        m = object.__new__(cls, value) if cls._data_type_ else object.__new__(cls)
        object.__setattr__(m, "_name_", "|".join(parts) if parts else None)
        object.__setattr__(m, "_value_", value)
        cls._value2member_[value] = m
        return m

    def _val(self, o):
        return o._value_ if isinstance(o, Flag) else o

    def __or__(self, o):
        return type(self)(self._value_ | self._val(o))

    def __and__(self, o):
        return type(self)(self._value_ & self._val(o))

    def __xor__(self, o):
        return type(self)(self._value_ ^ self._val(o))

    def __invert__(self):
        mask = 0
        for m in type(self)._member_map_.values():
            mask |= m._value_
        return type(self)(mask & ~self._value_)

    def __bool__(self):
        return bool(self._value_)

    def __contains__(self, o):
        return o._value_ & self._value_ == o._value_

    def __iter__(self):
        return iter([m for m in type(self) if m._value_ & self._value_ and m._value_ & (m._value_ - 1) == 0])

    def __repr__(self):
        c = type(self).__name__
        return f"<{c}.{self._name_}: {self._value_!r}>" if self._name_ else f"<{c}: {self._value_!r}>"

    def __str__(self):
        c = type(self).__name__
        return f"{c}.{self._name_}" if self._name_ else f"{c}({self._value_!r})"


class IntFlag(int, Flag):
    _data_type_ = True
    __or__ = Flag.__or__
    __and__ = Flag.__and__
    __xor__ = Flag.__xor__

    def __str__(self):
        return str(self._value_)

    def __hash__(self):
        return hash(self._value_)

    def __eq__(self, other):
        return self._value_ == (other._value_ if isinstance(other, Enum) else other)


def unique(cls):
    dup = [(n, m._name_) for n, m in cls.__members__.items() if n != m._name_]
    if dup:
        raise ValueError(f"duplicate values found in {cls!r}: " + ", ".join(f"{a} -> {b}" for a, b in dup))
    return cls


def _global_repr(self):
    return f"{type(self).__module__}.{self.name}"


def global_enum(cls, update_str=False):
    """The compiler also copies the members into the module's namespace."""
    cls.__repr__ = _global_repr
    return cls


def _simple_enum(etype=Enum, *, boundary=None, use_args=None):
    def convert(cls):
        ns = {k: v for k, v in cls.__dict__.items() if k not in ("__dict__", "__weakref__")}
        return type(etype)(cls.__name__, (etype,), ns)
    return convert


def verify(*checks):
    return lambda cls: cls


def member(x): return x


ReprEnum = Enum
EnumType = EnumMeta
property = property

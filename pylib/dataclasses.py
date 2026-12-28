class _Missing:
    def __repr__(self):
        return "MISSING"


MISSING = _Missing()
class _KW_ONLY_TYPE: pass


KW_ONLY = _KW_ONLY_TYPE()


class FrozenInstanceError(AttributeError):
    pass


class Field:
    def __init__(self, default=MISSING, default_factory=MISSING, init=True, repr=True, compare=True, hash=None,
                 kw_only=False, metadata=None):
        self.name = None
        self.type = None
        self.default = default
        self.default_factory = default_factory
        self.init = init
        self.repr = repr
        self.compare = compare
        self.hash = hash
        self.kw_only = kw_only
        self.metadata = metadata or {}


def field(*, default=MISSING, default_factory=MISSING, init=True, repr=True, compare=True, hash=None, kw_only=False,
          metadata=None):
    return Field(default, default_factory, init, repr, compare, hash, kw_only, metadata)


def _process(cls, init, repr_, eq, order, frozen, kw_only, unsafe_hash, slots, match_args):
    fields = {}
    for b in reversed(cls.__mro__[1:]):
        for n, f in b.__dict__.get("__dataclass_fields__", {}).items():
            fields[n] = f
    own = cls.__dict__
    initvars = []
    after_kw = kw_only
    for n, t in own.get("__annotations__", {}).items():
        given, t = t, t.strip("'\"") if isinstance(t, str) else repr(t) if type(t).__module__ in ("typing", "dataclasses") else ""
        if t.startswith("ClassVar") or t.startswith("typing.ClassVar"):
            continue
        if t in ("KW_ONLY", "dataclasses.KW_ONLY") or given is KW_ONLY:
            after_kw = True
            continue
        d = own.get(n, MISSING)
        f = d if isinstance(d, Field) else Field(d)
        if isinstance(f.default, (list, dict, set)):
            raise ValueError(f"mutable default {type(f.default)} for field {n} is not allowed: use default_factory")
        f.name, f.type = n, given
        f.kw_only = f.kw_only or after_kw
        f._initvar = t.startswith("InitVar") or t.startswith("dataclasses.InitVar")
        fields[n] = f
        if isinstance(d, Field):
            if d.default is MISSING:
                delattr(cls, n)
            else:
                setattr(cls, n, d.default)
    allf = list(fields.values())
    flds = [f for f in allf if not f._initvar]
    cls.__dataclass_fields__ = fields
    params = [f for f in allf if f.init and not f.kw_only]
    kwparams = [f for f in allf if f.init and f.kw_only]
    seen = False
    for f in params:
        if f.default is not MISSING or f.default_factory is not MISSING:
            seen = True
        elif seen:
            raise TypeError(f"non-default argument {f.name!r} follows default argument")
    names = [f.name for f in params]
    allnames = names + [f.name for f in kwparams]
    npar = len(params)
    has_post = hasattr(cls, "__post_init__")
    setter = object.__setattr__
    cname = cls.__name__
    simple = all(f.init and not f._initvar for f in allf) and not kwparams

    def __init__(self, *args, **kw):
        if simple and not kw and len(args) == npar:
            for i in range(npar):
                setter(self, names[i], args[i])
            if has_post:
                self.__post_init__()
            return
        if len(args) > npar:
            need = len([f for f in params if f.default is MISSING and f.default_factory is MISSING])
            cnt = str(npar + 1) if need == npar else f"from {need + 1} to {npar + 1}"
            raise TypeError(f"{cname}.__init__() takes {cnt} positional arguments but {len(args) + 1} were given")
        vals = dict(zip(names, args))
        for k, v in kw.items():
            if k not in allnames:
                raise TypeError(f"{cname}.__init__() got an unexpected keyword argument {k!r}")
            if k in vals:
                raise TypeError(f"{cname}.__init__() got multiple values for argument {k!r}")
            vals[k] = v
        post = []
        missing = [f.name for f in params if f.name not in vals and f.default is MISSING and f.default_factory is MISSING]
        kind = "positional"
        if not missing:
            missing = [f.name for f in kwparams if f.name not in vals and f.default is MISSING and f.default_factory is MISSING]
            kind = "keyword-only"
        if missing:
            q = [repr(m) for m in missing]
            text = q[0] if len(q) == 1 else " and ".join(q) if len(q) == 2 else ", ".join(q[:-1]) + ", and " + q[-1]
            raise TypeError(f"{cname}.__init__() missing {len(q)} required {kind} argument{'s' if len(q) > 1 else ''}: {text}")
        for f in allf:
            n = f.name
            if n in vals:
                v = vals[n]
            elif f.default_factory is not MISSING:
                v = f.default_factory()
            elif f.default is not MISSING:
                v = f.default
            else:
                continue
            if f._initvar:
                post.append(v)
            else:
                setter(self, n, v)
        if has_post:
            self.__post_init__(*post)

    def __repr__(self):
        return type(self).__name__ + "(" + ", ".join(f"{f.name}={getattr(self, f.name)!r}" for f in flds if f.repr) + ")"

    cmpn = [f.name for f in flds if f.compare]

    def key(self):
        return tuple([getattr(self, n) for n in cmpn])

    def __eq__(self, o):
        return key(self) == key(o) if type(o) is type(self) else NotImplemented

    def __hash__(self):
        return hash(tuple([getattr(self, f.name) for f in flds if (f.compare if f.hash is None else f.hash)]))
    if init and "__init__" not in own:
        cls.__init__ = __init__
    if repr_ and "__repr__" not in own:
        cls.__repr__ = __repr__
    if eq and "__eq__" not in own:
        cls.__eq__ = __eq__
    if match_args and "__match_args__" not in own:
        cls.__match_args__ = tuple(names)
    if order:
        cls.__lt__ = lambda a, b: key(a) < key(b) if type(b) is type(a) else NotImplemented
        cls.__le__ = lambda a, b: key(a) <= key(b) if type(b) is type(a) else NotImplemented
        cls.__gt__ = lambda a, b: key(a) > key(b) if type(b) is type(a) else NotImplemented
        cls.__ge__ = lambda a, b: key(a) >= key(b) if type(b) is type(a) else NotImplemented
    if "__hash__" not in own:
        if unsafe_hash or (eq and frozen):
            cls.__hash__ = __hash__
        elif eq:
            cls.__hash__ = None
    if frozen:
        def __setattr__(self, n, v):
            raise FrozenInstanceError(f"cannot assign to field {n!r}")

        def __delattr__(self, n):
            raise FrozenInstanceError(f"cannot delete field {n!r}")
        cls.__setattr__ = __setattr__
        cls.__delattr__ = __delattr__
    return cls


def dataclass(cls=None, *, init=True, repr=True, eq=True, order=False, unsafe_hash=False, frozen=False,
              match_args=True, kw_only=False, slots=False, weakref_slot=False):
    def wrap(c):
        return _process(c, init, repr, eq, order, frozen, kw_only, unsafe_hash, slots, match_args)
    return wrap if cls is None else wrap(cls)


class InitVar:
    def __init__(self, type): self.type = type
    def __class_getitem__(cls, type): return InitVar(type)

    def __repr__(self):
        t = self.type
        return f"dataclasses.InitVar[{t.__name__ if isinstance(t, type) else repr(t)}]"


def fields(obj):
    return tuple([f for f in obj.__dataclass_fields__.values() if not f._initvar])


def is_dataclass(obj):
    return hasattr(obj, "__dataclass_fields__")


def _conv(v, fac):
    if is_dataclass(v) and not isinstance(v, type):
        return fac([(f.name, _conv(getattr(v, f.name), fac)) for f in fields(v)])
    if isinstance(v, tuple) and hasattr(v, "_fields"):
        return type(v)(*[_conv(x, fac) for x in v])
    if isinstance(v, (list, tuple)):
        return type(v)([_conv(x, fac) for x in v])
    if isinstance(v, dict):
        return {_conv(k, fac): _conv(x, fac) for k, x in v.items()}
    return v


def asdict(obj, *, dict_factory=dict):
    return _conv(obj, dict_factory)


def astuple(obj):
    def conv(v):
        if is_dataclass(v):
            return tuple([conv(getattr(v, f.name)) for f in fields(v)])
        if isinstance(v, (list, tuple)):
            return type(v)([conv(x) for x in v])
        if isinstance(v, dict):
            return {conv(k): conv(x) for k, x in v.items()}
        return v
    return conv(obj)


def replace(obj, **changes):
    for f in fields(obj):
        if f.init and f.name not in changes:
            changes[f.name] = getattr(obj, f.name)
    return type(obj)(**changes)

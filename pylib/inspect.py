# The parts of inspect that do not need source code, bytecode or stack frames.
import _viper
import collections
import enum
import sys
import types
from functools import partial as _partial
from types import MethodType as _Method, ModuleType as _Module, FunctionType as _Function


class _empty: pass


class _void: pass


class ClassFoundException(Exception): pass


class EndOfBlock(Exception): pass


def isclass(object): return isinstance(object, type)
def ismodule(object): return isinstance(object, _Module)
def isfunction(object): return isinstance(object, _Function)
def ismethod(object): return isinstance(object, _Method)
def isbuiltin(object): return isinstance(object, types.BuiltinFunctionType)
def isroutine(object): return isinstance(object, (_Function, types.BuiltinFunctionType, _Method, types.MethodDescriptorType, types.WrapperDescriptorType, types.MethodWrapperType))
def ismethoddescriptor(object): return isinstance(object, (types.MethodDescriptorType, types.WrapperDescriptorType)) or isinstance(object, types.BuiltinFunctionType) and hasattr(object, "__objclass__")
def isgenerator(object): return isinstance(object, types.GeneratorType)
def iscoroutine(object): return isinstance(object, types.CoroutineType)
def isawaitable(object): return iscoroutine(object) or _viper.is_awaitable(object) or hasattr(type(object), "__await__")
def isasyncgen(object): return isinstance(object, types.AsyncGeneratorType)
def iscoroutinefunction(obj): return _kind(obj) == 2 or getattr(getattr(obj, "__func__", obj), "_is_coroutine_mark", False) is True
def isasyncgenfunction(obj): return _kind(obj) == 3


def markcoroutinefunction(func):
    getattr(func, "__func__", func)._is_coroutine_mark = True
    return func


def istraceback(object): return isinstance(object, types.TracebackType)
def isframe(object): return isinstance(object, types.FrameType)
def iscode(object): return isinstance(object, types.CodeType)
def isgetsetdescriptor(object): return False
def ismemberdescriptor(object): return isinstance(object, types.MemberDescriptorType)
def ismethodwrapper(object): return isinstance(object, types.MethodWrapperType)


CO_OPTIMIZED, CO_NEWLOCALS, CO_VARARGS, CO_VARKEYWORDS, CO_NESTED, CO_GENERATOR = 1, 2, 4, 8, 16, 32
CO_NOFREE, CO_COROUTINE, CO_ITERABLE_COROUTINE, CO_ASYNC_GENERATOR = 64, 128, 256, 512
TPFLAGS_IS_ABSTRACT = 1 << 20
GEN_CREATED, GEN_RUNNING, GEN_SUSPENDED, GEN_CLOSED = "GEN_CREATED", "GEN_RUNNING", "GEN_SUSPENDED", "GEN_CLOSED"
CORO_CREATED, CORO_RUNNING, CORO_SUSPENDED, CORO_CLOSED = "CORO_CREATED", "CORO_RUNNING", "CORO_SUSPENDED", "CORO_CLOSED"
AGEN_CREATED, AGEN_RUNNING, AGEN_SUSPENDED, AGEN_CLOSED = "AGEN_CREATED", "AGEN_RUNNING", "AGEN_SUSPENDED", "AGEN_CLOSED"


def getgeneratorstate(generator):
    if generator.gi_running:
        return GEN_RUNNING
    if generator.gi_suspended:
        return GEN_SUSPENDED
    return GEN_CLOSED if generator.gi_frame is None else GEN_CREATED


def getcoroutinestate(coroutine):
    if coroutine.cr_running:
        return CORO_RUNNING
    if coroutine.cr_suspended:
        return CORO_SUSPENDED
    return CORO_CLOSED if coroutine.cr_frame is None else CORO_CREATED


def _missing(f, names, positional, values):
    names = [repr(n) for n in names if n not in values]
    n, kind = len(names), "positional" if positional else "keyword-only"
    text = names[0] if n == 1 else " and ".join(names) if n == 2 else ", ".join(names[:-1]) + " and " + names[-1]
    raise TypeError(f"{f}() missing {n} required {kind} argument{'s' * (n != 1)}: {text}")


def getcallargs(func, /, *positional, **named):
    """The value of each parameter in the call func(*positional, **named), or the error of that call."""
    args, var, kw, defaults, only, only_defaults, _ = getfullargspec(func)
    f, defaults, values = func.__name__, defaults or (), {}
    if ismethod(func) and func.__self__ is not None:
        positional = (func.__self__,) + positional
    for name, v in zip(args, positional):
        values[name] = v
    if var:
        values[var] = tuple(positional[len(args):])
    if kw:
        values[kw] = {}
    for k, v in named.items():
        if k not in args and k not in only:
            if not kw:
                raise TypeError(f"{f}() got an unexpected keyword argument {k!r}")
            values[kw][k] = v
        elif k in values:
            raise TypeError(f"{f}() got multiple values for argument {k!r}")
        else:
            values[k] = v
    given, least = len(positional), len(args) - len(defaults)
    if given > len(args) and not var:
        more = len([k for k in only if k in values])
        many = f"from {least} to {len(args)}" if defaults else str(len(args))
        extra = f" positional argument{'s' * (given != 1)} (and {more} keyword-only argument{'s' * (more != 1)})" if more else ""
        raise TypeError(f"{f}() takes {many} positional argument{'s' * (bool(defaults) or len(args) != 1)} but {given}{extra} {'was' if given == 1 and not more else 'were'} given")
    if given < len(args):
        if any(k not in values for k in args[:least]):
            _missing(f, args[:least], True, values)
        for k, v in zip(args[least:], defaults):
            values.setdefault(k, v)
    for k in only:
        if k not in values and only_defaults and k in only_defaults:
            values[k] = only_defaults[k]
    if any(k not in values for k in only):
        _missing(f, only, False, values)
    return values


def isdatadescriptor(object):
    return not isclass(object) and not isroutine(object) and (isinstance(object, property) or hasattr(type(object), "__set__") or hasattr(type(object), "__delete__"))


def _kind(obj):
    """0 plain function or something else, 1 generator, 2 coroutine, 3 asynchronous generator."""
    while isinstance(obj, _partial):
        obj = obj.func
    if ismethod(obj):
        obj = obj.__func__
    return _viper.func_info(obj)[6] if isfunction(obj) else 0


def isgeneratorfunction(obj): return _kind(obj) == 1


def isabstract(object): return isclass(object) and bool(getattr(object, "__abstractmethods__", ()))


def _members(object, predicate, getter):
    out, done, names = [], set(), dir(object)
    mro = getmro(object) if isclass(object) else ()
    names += [k for c in (object.__bases__ if isclass(object) else ()) for k, v in c.__dict__.items() if isinstance(v, types.DynamicClassAttribute)]
    for name in names:
        try:
            v = getter(object, name)
            if name in done:                # a DynamicClassAttribute: the class has another value for the name
                raise AttributeError
        except AttributeError:
            for c in mro:
                if name in c.__dict__:
                    v = c.__dict__[name]
                    break
            else:
                continue
        if not predicate or predicate(v):
            out.append((name, v))
        done.add(name)
    out.sort(key=lambda p: p[0])
    return out


def getmembers(object, predicate=None): return _members(object, predicate, getattr)
def getmembers_static(object, predicate=None): return _members(object, predicate, getattr_static)


def getmro(cls): return cls.__mro__


def unwrap(func, *, stop=None):
    seen = [func]
    while hasattr(func, "__wrapped__") and not isclass(func) and (stop is None or not stop(func)):
        func = func.__wrapped__
        if any(func is s for s in seen):
            raise ValueError("wrapper loop when unwrapping {!r}".format(seen[0]))
        seen.append(func)
    return func


def cleandoc(doc):
    lines = doc.expandtabs().split("\n")
    margin = min([len(x) - len(x.lstrip(" ")) for x in lines[1:] if x.strip(" ")], default=0)
    lines = [lines[0].lstrip(" ")] + [x[margin:] for x in lines[1:]]
    while lines and not lines[-1]:
        lines.pop()
    while lines and not lines[0]:
        lines.pop(0)
    return "\n".join(lines)


def getdoc(object):
    doc = getattr(object, "__doc__", None)
    if doc is None and isclass(object):
        for c in object.__mro__[1:]:
            if c is not _object and getattr(c, "__doc__", None) is not None:
                doc = c.__doc__
                break
    elif doc is None and ismethod(object):
        name = object.__func__.__name__
        for c in type(object.__self__).__mro__:
            m = c.__dict__.get(name)
            if getattr(m, "__doc__", None) is not None:
                doc = m.__doc__
                break
    return cleandoc(doc) if isinstance(doc, str) else None


_object = object


def getmodule(object, _filename=None):
    if ismodule(object):
        return object
    return sys.modules.get(getattr(object, "__module__", None))


def _raw_mro(c): return type.__getattribute__(c, "__mro__")
def _raw_dict(c): return type.__getattribute__(c, "__dict__")


def _in_class(c, attr):
    for k in _raw_mro(c):
        d = _raw_dict(k)
        if attr in d and _shadowed_dict(type(k)) is _void:
            return d[attr]
    return _void


def _shadowed_dict(c):
    """What a class of the program has under the name __dict__, instead of the real one."""
    for k in _raw_mro(c):
        d = _raw_dict(k)
        if "__dict__" in d and k is not type and k is not object:
            return d["__dict__"]
    return _void


def getattr_static(obj, attr, default=_void):
    """An attribute without the code that looking it up could run: descriptors, __getattr__ and __getattribute__."""
    found, kind = _void, type(obj)
    if type not in _raw_mro(kind):
        cls = kind
        if _shadowed_dict(cls) is _void:
            try:
                found = dict.get(object.__getattribute__(obj, "__dict__"), attr, _void)
            except AttributeError:
                pass
            if found is not _void and isinstance(_in_class(cls, attr), types.MemberDescriptorType):
                found = _void               # Viper keeps the values of __slots__ there too
    else:
        cls = obj
    of_class = _in_class(cls, attr)
    if found is not _void and of_class is not _void:
        t = type(of_class)
        if _in_class(t, "__get__") is not _void and (_in_class(t, "__set__") is not _void or _in_class(t, "__delete__") is not _void) or isinstance(of_class, property):
            return of_class
    for r in (found, of_class):
        if r is not _void:
            return r
    if obj is cls:
        for k in _raw_mro(type(cls)):
            d = _raw_dict(k)
            if attr in d and _shadowed_dict(type(k)) is _void:
                return d[attr]
    if default is not _void:
        return default
    raise AttributeError(attr)


def get_annotations(obj, *, globals=None, locals=None, eval_str=False):
    ann = obj.__dict__.get("__annotations__") if isinstance(obj, type) else getattr(obj, "__annotations__", None)
    if ann is None and not callable(obj) and not isinstance(obj, _Module):
        raise TypeError(f"{obj!r} is not a module, class, or callable.")
    if not eval_str:
        return dict(ann or {})
    import _annoteval
    while hasattr(obj, "__wrapped__"):
        obj = obj.__wrapped__
    space = sys.modules[obj.__module__].__dict__ if hasattr(obj, "__module__") else getattr(obj, "__dict__", {})
    return {k: _annoteval.run(_annoteval.parse(v), globals or space, locals) if isinstance(v, str) else v for k, v in (ann or {}).items()}


def currentframe(): return sys._getframe(1)


Traceback = collections.namedtuple("Traceback", "filename lineno function code_context index")
FrameInfo = collections.namedtuple("FrameInfo", "frame filename lineno function code_context index")


def getframeinfo(frame, context=1):
    """The lines of the source are not there: code_context and index are None."""
    lineno = frame.tb_lineno if istraceback(frame) else frame.f_lineno
    frame = frame.tb_frame if istraceback(frame) else frame
    if not isframe(frame):
        raise TypeError("{!r} is not a frame or traceback object".format(frame))
    return Traceback(frame.f_code.co_filename, lineno, frame.f_code.co_name, None, None)


def getouterframes(frame, context=1):
    out = []
    while frame:
        out.append(FrameInfo(frame, *getframeinfo(frame, context)))
        frame = frame.f_back
    return out


def getinnerframes(tb, context=1):
    out = []
    while tb:
        out.append(FrameInfo(tb.tb_frame, *getframeinfo(tb, context)))
        tb = tb.tb_next
    return out


def stack(context=1): return getouterframes(sys._getframe(1), context)


def trace(context=1):
    exc = sys.exception()
    return getinnerframes(exc.__traceback__ if exc else None, context)


def getfile(object):
    """The path the file would have next to the program; the file itself is not there."""
    if ismodule(object):
        if getattr(object, "__file__", None):
            return object.__file__
        raise TypeError(f"{object!r} is a built-in module")
    if isclass(object):
        path = getattr(sys.modules.get(object.__module__), "__file__", None)
        if path:
            return path
        if object.__module__ == "__main__":
            raise OSError("source code not available")
        raise TypeError(f"{object!r} is a built-in class")
    if ismethod(object):
        object = object.__func__
    if isfunction(object):
        object = object.__code__
    if istraceback(object):
        object = object.tb_frame
    if isframe(object):
        object = object.f_code
    if iscode(object):
        return object.co_filename
    raise TypeError(f"module, class, method, function, traceback, frame, or code object was expected, got {type(object).__name__}")


def getsourcefile(object):
    try:
        getfile(object)             # a TypeError for what comes from no file
    except OSError:
        pass


def getsource(object): raise OSError("could not get source code")
def getsourcelines(object): raise OSError("could not get source code")
def getcomments(object): return None
def getmodulename(path):
    name = path.replace("\\", "/").rsplit("/", 1)[-1]
    return name[:-3] if name.endswith(".py") else name[:-4] if name.endswith((".pyc", ".pyw")) else None


class _ParameterKind(enum.IntEnum):
    POSITIONAL_ONLY = 0
    POSITIONAL_OR_KEYWORD = 1
    VAR_POSITIONAL = 2
    KEYWORD_ONLY = 3
    VAR_KEYWORD = 4

    def __str__(self): return self.name

    @property
    def description(self):
        return ("positional-only", "positional or keyword", "variadic positional", "keyword-only", "variadic keyword")[self.value]


_PO, _PK, _VP, _KO, _VK = _ParameterKind


def formatannotation(annotation, base_module=None):
    if getattr(annotation, "__module__", None) == "typing":
        words = repr(annotation).split("typing.")
        return "".join(w if i == 0 or not (words[i - 1][-1:].isalnum() or words[i - 1][-1:] in ("_", ".")) else "typing." + w for i, w in enumerate(words))
    if isinstance(annotation, type):
        return annotation.__qualname__ if annotation.__module__ in ("builtins", base_module) else annotation.__module__ + "." + annotation.__qualname__
    return repr(annotation)


class Parameter:
    POSITIONAL_ONLY, POSITIONAL_OR_KEYWORD, VAR_POSITIONAL, KEYWORD_ONLY, VAR_KEYWORD = _PO, _PK, _VP, _KO, _VK
    empty = _empty

    def __init__(self, name, kind, *, default=_empty, annotation=_empty):
        self._kind = _ParameterKind(kind)
        if default is not _empty and self._kind in (_VP, _VK):
            raise ValueError(f"{self._kind.description} parameters cannot have default values")
        if not isinstance(name, str):
            raise TypeError(f"name must be a str, not a {type(name).__name__}")
        if not name.isidentifier():
            raise ValueError(f"{name!r} is not a valid parameter name")
        self._name, self._default, self._annotation = name, default, annotation

    @property
    def name(self): return self._name
    @property
    def kind(self): return self._kind
    @property
    def default(self): return self._default
    @property
    def annotation(self): return self._annotation

    def replace(self, *, name=_void, kind=_void, annotation=_void, default=_void):
        return type(self)(self._name if name is _void else name, self._kind if kind is _void else kind,
                          default=self._default if default is _void else default,
                          annotation=self._annotation if annotation is _void else annotation)

    __replace__ = replace

    def __str__(self):
        s = self._name
        if self._annotation is not _empty:
            s += ": " + formatannotation(self._annotation)
        if self._default is not _empty:
            s += (" = " if self._annotation is not _empty else "=") + repr(self._default)
        return "*" + s if self._kind == _VP else "**" + s if self._kind == _VK else s

    def __repr__(self): return f'<{self.__class__.__name__} "{self}">'

    def _key(self): return self._name, self._kind, self._default, self._annotation
    def __hash__(self): return hash((self._name, self._kind))

    def __eq__(self, other):
        return self._key() == other._key() if isinstance(other, Parameter) else NotImplemented


class BoundArguments:
    def __init__(self, signature, arguments):
        self.arguments, self._signature = arguments, signature

    @property
    def signature(self): return self._signature

    @property
    def args(self):
        out = []
        for name, p in self._signature.parameters.items():
            if p.kind in (_VK, _KO) or name not in self.arguments:
                break
            if p.kind == _VP:
                out.extend(self.arguments[name])
            else:
                out.append(self.arguments[name])
        return tuple(out)

    @property
    def kwargs(self):
        out, started = {}, False
        for name, p in self._signature.parameters.items():
            if not started and (p.kind in (_VK, _KO) or name not in self.arguments):
                started = True
            if started and name in self.arguments:
                if p.kind == _VK:
                    out.update(self.arguments[name])
                else:
                    out[name] = self.arguments[name]
        return out

    def apply_defaults(self):
        new = {}
        for name, p in self._signature.parameters.items():
            if name in self.arguments:
                new[name] = self.arguments[name]
            elif p.default is not _empty:
                new[name] = p.default
            elif p.kind == _VP:
                new[name] = ()
            elif p.kind == _VK:
                new[name] = {}
        self.arguments = new

    def __eq__(self, other):
        return self is other or isinstance(other, BoundArguments) and self.signature == other.signature and self.arguments == other.arguments

    def __repr__(self):
        return "<{} ({})>".format(self.__class__.__name__, ", ".join(f"{k}={v!r}" for k, v in self.arguments.items()))


class Signature:
    empty = _empty

    def __init__(self, parameters=None, *, return_annotation=_empty, __validate_parameters__=True):
        params, top, default = {}, _PO, False
        for p in parameters or ():
            if __validate_parameters__:
                if p.kind < top:
                    raise ValueError(f"wrong parameter order: {top.description} parameter before {p.kind.description} parameter")
                top = p.kind
                if p.kind in (_PO, _PK):
                    if p.default is not _empty:
                        default = True
                    elif default:
                        raise ValueError("non-default argument follows default argument")
                if p.name in params:
                    raise ValueError(f"duplicate parameter name: {p.name!r}")
            params[p.name] = p
        self._parameters, self._return_annotation = params, return_annotation

    @classmethod
    def from_callable(cls, obj, *, follow_wrapped=True, globals=None, locals=None, eval_str=False):
        return _signature(obj, follow_wrapped, cls)

    @property
    def parameters(self): return self._parameters
    @property
    def return_annotation(self): return self._return_annotation

    def replace(self, *, parameters=_void, return_annotation=_void):
        return type(self)(self._parameters.values() if parameters is _void else parameters,
                          return_annotation=self._return_annotation if return_annotation is _void else return_annotation)

    __replace__ = replace

    def __eq__(self, other):
        return list(self._parameters.values()) == list(other._parameters.values()) and self._return_annotation == other._return_annotation \
            if isinstance(other, Signature) else NotImplemented

    def __hash__(self): return hash(tuple(self._parameters))

    def _bind(self, args, kwargs, partial=False):
        out, i, kwargs, extra = {}, 0, dict(kwargs), None
        params = list(self._parameters.values())
        for p in params:
            if p.kind == _VP:
                if i < len(args):
                    out[p.name] = tuple(args[i:])
                i = len(args)
            elif p.kind == _VK:
                extra = p
            elif p.kind != _KO and i < len(args):
                if p.name in kwargs and p.kind != _PO:
                    raise TypeError(f"multiple values for argument {p.name!r}")
                out[p.name] = args[i]
                i += 1
            elif p.kind == _PO:
                if p.name in kwargs and not any(q.kind == _VK for q in params) and p.default is _empty:
                    raise TypeError(f"{p.name!r} parameter is positional only, but was passed as a keyword")
                if p.default is _empty and not partial:
                    raise TypeError(f"missing a required argument: {p.name!r}")
            elif p.name in kwargs:
                out[p.name] = kwargs.pop(p.name)
            elif p.default is _empty and not partial:
                raise TypeError(f"missing a required argument: {p.name!r}")
            if p.kind == _KO and i < len(args):
                raise TypeError("too many positional arguments")
        if i < len(args):
            raise TypeError("too many positional arguments")
        if kwargs:
            if extra is None:
                raise TypeError(f"got an unexpected keyword argument {next(iter(kwargs))!r}")
            out[extra.name] = kwargs
        return BoundArguments(self, out)

    def bind(self, /, *args, **kwargs): return self._bind(args, kwargs)
    def bind_partial(self, /, *args, **kwargs): return self._bind(args, kwargs, True)

    def format(self, *, max_width=None):
        out, po, ko = [], False, True
        for p in self._parameters.values():
            if p.kind == _PO:
                po = True
            elif po:
                out.append("/")
                po = False
            if p.kind == _VP:
                ko = False
            elif p.kind == _KO and ko:
                out.append("*")
                ko = False
            out.append(str(p))
        if po:
            out.append("/")
        s = "(" + ", ".join(out) + ")"
        if max_width is not None and len(s) > max_width:
            s = "(\n    " + ",\n    ".join(out) + "\n)"
        return s if self._return_annotation is _empty else s + " -> " + formatannotation(self._return_annotation)

    def __str__(self): return self.format()
    def __repr__(self): return f"<{self.__class__.__name__} {self}>"


def _of_function(f, cls):
    names, npos, nposonly, nkw, var, kw, gen, defaults, kwdefaults = _viper.func_info(f)
    ann = f.__annotations__
    first = npos - len(defaults)
    ps = [Parameter(names[i], _PO if i < nposonly else _PK, default=defaults[i - first] if i >= first else _empty,
                    annotation=ann.get(names[i], _empty)) for i in range(npos)]
    rest = names[npos + nkw:]
    if var:
        ps.append(Parameter(rest[0], _VP, annotation=ann.get(rest[0], _empty)))
    ps += [Parameter(n, _KO, default=kwdefaults.get(n, _empty), annotation=ann.get(n, _empty)) for n in names[npos:npos + nkw]]
    if kw:
        ps.append(Parameter(rest[-1], _VK, annotation=ann.get(rest[-1], _empty)))
    return cls(ps, return_annotation=ann.get("return", _empty), __validate_parameters__=False)


def _without_first(sig, obj):
    ps = list(sig.parameters.values())
    if not ps or ps[0].kind in (_KO, _VK):
        raise ValueError("invalid method signature")
    return sig if ps[0].kind == _VP else sig.replace(parameters=ps[1:])


def _signature(obj, follow=True, cls=Signature):
    if not callable(obj):
        raise TypeError(f"{obj!r} is not a callable object")
    if isinstance(obj, _Method):
        return _without_first(_signature(obj.__func__, follow, cls), obj)
    if follow:
        obj = unwrap(obj, stop=lambda f: hasattr(f, "__signature__"))
        if isinstance(obj, _Method):
            return _signature(obj, follow, cls)
    own = getattr(obj, "__signature__", None)
    if own is not None:
        return own
    if isinstance(obj, _partial):
        sig = _signature(obj.func, follow, cls)
        given = sig.bind_partial(*obj.args, **obj.keywords).arguments
        ps, named = [], False
        for i, p in enumerate(sig.parameters.values()):
            if p.name in obj.keywords and p.kind in (_PK, _KO):
                named = True
                p = p.replace(kind=_KO, default=obj.keywords[p.name])
            elif p.name in given and p.kind in (_PO, _PK):
                continue
            elif named and p.kind == _PK:
                p = p.replace(kind=_KO)
            elif named and p.kind == _VP:
                continue
            ps.append(p)
        ps.sort(key=lambda p: p.kind)
        return cls(ps, __validate_parameters__=False)
    if isfunction(obj):
        return _of_function(obj, cls)
    if isclass(obj):
        for c in obj.__mro__:
            for name in ("__new__", "__init__"):
                f = c.__dict__.get(name)
                f = getattr(f, "__func__", f)
                if isfunction(f):
                    return _without_first(_signature(f, follow, cls), obj)
        if obj.__init__ is _object.__init__:
            return cls()
        raise ValueError(f"no signature found for builtin type {obj!r}")
    call = getattr(type(obj), "__call__", None)
    if isfunction(call):
        return _without_first(_signature(call, follow, cls), obj)
    raise ValueError(f"no signature found for builtin {obj!r}")


def signature(obj, *, follow_wrapped=True, globals=None, locals=None, eval_str=False):
    return _signature(obj, follow_wrapped)


from collections import namedtuple as _nt
FullArgSpec = _nt("FullArgSpec", "args, varargs, varkw, defaults, kwonlyargs, kwonlydefaults, annotations")


def getfullargspec(func):
    if isinstance(func, _Method):
        func = func.__func__
    args, var, kw, defaults, ko, kod, ann = [], None, None, [], [], {}, {}
    sig = _signature(func, False)
    if sig.return_annotation is not _empty:
        ann["return"] = sig.return_annotation
    for p in sig.parameters.values():
        if p.annotation is not _empty:
            ann[p.name] = p.annotation
        if p.kind in (_PO, _PK):
            args.append(p.name)
            if p.default is not _empty:
                defaults.append(p.default)
        elif p.kind == _VP:
            var = p.name
        elif p.kind == _VK:
            kw = p.name
        else:
            ko.append(p.name)
            if p.default is not _empty:
                kod[p.name] = p.default
    return FullArgSpec(args, var, kw, tuple(defaults) or None, ko, kod or None, ann)


def getasyncgenstate(agen):
    if agen.ag_running:
        return AGEN_RUNNING
    if agen.ag_frame is None:
        return AGEN_CLOSED
    return AGEN_SUSPENDED if agen.ag_suspended else AGEN_CREATED


class BufferFlags(enum.IntFlag):
    SIMPLE = 0
    WRITABLE = 1
    FORMAT = 4
    ND = 8
    STRIDES = 24
    C_CONTIGUOUS = 56
    F_CONTIGUOUS = 88
    ANY_CONTIGUOUS = 152
    INDIRECT = 280
    CONTIG = 9
    CONTIG_RO = 8
    STRIDED = 25
    STRIDED_RO = 24
    RECORDS = 29
    RECORDS_RO = 28
    FULL = 285
    FULL_RO = 284
    READ = 256
    WRITE = 512


Arguments = _nt("Arguments", "args, varargs, varkw")
ArgInfo = _nt("ArgInfo", "args varargs keywords locals")
Attribute = _nt("Attribute", "name kind defining_class object")


def getargs(co):
    if not iscode(co):
        raise TypeError(f"{co!r} is not a code object")
    names, n = list(co.co_varnames), co.co_argcount + co.co_kwonlyargcount
    rest = names[n:]
    varargs = rest.pop(0) if co.co_flags & CO_VARARGS else None
    return Arguments(names[:n], varargs, rest[0] if co.co_flags & CO_VARKEYWORDS else None)


def formatargvalues(args, varargs, varkw, locals, formatarg=str, formatvarargs=lambda name: "*" + name, formatvarkw=lambda name: "**" + name, formatvalue=lambda value: "=" + repr(value)):
    out = [formatarg(a) + formatvalue(locals[a]) for a in args]
    if varargs:
        out.append(formatvarargs(varargs) + formatvalue(locals[varargs]))
    if varkw:
        out.append(formatvarkw(varkw) + formatvalue(locals[varkw]))
    return "(" + ", ".join(out) + ")"


def formatannotationrelativeto(object):
    module = getattr(object, "__module__", None)
    return lambda annotation: formatannotation(annotation, module)


def getabsfile(object, _filename=None):
    import os
    return os.path.normcase(os.path.abspath(_filename or getsourcefile(object) or getfile(object)))


def walktree(classes, children, parent):
    out = []
    classes.sort(key=lambda c: (c.__module__, c.__name__))
    for c in classes:
        out.append((c, c.__bases__))
        if c in children:
            out.append(walktree(children[c], children, c))
    return out


def getclasstree(classes, unique=False):
    """Nested lists: after each class, the list of those derived from it."""
    children, roots = {}, []
    for c in classes:
        for parent in c.__bases__:
            below = children.setdefault(parent, [])
            if c not in below:
                below.append(c)
            if unique and parent in classes:
                break
        if not c.__bases__ and c not in roots:
            roots.append(c)
    return walktree(roots + [p for p in children if p not in classes], children, None)


def classify_class_attrs(cls):
    """What each name of dir(cls) is, and the class that defines it."""
    meta = tuple(c for c in type(cls).__mro__ if c not in (type, object))
    homes = (cls,) + cls.__mro__
    names = dir(cls) + [k for c in cls.__mro__ for k, v in c.__dict__.items() if isinstance(v, types.DynamicClassAttribute) and v.fget is not None]
    out, done = [], set()
    for name in names:
        home = got = entry = None
        if name not in done:
            try:
                if name != "__dict__":
                    got = getattr(cls, name)
            except Exception:
                pass
            else:
                home = getattr(got, "__objclass__", None) if name != "__dict__" else None
                if home not in homes:
                    home = None
                    for c in homes:
                        if name != "__dict__" and getattr(c, name, None) is got:
                            home = c
        for c in homes + meta:
            if name in c.__dict__:
                entry = c.__dict__[name]
                if home not in meta:
                    home = c
                break
        if home is None:
            continue
        obj = got if got is not None else entry
        if isinstance(entry, staticmethod) or isinstance(entry, types.BuiltinMethodType) and name == "__new__":
            kind, obj = "static method", entry
        elif isinstance(entry, classmethod) or name in ("__init_subclass__", "__subclasshook__") and home is object:
            kind, obj = "class method", entry
        elif isinstance(entry, property):
            kind, obj = "property", entry
        else:
            kind = "method" if isroutine(obj) else "data"
        out.append(Attribute(name, kind, home, obj))
        done.add(name)
    return out


__all__ = [n for n in globals() if n[0] != "_" and n not in ("sys", "enum", "types", "functools", "collections", "builtins", "namedtuple", "re", "os")]

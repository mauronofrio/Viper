"""eval, exec and compile: a tree made by `_pyparse` becomes nested closures, which then run.

The compiler loads this module only for programs that can reach one of the three. The text given to them is
the program's own data: functions and classes made here are ordinary ones for everything else.
"""
import _ast
import _viper
import builtins
import sys
import types
from _pyparse import parse as _parse

_BREAK, _CONTINUE, _RETURN = 1, 2, 3


class _Unset:
    def __repr__(self): return "<unset>"


_UNSET = _Unset()


_LOCALS = builtins.locals


class _Frame:
    __slots__ = ("v", "g", "l", "ret")

    def __init__(self, v, g, l):
        self.v, self.g, self.l, self.ret = v, g, l, None


# ---------- names ----------
class _Scope:
    def __init__(self, kind, parent, name="", node=None):
        self.kind, self.parent, self.name, self.node = kind, parent, name, node      # module, class, function or comp
        self.bound, self.globals, self.nonlocals, self.params = set(), set(), set(), []
        self.frame = parent.frame if kind == "comp" else self
        self.is_gen = self.is_async = False
        self.used, self.annotated, self.returns, self.directives, self.imported = set(), set(), [], {}, set()
        self.targets, self.walrus, self.iterating = set(), set(), parent.iterating if parent else 0      # of comprehensions
        self.cls = name if kind == "class" else parent.cls if parent else None      # for private names
        if kind != "comp":
            self.slots, self.cells, self.size = {}, set(), 0
        if kind == "function":
            q = "" if parent is None else parent.frame.qual()
            self.qualname = q + name

    def qual(self):
        """What goes before the name of something defined here."""
        if self.kind == "module":
            return ""
        return (self.parent.frame.qual() + self.name + ".") if self.kind == "class" else self.qualname + ".<locals>."

    def loops(self):
        return self.kind == "comp" or self.name == "<genexpr>"

    def slot(self, key):
        i = self.slots.get(key)
        if i is None:
            i = self.slots[key] = self.size
            self.size += 1
        return i

    def temp(self):
        self.size += 1
        return self.size - 1


def _mangle(name, scope):
    if scope.cls and name.startswith("__") and not name.endswith("__") and "." not in name:
        c = scope.cls.lstrip("_")
        return f"_{c}{name}" if c else name
    return name


def _error(msg, n, unit):
    raise SyntaxError(msg, (unit.filename, getattr(n, "lineno", 1), getattr(n, "col_offset", 0) + 1, unit.line(n), getattr(n, "end_lineno", None), (getattr(n, "end_col_offset", None) or 0) + 1))


def _key(n):
    """The value of a literal that is the key of a mapping pattern."""
    if isinstance(n, _ast.UnaryOp):
        return -_key(n.operand)
    if isinstance(n, _ast.BinOp):
        return _key(n.left) + _key(n.right) if isinstance(n.op, _ast.Add) else _key(n.left) - _key(n.right)
    return n.value


def _check_pattern(p, names, last, unit):
    """names: those the pattern has given a value so far; last: whether it may take everything."""
    def store(name, n):
        if name is not None:
            if name in names:
                _error(f"multiple assignments to name {name!r} in pattern", n, unit)
            names.append(name)

    t = type(p).__name__
    if t == "MatchAs":
        if p.pattern is not None:
            _check_pattern(p.pattern, names, last, unit)
        elif not last:
            _error((f"name capture {p.name!r}" if p.name else "wildcard") + " makes remaining patterns unreachable", p, unit)
        store(p.name, p)
    elif t == "MatchStar":
        store(p.name, p)
    elif t == "MatchSequence":
        if sum([isinstance(x, _ast.MatchStar) for x in p.patterns]) > 1:
            _error("multiple starred names in sequence pattern", p, unit)
        for x in p.patterns:
            _check_pattern(x, names, True, unit)
    elif t == "MatchClass":
        for i, a in enumerate(p.kwd_attrs):
            for j in range(i + 1, len(p.kwd_attrs)):
                if a == p.kwd_attrs[j]:
                    _error(f"attribute name repeated in class pattern: {a}", p.kwd_patterns[j], unit)
        for x in p.patterns + p.kwd_patterns:
            _check_pattern(x, names, True, unit)
    elif t == "MatchMapping":
        seen = set()
        for k in p.keys:
            if isinstance(k, (_ast.Constant, _ast.UnaryOp, _ast.BinOp)):
                v = _key(k)
                if v in seen:
                    _error(f"mapping pattern checks duplicate key ({v!r})", p, unit)
                seen.add(v)
            elif not isinstance(k, _ast.Attribute):
                _error("mapping pattern keys may only match literals and attribute lookups", p, unit)
        for x in p.patterns:
            _check_pattern(x, names, True, unit)
        store(p.rest, p)
    elif t == "MatchValue":
        if not isinstance(p.value, (_ast.Constant, _ast.UnaryOp, _ast.BinOp, _ast.Attribute)):
            _error("patterns may only match literals and attribute lookups", p, unit)
    elif t == "MatchOr":
        first = None
        for x in p.patterns:
            own = []
            _check_pattern(x, own, last and x is p.patterns[-1], unit)
            if first is None:
                first = own
            elif set(own) != set(first):
                _error("alternative patterns bind different names", p, unit)
        for name in first:
            store(name, p)


def _check_flow(nodes, loop, unit):
    """break and continue outside loops, cases after one that takes everything."""
    for n in nodes:
        t = type(n).__name__
        if t == "Break" or t == "Continue":
            if not loop:
                _error("'break' outside loop" if t == "Break" else "'continue' not properly in loop", n, unit)
        elif t in ("For", "AsyncFor", "While"):
            _check_flow(n.body, True, unit)
            _check_flow(n.orelse, loop, unit)
        elif t in ("FunctionDef", "AsyncFunctionDef", "ClassDef"):
            _check_flow(n.body, False, unit)
        elif t == "Match":
            for c in n.cases:
                _check_pattern(c.pattern, [], c is n.cases[-1] or c.guard is not None, unit)
                _check_flow(c.body, loop, unit)
        elif t in ("If", "With", "AsyncWith", "Try", "TryStar"):
            _check_flow(n.body, loop, unit)
            _check_flow(getattr(n, "orelse", ()), loop, unit)
            for h in getattr(n, "handlers", ()):
                _check_flow(h.body, loop, unit)
            _check_flow(getattr(n, "finalbody", ()), loop, unit)


class _Names:
    """First pass: the scopes, and what each name is in them."""

    def __init__(self, unit):
        self.unit, self.of, self.uses = unit, {}, []

    def run(self, tree):
        top = _Scope("module", None, "<module>", tree)
        self.of[id(tree)] = top
        if isinstance(tree.body, list):
            _check_flow(tree.body, False, self.unit)
        for x in tree.body if isinstance(tree.body, list) else [tree.body]:
            self.visit(x, top)
        for scope, name in self.uses:
            self.resolve(scope, name)
        return top

    def bind(self, name, s):
        name = _mangle(name, s)
        while s.kind == "comp" and name not in s.bound:
            s = s.parent
        s.bound.add(name)
        s.imported.discard(name)
        self.uses.append((s, name))

    def imports(self, name, s):
        new = _mangle(name, s) not in s.bound
        self.bind(name, s)
        if new:
            s.imported.add(_mangle(name, s))      # `global` may still follow

    def child(self, kind, s, name, node):
        c = self.of[id(node)] = _Scope(kind, s, name, node)
        return c

    def all(self, nodes, s):
        for x in nodes:
            if x is not None:
                self.visit(x, s)

    def visit(self, n, s):
        t = type(n).__name__
        f = getattr(self, "n_" + t, None)
        if f is not None:
            f(n, s)
            return
        for k in n._fields:
            v = getattr(n, k, None)
            if isinstance(v, _ast.AST):
                self.visit(v, s)
            elif isinstance(v, list):
                for x in v:
                    if isinstance(x, _ast.AST):
                        self.visit(x, s)

    def n_Name(self, n, s):
        if isinstance(n.ctx, _ast.Load):
            self.uses.append((s, _mangle(n.id, s)))
            s.used.add(_mangle(n.id, s))
            if n.id == "super":
                self.uses.append((s, "__class__"))
        else:
            self.bind(n.id, s)

    def n_AnnAssign(self, n, s):
        t = n.target
        if isinstance(t, _ast.Name):
            name = _mangle(t.id, s)
            if n.simple and s.kind != "module" and (name in s.globals or name in s.nonlocals):
                _error(f"annotated name '{t.id}' can't be {'global' if name in s.globals else 'nonlocal'}", n, self.unit)
            if n.simple or n.value is not None:
                self.bind(t.id, s)
            if n.simple:
                s.annotated.add(name)
        else:
            self.visit(t, s)
        if not self.unit.text_annotations:
            self.visit(n.annotation, s)
        if n.value is not None:
            self.visit(n.value, s)

    def n_Return(self, n, s):
        if n.value is not None:
            s.returns.append(n)
            self.visit(n.value, s)

    def n_AsyncFor(self, n, s):
        if not s.frame.is_async:
            _error(f"'async {'for' if isinstance(n, _ast.AsyncFor) else 'with'}' outside async function", n, self.unit)
        for k in n._fields:
            v = getattr(n, k, None)
            self.all([x for x in (v if isinstance(v, list) else [v]) if isinstance(x, _ast.AST)], s)

    n_AsyncWith = n_AsyncFor

    def n_NamedExpr(self, n, s):
        name = n.target.id
        if s.iterating:
            _error("assignment expression cannot be used in a comprehension iterable expression", n, self.unit)
        o = s
        while o.loops():
            if name in o.targets:
                _error(f"assignment expression cannot rebind comprehension iteration variable '{name}'", n, self.unit)
            o.walrus.add(name)
            o = o.parent
        if o is not s and o.kind == "class":
            _error("assignment expression within a comprehension cannot be used in a class body", n, self.unit)
        o = s
        while o.kind == "comp":
            o = o.parent
        if o.kind == "function" and o.name == "<genexpr>":
            o.nonlocals.add(n.target.id)
            p = o.parent
            while p.kind == "comp" or p.name == "<genexpr>":
                p.nonlocals.add(n.target.id)
                p = p.parent
            if p.kind == "module":
                o.nonlocals.discard(n.target.id)
                o.globals.add(n.target.id)
            else:
                self.bind(n.target.id, p)
            self.uses.append((o, n.target.id))
        else:
            self.bind(n.target.id, o)
        self.visit(n.value, s)

    def n_Global(self, n, s):
        for x in n.names:
            self.declared(x, n, s, "global")
            s.globals.add(_mangle(x, s))
            s.directives.setdefault(_mangle(x, s), n)

    def declared(self, x, n, s, what):
        name = _mangle(x, s)
        why = f"is parameter and {what}" if name in s.params else f"is used prior to {what} declaration" if name in s.used else f"can't be {what}" if name in s.annotated else f"is assigned to before {what} declaration" if name in s.bound and name not in s.imported else ""
        if why:
            _error(f"{'annotated ' if name in s.annotated and name not in s.used else ''}name '{x}' {why}", n, self.unit)

    def n_Nonlocal(self, n, s):
        if s.kind == "module":
            _error("nonlocal declaration not allowed at module level", n, self.unit)
        for x in n.names:
            self.declared(x, n, s, "nonlocal")
            x = _mangle(x, s)
            if x in s.globals:
                _error(f"name '{x}' is nonlocal and global", s.directives[x], self.unit)
            p = s.parent
            while p and not (p.kind == "function" and x in p.bound):
                p = p.parent
            if p is None:
                _error(f"no binding for nonlocal '{x}' found", n, self.unit)
            s.nonlocals.add(x)

    def n_Import(self, n, s):
        for a in n.names:
            self.imports(a.asname or a.name.split(".")[0], s)

    def n_ImportFrom(self, n, s):
        if n.module == "__future__" and any(a.name == "annotations" for a in n.names):
            self.unit.text_annotations = True
        for a in n.names:
            if a.name != "*":
                self.imports(a.asname or a.name, s)
            elif s.kind != "module":
                _error("import * only allowed at module level", n, self.unit)

    def n_ExceptHandler(self, n, s):
        if n.type:
            self.visit(n.type, s)
        if n.name:
            self.bind(n.name, s)
        self.all(n.body, s)

    def n_MatchAs(self, n, s):
        if n.pattern:
            self.visit(n.pattern, s)
        if n.name:
            self.bind(n.name, s)

    def n_MatchStar(self, n, s):
        if n.name:
            self.bind(n.name, s)

    def n_MatchMapping(self, n, s):
        self.all(n.keys + n.patterns, s)
        if n.rest:
            self.bind(n.rest, s)

    def yields(self, n, s):
        f = s.frame
        if s.loops() and not isinstance(n, _ast.Await):
            what = {"ListComp": "list comprehension", "SetComp": "set comprehension", "DictComp": "dict comprehension"}.get(type(s.node).__name__, "generator expression")
            _error(f"'yield' inside {what}", n, self.unit)
        if f.kind != "function":
            what = {"Await": "'await'", "YieldFrom": "'yield from'"}.get(type(n).__name__, "'yield'")
            _error(f"{what} outside function", n, self.unit)
        if isinstance(n, _ast.Await):
            if not f.is_async:
                _error("'await' outside async function", n, self.unit)
        else:
            if f.is_async and isinstance(n, _ast.YieldFrom):
                _error("'yield from' inside async function", n, self.unit)
            f.is_gen = True
        if getattr(n, "value", None) is not None:
            self.visit(n.value, s)

    n_Yield = n_YieldFrom = n_Await = yields

    def no_params(self, n):
        if getattr(n, "type_params", None):
            raise NotImplementedError("Viper: type parameters in exec() are not supported")

    def n_TypeAlias(self, n, s):
        """`type X[T] = v` is X = _alias("X", lambda T: v, ...)."""
        def at(x):
            x.lineno, x.col_offset, x.end_lineno, x.end_col_offset = n.lineno, n.col_offset, n.end_lineno, n.end_col_offset
            return x
        names = [_ast.arg(p.name) for p in n.type_params]
        of = lambda v: at(_ast.Constant(None)) if v is None else at(_ast.Lambda(_ast.arguments([], [at(_ast.arg(x.arg)) for x in names], None, [], [], None, []), v))
        kinds = [at(_ast.Tuple([at(_ast.Constant(x)) for x in (type(p).__name__, p.name)] + [of(getattr(p, "bound", None)), at(_ast.Constant(isinstance(getattr(p, "bound", None), _ast.Tuple))), of(getattr(p, "default_value", None))], _ast.Load())) for p in n.type_params]
        n._as = at(_ast.Assign([n.name], at(_ast.Call(at(_ast.Constant(_alias)), [at(_ast.Constant(n.name.id)), of(n.value), *kinds], []))))
        self.visit(n._as, s)

    def params(self, a, c):
        for x in a.posonlyargs + a.args + a.kwonlyargs + ([a.vararg] if a.vararg else []) + ([a.kwarg] if a.kwarg else []):
            name = _mangle(x.arg, c)
            if name in c.bound:
                _error(f"duplicate argument '{x.arg}' in function definition", x, self.unit)
            c.params.append(name)
            c.bound.add(name)
            c.slot((id(c), name))

    def annotations(self, n, s):
        if self.unit.text_annotations:
            return
        a = n.args
        for x in a.posonlyargs + a.args + a.kwonlyargs + ([a.vararg] if a.vararg else []) + ([a.kwarg] if a.kwarg else []):
            if x.annotation:
                self.visit(x.annotation, s)
        if n.returns:
            self.visit(n.returns, s)

    def n_FunctionDef(self, n, s):
        self.no_params(n)
        self.all(n.decorator_list + n.args.defaults + n.args.kw_defaults, s)
        self.annotations(n, s)
        self.bind(n.name, s)
        c = self.child("function", s, n.name, n)
        if n.name in s.globals:
            c.qualname = n.name
        c.is_async = isinstance(n, _ast.AsyncFunctionDef)
        self.params(n.args, c)
        self.all(n.body, c)
        if c.is_async and c.is_gen and c.returns:
            _error("'return' with value in async generator", c.returns[0], self.unit)

    n_AsyncFunctionDef = n_FunctionDef

    def n_Lambda(self, n, s):
        self.all(n.args.defaults + n.args.kw_defaults, s)
        c = self.child("function", s, "<lambda>", n)
        self.params(n.args, c)
        self.visit(n.body, c)

    def n_ClassDef(self, n, s):
        self.no_params(n)
        self.all(n.decorator_list + n.bases + n.keywords, s)
        self.bind(n.name, s)
        c = self.child("class", s, n.name, n)
        c.slot((id(c), "__class__"))
        c.cells.add((id(c), "__class__"))
        self.all(n.body, c)

    def comp(self, n, s):
        s.iterating += 1
        self.visit(n.generators[0].iter, s)
        s.iterating -= 1
        if isinstance(n, _ast.GeneratorExp):
            c = self.child("function", s, "<genexpr>", n)
            c.is_gen, c.is_async = True, _is_async(n)
            c.slot((id(c), ".0"))
        else:
            c = self.child("comp", s, "", n)
        for g in n.generators:
            self.targets(g.target, c)
        for i, g in enumerate(n.generators):
            self.targets(g.target, c, True)
            self.visit(g.target, c)
            if i:
                c.iterating += 1
                self.visit(g.iter, c)
                c.iterating -= 1
            self.all(g.ifs, c)
        if isinstance(n, _ast.DictComp):
            self.visit(n.key, c)
            self.visit(n.value, c)
        else:
            self.visit(n.elt, c)
        if c.kind == "comp" and not s.frame.is_async and _is_async(n):
            _error("asynchronous comprehension outside of an asynchronous function", n, self.unit)

    n_ListComp = n_SetComp = n_DictComp = n_GeneratorExp = comp

    def targets(self, t, c, reached=False):
        if isinstance(t, _ast.Name):
            c.bound.add(_mangle(t.id, c))
            if reached:
                if t.id in c.walrus:
                    _error(f"comprehension inner loop cannot rebind assignment expression target '{t.id}'", t, self.unit)
                c.targets.add(t.id)
        elif isinstance(t, (_ast.Tuple, _ast.List)):
            for x in t.elts:
                self.targets(x, c, reached)
        elif isinstance(t, _ast.Starred):
            self.targets(t.value, c, reached)

    def resolve(self, scope, name):
        """("global",), ("name",) for a lookup in the namespace, or ("slot", key)."""
        s, first = scope, True
        while s is not None:
            if name in s.globals and (s.kind != "class" or s is scope):      # what a class declares is for its body only
                return ("global",)
            if name in s.nonlocals:
                pass
            elif s.kind == "class":
                if s is scope and name in s.bound:
                    return ("name",)
                if name == "__class__" and s is not scope.frame:
                    return self.capture(scope, s, name)
            elif name in s.bound:
                if s.kind != "module":
                    return self.capture(scope, s, name)
            s = s.parent
        return ("name",) if scope.frame.kind == "module" or scope.kind == "class" else ("global",)      # a comprehension does not see the names of its class

    def capture(self, scope, owner, name):
        key = (id(owner), name)
        owner.frame.slot(key)
        f = scope.frame
        if f is not owner.frame:
            owner.frame.cells.add(key)
        while f is not owner.frame:
            f.slot(key)
            f.cells.add(key)
            f = f.parent.frame
        return "slot", key


# ---------- operators ----------
_BIN = {"Add": lambda a, b: a + b, "Sub": lambda a, b: a - b, "Mult": lambda a, b: a * b, "Div": lambda a, b: a / b, "FloorDiv": lambda a, b: a // b,
        "Mod": lambda a, b: a % b, "Pow": lambda a, b: a ** b, "LShift": lambda a, b: a << b, "RShift": lambda a, b: a >> b,
        "BitOr": lambda a, b: a | b, "BitXor": lambda a, b: a ^ b, "BitAnd": lambda a, b: a & b, "MatMult": lambda a, b: a @ b}


def _iadd(a, b):
    a += b
    return a


def _isub(a, b):
    a -= b
    return a


def _imul(a, b):
    a *= b
    return a


def _idiv(a, b):
    a /= b
    return a


def _ifloordiv(a, b):
    a //= b
    return a


def _imod(a, b):
    a %= b
    return a


def _ipow(a, b):
    a **= b
    return a


def _ilshift(a, b):
    a <<= b
    return a


def _irshift(a, b):
    a >>= b
    return a


def _ior(a, b):
    a |= b
    return a


def _ixor(a, b):
    a ^= b
    return a


def _iand(a, b):
    a &= b
    return a


def _imatmul(a, b):
    a @= b
    return a


_INPLACE = {"Add": _iadd, "Sub": _isub, "Mult": _imul, "Div": _idiv, "FloorDiv": _ifloordiv, "Mod": _imod, "Pow": _ipow, "LShift": _ilshift,
            "RShift": _irshift, "BitOr": _ior, "BitXor": _ixor, "BitAnd": _iand, "MatMult": _imatmul}
_CMP = {"Eq": lambda a, b: a == b, "NotEq": lambda a, b: a != b, "Lt": lambda a, b: a < b, "LtE": lambda a, b: a <= b, "Gt": lambda a, b: a > b,
        "GtE": lambda a, b: a >= b, "Is": lambda a, b: a is b, "IsNot": lambda a, b: a is not b, "In": lambda a, b: a in b, "NotIn": lambda a, b: a not in b}
_UN = {"USub": lambda a: -a, "UAdd": lambda a: +a, "Invert": lambda a: ~a, "Not": lambda a: not a}
_CONV = {114: repr, 115: str, 97: ascii}


def _written(name):
    """The builtins that are not part of the runtime."""
    if name in _MINE:
        return _MINE[name]
    if name in ("ExceptionGroup", "BaseExceptionGroup"):
        import _exceptiongroup
        return getattr(_exceptiongroup, name)
    if name == "anext":
        import _asyncgen
        return _asyncgen.anext
    return _UNSET


def _builtin(g, name):
    b = g.get("__builtins__", builtins)
    if b is builtins:
        v = getattr(builtins, name, True if name == "__debug__" else builtins if name == "__builtins__" else _UNSET)
    else:
        try:
            v = b[name] if not isinstance(b, types.ModuleType) else getattr(b, name)
        except (KeyError, AttributeError):
            v = _UNSET
    if v is _UNSET:
        v = _written(name) if b is builtins else _UNSET
        if v is _UNSET:
            raise NameError(f"name '{name}' is not defined", name=name)
    return v


def _load_name(fr, name):
    if fr.l is not fr.g:
        try:
            return fr.l[name]
        except KeyError:
            pass
    return _load_global(fr, name)


def _load_global(fr, name):
    g = fr.g
    v = g.get(name, _UNSET)
    return v if v is not _UNSET else _builtin(g, name)


def _alias(name, value, *params):
    """What a `type` statement makes; each function takes all the parameters."""
    import _typing as t
    made = []
    late = lambda f: None if f is None else lambda: f(*made)
    made += [t._param(kind, p, late(bound), several, late(default)) for kind, p, bound, several, default in params]
    return t.TypeAliasType(name, t._Lazy(late(value)), type_params=tuple(made))


class _Temp(_ast.expr):
    """A value already computed, in a slot of the frame."""
    _fields = ("index",)


def _has_yield(n):
    """Whether running n suspends the function it is in."""
    if isinstance(n, (_ast.Yield, _ast.YieldFrom, _ast.Await, _ast.AsyncFor, _ast.AsyncWith)):
        return True
    if isinstance(n, (_ast.Lambda, _ast.GeneratorExp)):
        inner = n.args.defaults + [d for d in n.args.kw_defaults if d] if isinstance(n, _ast.Lambda) else [n.generators[0].iter]
        return any(_has_yield(x) for x in inner)
    if isinstance(n, (_ast.FunctionDef, _ast.AsyncFunctionDef, _ast.ClassDef)):
        return any(_has_yield(x) for x in n.decorator_list)
    if isinstance(n, _ast.comprehension) and n.is_async:
        return True
    for k in n._fields:
        v = getattr(n, k, None)
        if isinstance(v, list):
            for x in v:
                if isinstance(x, _ast.AST) and _has_yield(x):
                    return True
        elif isinstance(v, _ast.AST) and _has_yield(v):
            return True
    return False


def _is_async(n):
    """Whether a generator expression is asynchronous."""
    return any(g.is_async for g in n.generators) or any(_has_yield(x) for x in ((n.key, n.value) if isinstance(n, _ast.DictComp) else (n.elt,))) or any(_has_yield(x) for i, g in enumerate(n.generators) for x in g.ifs + ([g.iter] if i else []))


def _clone(n):
    c = type(n).__new__(type(n))
    for k, v in n.__dict__.items():
        setattr(c, k, list(v) if isinstance(v, list) else v)
    return c


def _await(x):
    if isinstance(x, types.CoroutineType):
        return x.__await__()
    f = getattr(type(x), "__await__", None)
    if f is None:
        if _viper.is_awaitable(x):
            return x
        raise TypeError(f"object {type(x).__name__} can't be used in 'await' expression")
    return f(x)


class _Awaited:
    def __init__(self, gen): self.gen = gen
    def __await__(self): return self.gen


async def _coroutine(gen): return await _Awaited(gen)


class _Yielded:
    """A value an asynchronous generator gives, among those its awaits send to the event loop."""
    def __init__(self, value): self.value = value


class _Closing(BaseException):
    """GeneratorExit on its way to the `yield` where the body stopped: throwing that one would close each generator in between."""


def _give(x):
    try:
        return (yield _Yielded(x))
    except _Closing:
        raise GeneratorExit from None


class _Step:
    """Runs the body of an asynchronous generator up to its next value, _UNSET at the end."""
    def __init__(self, gen, x, throw): self.gen, self.x, self.throw = gen, x, throw

    def __await__(self):
        gen, x, throw = self.gen, self.x, self.throw
        while True:
            try:
                r = gen.throw(x) if throw else gen.send(x)
            except StopIteration:
                return _UNSET
            if isinstance(r, _Yielded):
                return r.value
            try:
                x, throw = (yield r), False
            except BaseException as e:
                x, throw = e, True


async def _asyncgen(gen):
    x, throw = None, False
    while True:
        v = await _Step(gen, x, throw)
        if v is _UNSET:
            return
        try:
            x, throw = (yield v), False
        except GeneratorExit:
            x, throw = _Closing(), True
        except BaseException as e:
            x, throw = e, True


def _merge(kw, more, f):
    if not hasattr(more, "keys"):
        raise TypeError(f"{getattr(f, '__qualname__', f)}() argument after ** must be a mapping, not {type(more).__name__}")
    for k in more.keys():
        if k in kw:
            raise TypeError(f"{getattr(f, '__qualname__', f)}() got multiple values for keyword argument '{k}'")
        if not isinstance(k, str):
            raise TypeError("keywords must be strings")
        kw[k] = more[k]


def _special(x, name, what):
    f = getattr(type(x), name, None)
    if f is None:
        raise TypeError(f"'{type(x).__name__}' object does not support the {what} protocol")
    return f


def _matches(e, t):
    """What `except t` does."""
    for c in t if isinstance(t, tuple) else (t,):
        if not (isinstance(c, type) and issubclass(c, BaseException)):
            raise TypeError("catching classes that do not inherit from BaseException is not allowed")
    return isinstance(e, t)


# ---------- code ----------
_ready = {}      # fingerprint of a source compiled when the program was built: (function of the namespace, names). See templates.py


class _Ready:
    """The code of such a source: runs as C++, in the interpreter only where its namespaces are not one plain dictionary."""

    def __init__(self, run, source, filename):
        self.made, self.source, self.filename = run, source, filename

    def run(self, g, l):
        if g is l and type(g) is dict:
            self.made(g)
        else:
            _Unit(_parse(self.source, self.filename, "exec"), self.filename, self.source).run(g, l)


class _Unit:
    """Makes the closures. Expressions are f(frame) -> value; statements f(frame) -> None, _BREAK, _CONTINUE or _RETURN.

    Statements that suspend the function are generators giving the same results (methods g_*).
    """

    def __init__(self, tree, filename, source=None, text_annotations=False):
        self.filename, self.source, self.text_annotations = filename, source, text_annotations
        self.tree, self.names = tree, _Names(self)
        self.top = self.names.run(tree)
        s = self.top
        if isinstance(tree, _ast.Expression):
            self.body, self.value = None, self.expr(tree.body, s)
        else:
            self.body, self.value = self.block(tree.body, s), None
            self.doc = self.docstring(tree.body)

    def run(self, g, l):
        fr = _Frame([_UNSET] * self.top.size, g, l)
        if self.value is not None:
            return self.value(fr)
        if self.doc is not None:
            (g if l is None else l)["__doc__"] = self.doc
        self.body(fr)

    def line(self, n):
        k = getattr(n, "lineno", 0)
        if not isinstance(self.source, str) or not k:
            return None
        lines = self.source.split("\n")
        return lines[k - 1] + "\n" if k <= len(lines) else None

    def segment(self, n):
        lines = self.source.split("\n")
        part = [x.encode() for x in lines[n.lineno - 1:n.end_lineno]]
        part[-1] = part[-1][:n.end_col_offset]
        part[0] = part[0][n.col_offset:]
        return b"\n".join(part).decode()

    @staticmethod
    def docstring(body):
        if body and isinstance(body[0], _ast.Expr) and isinstance(body[0].value, _ast.Constant) and isinstance(body[0].value.value, str):
            first, *rest = body[0].value.value.expandtabs().split("\n")
            margin = min([len(x) - len(x.lstrip(" ")) for x in rest if x.strip(" ")], default=0)
            return "\n".join([first.lstrip(" ")] + [x[min(margin, len(x) - len(x.lstrip(" "))):] for x in rest])
        return None

    # ---- names ----
    def load(self, name, s, n=None):
        ref = self.names.resolve(s, name)
        in_class = s.frame.kind == "class"
        if ref[0] == "slot":
            frame, key = s.frame, ref[1]
            i = frame.slots[key]
            if key in frame.cells:
                mine = any(key[0] == id(x) for x in self.up(s))

                def cell(fr):
                    x = fr.v[i][0]
                    if x is _UNSET:
                        if mine:
                            raise UnboundLocalError(f"cannot access local variable '{name}' where it is not associated with a value", name=name)
                        raise NameError(f"cannot access free variable '{name}' where it is not associated with a value in enclosing scope", name=name)
                    return x
                if in_class and not mine:
                    return lambda fr: fr.l[name] if name in fr.l else cell(fr)
                return cell

            def local(fr):
                x = fr.v[i]
                if x is _UNSET:
                    raise UnboundLocalError(f"cannot access local variable '{name}' where it is not associated with a value", name=name)
                return x
            return local
        if ref[0] == "global":
            return lambda fr: _load_global(fr, name)
        return lambda fr: _load_name(fr, name)

    @staticmethod
    def up(s):
        """The scopes that share the frame of s."""
        while s.kind == "comp":
            yield s
            s = s.parent
        yield s

    def setter(self, name, s):
        """f(frame, value)."""
        name = _mangle(name, s)
        ref = self.names.resolve(s, name)
        if ref[0] == "slot":
            i = s.frame.slots[ref[1]]
            if ref[1] in s.frame.cells:
                def f(fr, v): fr.v[i][0] = v
            else:
                def f(fr, v): fr.v[i] = v
        elif ref[0] == "global":
            def f(fr, v): fr.g[name] = v
        else:
            def f(fr, v): fr.l[name] = v
        return f

    def deleter(self, name, s):
        name = _mangle(name, s)
        ref, get = self.names.resolve(s, name), self.load(name, s)
        if ref[0] == "slot":
            put = self.setter(name, s)

            def f(fr):
                get(fr)
                put(fr, _UNSET)
            return f
        is_global = ref[0] == "global"

        def f(fr):
            d = fr.g if is_global else fr.l
            if name not in d:
                raise NameError(f"name '{name}' is not defined", name=name)
            del d[name]
        return f

    def target(self, t, s):
        """f(frame, value) that assigns to t."""
        if isinstance(t, _ast.Name):
            return self.setter(t.id, s)
        if isinstance(t, _ast.Attribute):
            obj, name = self.expr(t.value, s), _mangle(t.attr, s)

            def f(fr, v): setattr(obj(fr), name, v)
        elif isinstance(t, _ast.Subscript):
            obj, key = self.expr(t.value, s), self.expr(t.slice, s)

            def f(fr, v): obj(fr)[key(fr)] = v
        elif isinstance(t, (_ast.Tuple, _ast.List)):
            star = [i for i, x in enumerate(t.elts) if isinstance(x, _ast.Starred)]
            if len(star) > 1:
                _error("multiple starred expressions in assignment", t, self)
            parts = [self.target(x.value if isinstance(x, _ast.Starred) else x, s) for x in t.elts]
            n = len(parts)
            if star:
                k = star[0]
                after = n - k - 1

                def f(fr, v):
                    v = list(v)
                    if len(v) < n - 1:
                        raise ValueError(f"not enough values to unpack (expected at least {n - 1}, got {len(v)})")
                    v[k:len(v) - after] = [v[k:len(v) - after]]
                    for i in range(n):
                        parts[i](fr, v[i])
            else:
                def f(fr, v):
                    try:
                        it = iter(v)
                    except TypeError:
                        raise TypeError(f"cannot unpack non-iterable {type(v).__name__} object") from None
                    got = []
                    for x in it:
                        if len(got) == n:
                            raise ValueError(f"too many values to unpack (expected {n})")
                        got.append(x)
                    if len(got) < n:
                        raise ValueError(f"not enough values to unpack (expected {n}, got {len(got)})")
                    for i in range(n):
                        parts[i](fr, got[i])
        else:
            _error("cannot assign to this expression", t, self)
        return f

    # ---- expressions ----
    def expr(self, n, s):
        f = getattr(self, "x_" + type(n).__name__, None)
        if f is None:
            if isinstance(n, _ast.expr):
                _error("can't use starred expression here" if isinstance(n, _ast.Starred) else "invalid syntax", n, self)
            raise TypeError(f"expected some sort of expr, but got {n!r}")
        return f(n, s)

    def exprs(self, nodes, s): return [self.expr(x, s) for x in nodes]

    def x_Constant(self, n, s):
        v = n.value
        return lambda fr: v

    def x__Temp(self, n, s):
        i = n.index
        return lambda fr: fr.v[i]

    def x_Name(self, n, s): return self.load(_mangle(n.id, s), s, n)

    def x_Attribute(self, n, s):
        obj, name = self.expr(n.value, s), _mangle(n.attr, s)
        return lambda fr: getattr(obj(fr), name)

    def x_Subscript(self, n, s):
        obj, key = self.expr(n.value, s), self.expr(n.slice, s)
        return lambda fr: obj(fr)[key(fr)]

    def x_Slice(self, n, s):
        a, b, c = [self.expr(x, s) if x is not None else (lambda fr: None) for x in (n.lower, n.upper, n.step)]
        return lambda fr: slice(a(fr), b(fr), c(fr))

    def x_BinOp(self, n, s):
        a, b, op = self.expr(n.left, s), self.expr(n.right, s), type(n.op).__name__
        if op == "Add":
            return lambda fr: a(fr) + b(fr)
        if op == "Sub":
            return lambda fr: a(fr) - b(fr)
        if op == "Mult":
            return lambda fr: a(fr) * b(fr)
        f = _BIN[op]
        return lambda fr: f(a(fr), b(fr))

    def x_UnaryOp(self, n, s):
        a, f = self.expr(n.operand, s), _UN[type(n.op).__name__]
        return lambda fr: f(a(fr))

    def x_BoolOp(self, n, s):
        parts, stop = self.exprs(n.values, s), isinstance(n.op, _ast.Or)

        def f(fr):
            for p in parts:
                v = p(fr)
                if bool(v) == stop:
                    return v
            return v
        return f

    def x_Compare(self, n, s):
        a, ops, rest = self.expr(n.left, s), [_CMP[type(o).__name__] for o in n.ops], self.exprs(n.comparators, s)
        if len(ops) == 1:
            op, b = ops[0], rest[0]
            return lambda fr: op(a(fr), b(fr))

        def f(fr):
            x = a(fr)
            for i in range(len(ops)):
                y = rest[i](fr)
                r = ops[i](x, y)
                if not r:
                    return r
                x = y
            return r
        return f

    def x_IfExp(self, n, s):
        test, a, b = self.expr(n.test, s), self.expr(n.body, s), self.expr(n.orelse, s)
        return lambda fr: a(fr) if test(fr) else b(fr)

    def x_NamedExpr(self, n, s):
        v, put = self.expr(n.value, s), self.setter(n.target.id, s)

        def f(fr):
            x = v(fr)
            put(fr, x)
            return x
        return f

    def sequence(self, nodes, s):
        """f(frame) -> new list."""
        if not any(isinstance(x, _ast.Starred) for x in nodes):
            parts = self.exprs(nodes, s)
            return lambda fr: [p(fr) for p in parts]
        parts = [(isinstance(x, _ast.Starred), self.expr(x.value if isinstance(x, _ast.Starred) else x, s)) for x in nodes]

        def f(fr):
            out = []
            for star, p in parts:
                if star:
                    v = p(fr)
                    if not hasattr(type(v), "__iter__") and not hasattr(type(v), "__getitem__"):
                        raise TypeError(f"Value after * must be an iterable, not {type(v).__name__}")
                    out.extend(v)
                else:
                    out.append(p(fr))
            return out
        return f

    def x_List(self, n, s): return self.sequence(n.elts, s)

    def x_Tuple(self, n, s):
        f = self.sequence(n.elts, s)
        return lambda fr: tuple(f(fr))

    def x_Set(self, n, s):
        f = self.sequence(n.elts, s)
        return lambda fr: set(f(fr))

    def x_Dict(self, n, s):
        parts = [(self.expr(k, s) if k is not None else None, self.expr(v, s)) for k, v in zip(n.keys, n.values)]

        def f(fr):
            d = {}
            for k, v in parts:
                if k is None:
                    x = v(fr)
                    if not hasattr(x, "keys"):
                        raise TypeError(f"'{type(x).__name__}' object is not a mapping")
                    d.update(x)
                else:
                    x = k(fr)
                    d[x] = v(fr)
            return d
        return f

    def x_JoinedStr(self, n, s):
        parts = self.exprs(n.values, s)
        return lambda fr: "".join([p(fr) for p in parts])

    def x_FormattedValue(self, n, s):
        v, conv, spec = self.expr(n.value, s), _CONV.get(n.conversion), self.expr(n.format_spec, s) if n.format_spec else None

        def f(fr):
            x = v(fr)
            if conv:
                x = conv(x)
            return format(x, spec(fr) if spec else "")
        return f

    def x_Call(self, n, s):
        if isinstance(n.func, _ast.Name):
            f = self.known_call(n, s)
            if f is not None:
                return f
        if not n.keywords and not any(isinstance(x, _ast.Starred) for x in n.args):
            fn, a = self.expr(n.func, s), self.exprs(n.args, s)
            if not a and isinstance(n.func, _ast.Name):          # mine = locals; mine()
                here = self.locals_of(s)

                def f(fr):
                    c = fn(fr)
                    return here(fr) if c is _LOCALS else c()
                return f
            if not a:
                return lambda fr: fn(fr)()
            if len(a) == 1:
                a0 = a[0]
                return lambda fr: fn(fr)(a0(fr))
            if len(a) == 2:
                a0, a1 = a
                return lambda fr: fn(fr)(a0(fr), a1(fr))
        fn, args = self.expr(n.func, s), self.sequence(n.args, s)
        kws = [(k.arg, self.expr(k.value, s)) for k in n.keywords]

        def f(fr):
            c, a = fn(fr), args(fr)
            if not kws:
                return c(*a)
            kw = {}
            for k, v in kws:
                if k is None:
                    _merge(kw, v(fr), c)
                elif k in kw:
                    raise TypeError(f"{getattr(c, '__qualname__', c)}() got multiple values for keyword argument '{k}'")
                else:
                    kw[k] = v(fr)
            return c(*a, **kw)
        return f

    def known_call(self, n, s):
        """Builtins that need to know where they are called from."""
        name = n.func.id
        if name not in ("super", "globals", "locals", "vars", "dir", "eval", "exec") or self.names.resolve(s, name)[0] == "slot":
            return None
        plain, normal = self.load(name, s), None
        if name == "super":
            if n.args or s.frame.kind != "function" or not s.frame.params:
                return None
            cls, me = self.load("__class__", s), self.load(s.frame.params[0], s.frame)
            return lambda fr: plain(fr)(cls(fr), me(fr))
        if name in ("globals", "locals", "vars", "dir") and (n.args or n.keywords):
            return None
        if name in ("eval", "exec") and (n.keywords or len(n.args) != 1 or isinstance(n.args[0], _ast.Starred)):
            return None
        here = self.locals_of(s)
        mine = getattr(builtins, name, None)
        if name in ("eval", "exec"):
            src = self.expr(n.args[0], s)

            def f(fr):
                c = plain(fr)
                return c(src(fr), fr.g, here(fr)) if c is mine or c is _MINE[name] else c(src(fr))
        else:
            def f(fr):
                c = plain(fr)
                if c is not mine:
                    return c()
                return fr.g if name == "globals" else sorted(here(fr)) if name == "dir" else here(fr)
        return f

    def locals_of(self, s):
        frame = s.frame
        if frame.kind != "function":
            return lambda fr: fr.l

        def f(fr):
            out = {}
            for key, i in frame.slots.items():
                x = fr.v[i]
                if key in frame.cells:
                    x = x[0]
                if x is not _UNSET and key[1].isidentifier():
                    out[key[1]] = x
            return out
        return f

    # ---- functions ----
    def x_Lambda(self, n, s):
        c = self.names.of[id(n)]
        v = self.value(n.body, c) if c.is_gen else self.expr(n.body, c)
        return self.function(n, s, c, "<lambda>", lambda fr: v(fr), None)

    def function(self, n, s, c, name, run, doc):
        """f(frame) -> new function; run(frame) -> its result."""
        a, unit = n.args, self
        names = c.params
        npos, nkw = len(a.posonlyargs) + len(a.args), len(a.kwonlyargs)
        # the order of the runtime: positional, keyword-only, *args, **kwargs, as in `params`
        info = (name, c.qualname, tuple(names), npos, len(a.posonlyargs), nkw, a.vararg is not None, a.kwarg is not None, (3 if c.is_gen else 2) if c.is_async else 1 if c.is_gen else 0)
        defaults = self.exprs(a.defaults, s)
        kwdefaults = [None if d is None else self.expr(d, s) for d in a.kw_defaults]
        given = len(names)
        frame_cells = [(c.slots[k], k) for k in c.cells]
        own = [i for i, k in frame_cells if k[0] == id(c) or any(id(x) == k[0] for x in self.names.of.values() if x.kind == "comp" and x.frame is c)]
        free = [(i, s.frame.slots[k]) for i, k in frame_cells if i not in own]
        ann = self.annotations(n, s) if not isinstance(n, _ast.Lambda) else None

        def make(fr):
            g, outer = fr.g, fr.v
            cells = [(i, outer[j]) for i, j in free]

            def impl(args):
                v = args + [_UNSET] * (c.size - given)
                for i in own:
                    v[i] = [v[i]]
                for i, x in cells:
                    v[i] = x
                return run(_Frame(v, g, None))
            f = _viper.new_function(*info, tuple([d(fr) for d in defaults]), [_UNSET if d is None else d(fr) for d in kwdefaults], _UNSET, impl)
            f.__module__ = g.get("__name__", "builtins")
            _viper.function_globals(f, g)
            if doc is not None:
                f.__doc__ = doc
            if ann is not None:
                f.__annotations__ = ann(fr)
            return f
        return make

    def annotations(self, n, s):
        a, out = n.args, []
        for x in a.posonlyargs + a.args + ([a.vararg] if a.vararg else []) + a.kwonlyargs + ([a.kwarg] if a.kwarg else []):
            if x.annotation is not None:
                out.append((_mangle(x.arg, s), self.annotation(x.annotation, s)))
        if n.returns is not None:
            out.append(("return", self.annotation(n.returns, s)))
        if not out:
            return None
        return lambda fr: {k: v(fr) for k, v in out}

    def annotation(self, n, s):
        if self.text_annotations:
            text = n.value if isinstance(n, _ast.Constant) and isinstance(n.value, str) and self.source is None else self.segment(n)
            return lambda fr: text
        if isinstance(n, _ast.Starred):
            v = self.expr(n.value, s)
            return lambda fr: next(iter(v(fr)))
        return self.expr(n, s)

    def body_of(self, n, c):
        """run(frame) for the body of a def."""
        if c.is_gen or c.is_async:
            body = self.g_block(n.body, c)

            def gen(fr):
                yield from body(fr)
                return fr.ret
            if c.is_async and c.is_gen:
                return lambda fr: _asyncgen(gen(fr))
            return (lambda fr: _coroutine(gen(fr))) if c.is_async else gen
        block = self.block(n.body, c)

        def run(fr):
            block(fr)
            return fr.ret
        return run

    def s_FunctionDef(self, n, s):
        c = self.names.of[id(n)]
        make, put = self.function(n, s, c, n.name, self.body_of(n, c), self.docstring(n.body)), self.setter(n.name, s)
        decorators = self.exprs(n.decorator_list, s)

        def f(fr):
            ds = [d(fr) for d in decorators]
            v = make(fr)
            for d in reversed(ds):
                v = d(v)
            put(fr, v)
        return f

    s_AsyncFunctionDef = s_FunctionDef

    def s_ClassDef(self, n, s):
        c = self.names.of[id(n)]
        body, put, bases, decorators = self.block(n.body, c), self.setter(n.name, s), self.sequence(n.bases, s), self.exprs(n.decorator_list, s)
        kws = [(k.arg, self.expr(k.value, s)) for k in n.keywords]
        qualname, doc, name = c.parent.frame.qual() + n.name, self.docstring(n.body), n.name
        home = c.slots[(id(c), "__class__")]
        own = [i for i in [c.slots[k] for k in c.cells] if i != home]
        mine = {id(x) for x in self.names.of.values() if x.kind == "comp" and x.frame is c}
        free = [(c.slots[k], s.frame.slots[k]) for k in c.cells if k[0] != id(c) and k[0] not in mine]
        copied = {i for i, _ in free}

        def f(fr):
            ds = [d(fr) for d in decorators]
            bs = bases(fr)
            kw = {}
            for k, v in kws:
                if k is None:
                    _merge(kw, v(fr), name)
                else:
                    kw[k] = v(fr)

            def fill(ns):
                inner = _Frame([_UNSET] * c.size, fr.g, ns)
                for i in own:
                    if i not in copied:
                        inner.v[i] = [_UNSET]
                for i, j in free:
                    inner.v[i] = fr.v[j]
                inner.v[home] = cell
                ns["__module__"] = fr.g.get("__name__", "builtins")
                ns["__qualname__"] = qualname
                if doc is not None:
                    ns["__doc__"] = doc
                body(inner)
            cell = [_UNSET]
            v = cell[0] = types.new_class(name, tuple(bs), kw, fill)
            for d in reversed(ds):
                v = d(v)
            put(fr, v)
        return f

    # ---- comprehensions ----
    def comp(self, n, s, start, add):
        """start() -> container; add(frame, container)."""
        c = self.names.of[id(n)]
        gens = []
        for i, g in enumerate(n.generators):
            gens.append((self.expr(g.iter, c if i else s), self.target(g.target, c), self.exprs(g.ifs, c)))
        cells = [c.frame.slots[k] for k in c.frame.cells if k[0] == id(c)]
        plain = [c.frame.slots[(id(c), x)] for x in c.bound if (id(c), x) in c.frame.slots and (id(c), x) not in c.frame.cells]

        def level(fr, k, out):
            it, put, ifs = gens[k]
            last = k == len(gens) - 1
            for x in it(fr):
                put(fr, x)
                ok = True
                for t in ifs:
                    if not t(fr):
                        ok = False
                        break
                if ok:
                    if last:
                        add(fr, out)
                    else:
                        level(fr, k + 1, out)

        def f(fr):
            for i in cells:
                fr.v[i] = [_UNSET]
            for i in plain:
                fr.v[i] = _UNSET
            out = start()
            level(fr, 0, out)
            return out
        return f

    def x_ListComp(self, n, s):
        e = self.expr(n.elt, self.names.of[id(n)])

        def add(fr, out): out.append(e(fr))
        return self.comp(n, s, list, add)

    def x_SetComp(self, n, s):
        e = self.expr(n.elt, self.names.of[id(n)])

        def add(fr, out): out.add(e(fr))
        return self.comp(n, s, set, add)

    def x_DictComp(self, n, s):
        c = self.names.of[id(n)]
        k, v = self.expr(n.key, c), self.expr(n.value, c)

        def add(fr, out):
            x = k(fr)
            out[x] = v(fr)
        return self.comp(n, s, dict, add)

    def x_GeneratorExp(self, n, s):
        c = self.names.of[id(n)]
        first, elt = self.expr(n.generators[0].iter, s), self.expr(n.elt, c) if not c.is_async else None
        gens = [] if c.is_async else [(self.expr(g.iter, c) if i else (lambda fr: fr.v[0]), self.target(g.target, c), self.exprs(g.ifs, c)) for i, g in enumerate(n.generators)]
        inner = {id(x) for x in self.names.of.values() if x.kind == "comp" and x.frame is c} | {id(c)}
        own = [c.slots[k] for k in c.cells if k[0] in inner]
        free = [(c.slots[k], s.frame.slots[k]) for k in c.cells if k[0] not in inner]

        if c.is_async:
            out = _ast.ListComp(n.elt, n.generators)
            self.names.of[id(out)] = c
            self.names.kept = getattr(self.names, "kept", []) + [out]
            steps = self.g_comp(out, s, lambda fr: fr.v[0])

        def level(fr, k):
            it, put, ifs = gens[k]
            for x in it(fr):
                put(fr, x)
                ok = True
                for t in ifs:
                    if not t(fr):
                        ok = False
                        break
                if ok:
                    if k == len(gens) - 1:
                        yield elt(fr)
                    else:
                        yield from level(fr, k + 1)

        def f(fr):
            v = [_UNSET] * c.size
            v[0] = first(fr) if c.is_async else iter(first(fr))
            for i in own:
                v[i] = [_UNSET]
            for i, j in free:
                v[i] = fr.v[j]
            inner = _Frame(v, fr.g, fr.l)
            return _asyncgen(steps(inner)) if c.is_async else level(inner, 0)
        return f

    # ---- statements ----
    def s_TypeAlias(self, n, s): return self.stmt(n._as, s)

    def stmt(self, n, s):
        f = getattr(self, "s_" + type(n).__name__, None)
        if f is None:
            if isinstance(n, _ast.stmt):
                raise NotImplementedError(f"Viper: {type(n).__name__} statements in exec() are not supported")
            raise TypeError(f"expected some sort of stmt, but got {n!r}")
        return f(n, s)

    def block(self, nodes, s):
        parts = [self.stmt(x, s) for x in nodes if not isinstance(x, (_ast.Pass, _ast.Global, _ast.Nonlocal))]
        if len(parts) == 1:
            return parts[0]

        def f(fr):
            for p in parts:
                r = p(fr)
                if r:
                    return r
        return f

    def s_Pass(self, n, s): return lambda fr: None
    s_Global = s_Nonlocal = s_Pass

    def s_Expr(self, n, s):
        v = self.expr(n.value, s)
        if s is self.top and isinstance(self.tree, _ast.Interactive):
            def f(fr): sys.displayhook(v(fr))
        else:
            def f(fr): v(fr)
        return f

    def s_Assign(self, n, s):
        v, targets = self.expr(n.value, s), [self.target(t, s) for t in n.targets]
        if len(targets) == 1:
            t0 = targets[0]

            def f(fr): t0(fr, v(fr))
        else:
            def f(fr):
                x = v(fr)
                for t in targets:
                    t(fr, x)
        return f

    def s_AugAssign(self, n, s):
        op, v, t = _INPLACE[type(n.op).__name__], self.expr(n.value, s), n.target
        if isinstance(t, _ast.Name):
            get, put = self.load(_mangle(t.id, s), s), self.setter(t.id, s)

            def f(fr): put(fr, op(get(fr), v(fr)))
        elif isinstance(t, _ast.Attribute):
            obj, name = self.expr(t.value, s), _mangle(t.attr, s)

            def f(fr):
                o = obj(fr)
                setattr(o, name, op(getattr(o, name), v(fr)))
        else:
            obj, key = self.expr(t.value, s), self.expr(t.slice, s)

            def f(fr):
                o, k = obj(fr), key(fr)
                o[k] = op(o[k], v(fr))
        return f

    def s_AnnAssign(self, n, s):
        put = self.target(n.target, s) if n.value is not None else None
        v = self.expr(n.value, s) if n.value is not None else None
        keep = n.simple and s.kind != "function"
        ann = self.annotation(n.annotation, s) if s.kind != "function" else None
        name = _mangle(n.target.id, s) if n.simple else ""

        def f(fr):
            if put:
                put(fr, v(fr))
            if ann:
                a = ann(fr)
                if keep:
                    if "__annotations__" not in fr.l:
                        fr.l["__annotations__"] = {}
                    fr.l["__annotations__"][name] = a
        return f

    def s_Return(self, n, s):
        if s.frame.kind != "function":
            _error("'return' outside function", n, self)
        if n.value is None:
            return lambda fr: _RETURN
        v = self.expr(n.value, s)

        def f(fr):
            fr.ret = v(fr)
            return _RETURN
        return f

    def s_Break(self, n, s): return lambda fr: _BREAK
    def s_Continue(self, n, s): return lambda fr: _CONTINUE

    def s_Delete(self, n, s):
        parts = [self.delete(t, s) for t in n.targets]

        def f(fr):
            for p in parts:
                p(fr)
        return f

    def delete(self, t, s):
        if isinstance(t, _ast.Name):
            return self.deleter(t.id, s)
        if isinstance(t, _ast.Attribute):
            obj, name = self.expr(t.value, s), _mangle(t.attr, s)
            return lambda fr: delattr(obj(fr), name)
        if isinstance(t, _ast.Subscript):
            obj, key = self.expr(t.value, s), self.expr(t.slice, s)

            def f(fr): del obj(fr)[key(fr)]
            return f
        return self.s_Delete(_ast.Delete(t.elts), s)

    def s_Raise(self, n, s):
        e, cause = self.expr(n.exc, s) if n.exc else None, self.expr(n.cause, s) if n.cause else None

        def f(fr):
            if e is None:
                raise
            if cause is None:
                raise e(fr)
            x = e(fr)
            raise x from cause(fr)
        return f

    def s_Assert(self, n, s):
        test, msg = self.expr(n.test, s), self.expr(n.msg, s) if n.msg else None

        def f(fr):
            if not test(fr):
                raise AssertionError(msg(fr)) if msg else AssertionError()
        return f

    def s_If(self, n, s):
        test, a, b = self.expr(n.test, s), self.block(n.body, s), self.block(n.orelse, s) if n.orelse else None

        def f(fr):
            if test(fr):
                return a(fr)
            if b:
                return b(fr)
        return f

    def s_While(self, n, s):
        test, body, orelse = self.expr(n.test, s), self.block(n.body, s), self.block(n.orelse, s) if n.orelse else None

        def f(fr):
            while test(fr):
                r = body(fr)
                if r:
                    if r == _BREAK:
                        return None
                    if r == _RETURN:
                        return r
            if orelse:
                return orelse(fr)
        return f

    def s_For(self, n, s):
        it, put, body, orelse = self.expr(n.iter, s), self.target(n.target, s), self.block(n.body, s), self.block(n.orelse, s) if n.orelse else None

        def f(fr):
            for x in it(fr):
                put(fr, x)
                r = body(fr)
                if r:
                    if r == _BREAK:
                        return None
                    if r == _RETURN:
                        return r
            if orelse:
                return orelse(fr)
        return f

    def s_With(self, n, s):
        if len(n.items) > 1:
            inner = _ast.With(n.items[1:], n.body, None)
            n = _ast.With(n.items[:1], [inner], None)
        cm, put, body = self.expr(n.items[0].context_expr, s), self.target(n.items[0].optional_vars, s) if n.items[0].optional_vars else None, self.block(n.body, s)

        def f(fr):
            m = cm(fr)
            enter, leave = _special(m, "__enter__", "context manager"), _special(m, "__exit__", "context manager")
            x = enter(m)
            try:
                if put:
                    put(fr, x)
                r = body(fr)
            except BaseException as e:
                if not leave(m, type(e), e, e.__traceback__):
                    raise
                return None
            leave(m, None, None, None)
            return r
        return f

    def handlers(self, n, s, block):
        return [(self.expr(h.type, s) if h.type else None, self.setter(h.name, s) if h.name else None, block(h.body, s)) for h in n.handlers]

    def s_Try(self, n, s):
        body, handlers = self.block(n.body, s), self.handlers(n, s, self.block)
        orelse, final = self.block(n.orelse, s) if n.orelse else None, self.block(n.finalbody, s) if n.finalbody else None

        def main(fr):
            try:
                r = body(fr)
            except BaseException as e:
                for kind, put, h in handlers:
                    if kind is None or _matches(e, kind(fr)):
                        if put is None:
                            return h(fr)
                        put(fr, e)
                        try:
                            return h(fr)
                        finally:
                            put(fr, _UNSET)
                raise
            return orelse(fr) if orelse and not r else r

        if handlers and any(h.name for h in n.handlers) and s.frame.kind != "function":      # the name is deleted afterwards
            fix = [_mangle(h.name, s) for h in n.handlers if h.name]
            inner = main

            def main(fr):
                try:
                    return inner(fr)
                finally:
                    for x in fix:
                        for d in (fr.l, fr.g):
                            if d is not None and d.get(x) is _UNSET:
                                del d[x]
        if not final:
            return main

        def f(fr):
            try:
                r = main(fr)
            except BaseException:
                r = final(fr)
                if r:
                    return r
                raise
            kept = fr.ret
            q = final(fr)
            if q:
                return q
            fr.ret = kept
            return r
        return f

    def s_Import(self, n, s):
        parts = [(a.name, self.setter(a.asname or a.name.split(".")[0], s), a.asname) for a in n.names]

        def f(fr):
            for name, put, as_name in parts:
                m = _import(fr.g, name, None, 0)
                if as_name:
                    for x in name.split(".")[1:]:
                        m = getattr(m, x)
                put(fr, m)
        return f

    def s_ImportFrom(self, n, s):
        module, level = n.module or "", n.level or 0
        if module == "__future__":
            return lambda fr: None
        if n.names[0].name == "*":
            def f(fr):
                m = _import(fr.g, module, ("*",), level)
                names = getattr(m, "__all__", None)
                if names is None:
                    names = [x for x in dir(m) if not x.startswith("_")]
                for x in names:
                    fr.l[x] = getattr(m, x)
            return f
        parts = [(a.name, self.setter(a.asname or a.name, s)) for a in n.names]
        names = tuple([p[0] for p in parts])

        def f(fr):
            m = _import(fr.g, module, names, level)
            for name, put in parts:
                try:
                    v = getattr(m, name)
                except AttributeError:
                    at = getattr(m, "__file__", None)
                    raise ImportError(f"cannot import name {name!r} from {getattr(m, '__name__', '<unknown module name>')!r} ({at or 'unknown location'})", name=getattr(m, "__name__", None), path=at, name_from=name) from None
                put(fr, v)
        return f

    # ---- match ----
    def s_Match(self, n, s):
        subject, cases = self.expr(n.subject, s), [(self.pattern(c.pattern, s), self.expr(c.guard, s) if c.guard else None, self.block(c.body, s)) for c in n.cases]

        def f(fr):
            v = subject(fr)
            for p, guard, body in cases:
                if _match_case(p, fr, v) and (guard is None or guard(fr)):
                    return body(fr)
        return f

    def pattern(self, p, s):
        """f((frame, captures), value) -> whether it matches; see _match_case."""
        t = type(p).__name__
        if t == "MatchValue":
            x = self.expr(p.value, s)
            return lambda fr, v: v == x(fr[0])
        if t == "MatchSingleton":
            k = p.value
            return lambda fr, v: v is k
        if t == "MatchAs":
            inner, put = self.pattern(p.pattern, s) if p.pattern else None, self.setter(p.name, s) if p.name else None

            def f(fr, v):
                if inner and not inner(fr, v):
                    return False
                if put:
                    fr[1].append((put, v))
                return True
            return f
        if t == "MatchOr":
            parts = [self.pattern(x, s) for x in p.patterns]

            def f(fr, v):
                n = len(fr[1])
                for x in parts:
                    if x(fr, v):
                        return True
                    del fr[1][n:]
                return False
            return f
        if t == "MatchSequence":
            star = next((i for i, x in enumerate(p.patterns) if isinstance(x, _ast.MatchStar)), -1)
            rest = self.setter(p.patterns[star].name, s) if star >= 0 and p.patterns[star].name else None
            before = [self.pattern(x, s) for x in (p.patterns[:star] if star >= 0 else p.patterns)]
            after = [self.pattern(x, s) for x in p.patterns[star + 1:]] if star >= 0 else []
            size = len(before) + len(after)

            def f(fr, v):
                match v:
                    case [*_]:
                        pass
                    case _:
                        return False
                k = len(v)
                if k < size or star < 0 and k != size:
                    return False
                for i in range(len(before)):
                    if not before[i](fr, v[i]):
                        return False
                if rest:
                    fr[1].append((rest, [v[i] for i in range(len(before), k - len(after))]))
                for i in range(len(after)):
                    if not after[i](fr, v[k - len(after) + i]):
                        return False
                return True
            return f
        if t == "MatchMapping":
            parts = [(self.expr(k, s), self.pattern(x, s)) for k, x in zip(p.keys, p.patterns)]
            rest = self.setter(p.rest, s) if p.rest else None

            def f(fr, v):
                match v:
                    case {}:
                        pass
                    case _:
                        return False
                seen = []
                for k, x in parts:
                    k = k(fr[0])
                    y = v.get(k, _UNSET)
                    if y is _UNSET or not x(fr, y):
                        return False
                    seen.append(k)
                if rest:
                    fr[1].append((rest, {k: v[k] for k in v if k not in seen}))
                return True
            return f
        if t == "MatchClass":
            cls, parts = self.expr(p.cls, s), [self.pattern(x, s) for x in p.patterns]
            named = [(k, self.pattern(x, s)) for k, x in zip(p.kwd_attrs, p.kwd_patterns)]

            def f(fr, v):
                c = cls(fr[0])
                if not isinstance(c, type):
                    raise TypeError("called match pattern must be a class")
                if not isinstance(v, c):
                    return False
                if parts:
                    names = getattr(c, "__match_args__", None)
                    if names is None and issubclass(c, _SELF):
                        if len(parts) > 1:
                            raise TypeError(f"{c.__name__}() accepts 1 positional sub-pattern ({len(parts)} given)")
                        if not parts[0](fr, v):
                            return False
                    else:
                        names = names or ()
                        if len(names) < len(parts):
                            raise TypeError(f"{c.__name__}() accepts {len(names)} positional sub-pattern{'s' if len(names) != 1 else ''} ({len(parts)} given)")
                        for i in range(len(parts)):
                            x = getattr(v, names[i], _UNSET)
                            if x is _UNSET or not parts[i](fr, x):
                                return False
                for k, q in named:
                    x = getattr(v, k, _UNSET)
                    if x is _UNSET or not q(fr, x):
                        return False
                return True
            return f
        raise TypeError(f"expected some sort of pattern, but got {p!r}")

    # ---- statements that suspend ----
    def g_block(self, nodes, s):
        parts = [(True, self.g_stmt(x, s)) if _has_yield(x) else (False, self.stmt(x, s)) for x in nodes]

        def f(fr):
            for suspends, p in parts:
                r = (yield from p(fr)) if suspends else p(fr)
                if r:
                    return r
        return f

    def g_stmt(self, n, s):
        f = getattr(self, "g_" + type(n).__name__, None)
        if f is not None:
            return f(n, s)
        if isinstance(n, _ast.Expr) and isinstance(n.value, _ast.Yield) and (n.value.value is None or not _has_yield(n.value.value)):
            v = self.expr(n.value.value, s) if n.value.value is not None else (lambda fr: None)
            if s.frame.is_async:
                def f(fr): yield from _give(v(fr))
            else:
                def f(fr): yield v(fr)
            return f
        n, out = _clone(n), []
        for k in ("value", "exc", "cause", "test", "msg"):
            v = getattr(n, k, None)
            if isinstance(v, _ast.expr):
                setattr(n, k, self.hoist(v, out, s))
        if isinstance(n, (_ast.FunctionDef, _ast.AsyncFunctionDef, _ast.ClassDef)) or _has_yield(n):
            raise NotImplementedError("Viper: yield or await in this place in exec() is not supported")
        steps, last = self.steps(out, s), self.stmt(n, s)

        def f(fr):
            yield from steps(fr)
            return last(fr)
        return f

    def kids(self, n):
        """(container, key) of the expressions n computes, in order. n has been cloned."""
        out = []
        if isinstance(n, _ast.Dict):
            for i in range(len(n.values)):
                if n.keys[i] is not None:
                    out.append((n.keys, i))
                out.append((n.values, i))
            return out
        if isinstance(n, _ast.NamedExpr):
            return [(n, "value")]
        for k in n._fields:
            v = getattr(n, k, None)
            if isinstance(v, _ast.expr):
                out.append((n, k))
            elif isinstance(v, list):
                for i in range(len(v)):
                    if isinstance(v[i], _ast.keyword):
                        v[i] = _clone(v[i])
                        out.append((v[i], "value"))
                    elif isinstance(v[i], _ast.expr):
                        out.append((v, i))
        return out

    def hoist(self, n, out, s):
        """n without yields, after the steps added to `out`."""
        if not _has_yield(n):
            return n
        t = _Temp(s.frame.temp())
        if isinstance(n, (_ast.Yield, _ast.YieldFrom, _ast.Await)):
            v = self.hoist(n.value, out, s) if n.value is not None else _ast.Constant(None)
            out.append(("AsyncYield" if isinstance(n, _ast.Yield) and s.frame.is_async else type(n).__name__, t.index, v))
            return t
        if isinstance(n, _ast.IfExp):
            test, a, b = self.hoist(n.test, out, s), [], []
            x, y = self.hoist(n.body, a, s), self.hoist(n.orelse, b, s)
            out.append(("If", test, a + [("Set", t.index, x)], b + [("Set", t.index, y)]))
            return t
        if isinstance(n, _ast.BoolOp):
            out.append(("Set", t.index, self.hoist(n.values[0], out, s)))
            here = out
            for v in n.values[1:]:
                more = []
                x = self.hoist(v, more, s)
                more.append(("Set", t.index, x))
                here.append(("If", t, more, []) if isinstance(n.op, _ast.And) else ("If", t, [], more))
                here = more
            return t
        if isinstance(n, (_ast.ListComp, _ast.SetComp, _ast.DictComp)):
            n = _clone_comp(n, self.names)
            n.generators[0].iter = self.hoist(n.generators[0].iter, out, s)
            out.append(("Comp", t.index, n))
            return t
        if isinstance(n, _ast.GeneratorExp):
            n = _clone_comp(n, self.names)
            n.generators[0].iter = self.hoist(n.generators[0].iter, out, s)
            return n
        n = _clone(n)
        kids = self.kids(n)
        flags = [_has_yield(c[k] if isinstance(c, list) else getattr(c, k)) for c, k in kids]
        last = max([i for i, x in enumerate(flags) if x], default=-1)
        for i in range(last + 1):
            c, k = kids[i]
            v = c[k] if isinstance(c, list) else getattr(c, k)
            star = isinstance(v, _ast.Starred)
            if star:
                v = _clone(v)
                x = v.value
            else:
                x = v
            if flags[i]:
                x = self.hoist(x, out, s)
            elif not isinstance(x, _ast.Constant):
                u = _Temp(s.frame.temp())
                out.append(("Set", u.index, x))
                x = u
            if star:
                v.value = x
            else:
                v = x
            if isinstance(c, list):
                c[k] = v
            else:
                setattr(c, k, v)
        return n

    def steps(self, out, s):
        ops = []
        for o in out:
            if o[0] == "If":
                ops.append(("If", self.expr(o[1], s), self.steps(o[2], s), self.steps(o[3], s)))
            elif o[0] == "Comp":
                ops.append((o[0], o[1], self.g_comp(o[2], s), None))
            else:
                ops.append((o[0], o[1], self.expr(o[2], s), None))

        def f(fr):
            for op, a, b, c in ops:
                if op == "Set":
                    fr.v[a] = b(fr)
                elif op == "Yield":
                    fr.v[a] = yield b(fr)
                elif op == "AsyncYield":
                    fr.v[a] = yield from _give(b(fr))
                elif op == "YieldFrom":
                    fr.v[a] = yield from b(fr)
                elif op == "Await":
                    fr.v[a] = yield from _await(b(fr))
                elif op == "Comp":
                    fr.v[a] = yield from b(fr)
                elif a(fr):
                    yield from b(fr)
                else:
                    yield from c(fr)
        return f

    def value(self, n, s):
        """g(frame): a generator whose result is the value of n."""
        out = []
        n = self.hoist(n, out, s)
        steps, v = self.steps(out, s), self.expr(n, s)

        def f(fr):
            yield from steps(fr)
            return v(fr)
        return f

    def g_comp(self, n, s, source=None):
        """`source` gives the first iterable of an asynchronous generator expression, which yields its values."""
        c = self.names.of[id(n)]

        def given(fr):
            return source(fr)
            yield
        gens = [(g.is_async, given if source and not i else self.value(g.iter, c if i else s), self.target(g.target, c), [self.value(x, c) for x in g.ifs]) for i, g in enumerate(n.generators)]
        kind = type(n)
        elt = self.value(n.elt, c) if kind is not _ast.DictComp else self.value(_ast.Tuple([n.key, n.value], _ast.Load()), c)
        cells = [c.frame.slots[k] for k in c.frame.cells if k[0] == id(c)]

        def level(fr, k, out):
            is_async, it, put, ifs = gens[k]
            values = _aiter((yield from it(fr))) if is_async else iter((yield from it(fr)))
            while True:
                if is_async:
                    x = yield from _anext(values)
                else:
                    x = next(values, _UNSET)
                if x is _UNSET:
                    return
                put(fr, x)
                ok = True
                for t in ifs:
                    if not (yield from t(fr)):
                        ok = False
                        break
                if ok:
                    if k < len(gens) - 1:
                        yield from level(fr, k + 1, out)
                    elif source:
                        yield from _give((yield from elt(fr)))
                    else:
                        out.append((yield from elt(fr)))

        def f(fr):
            for i in cells:
                fr.v[i] = [_UNSET]
            out = []
            yield from level(fr, 0, out)
            return out if kind is _ast.ListComp else set(out) if kind is _ast.SetComp else dict(out)
        return f

    def g_If(self, n, s):
        test, a, b = self.value(n.test, s), self.g_block(n.body, s), self.g_block(n.orelse, s)

        def f(fr):
            return (yield from (a if (yield from test(fr)) else b)(fr))
        return f

    def g_While(self, n, s):
        test, body, orelse = self.value(n.test, s), self.g_block(n.body, s), self.g_block(n.orelse, s)

        def f(fr):
            while (yield from test(fr)):
                r = yield from body(fr)
                if r:
                    if r == _BREAK:
                        return None
                    if r == _RETURN:
                        return r
            return (yield from orelse(fr))
        return f

    def g_For(self, n, s):
        it, put, body, orelse, is_async = self.value(n.iter, s), self.target(n.target, s), self.g_block(n.body, s), self.g_block(n.orelse, s), isinstance(n, _ast.AsyncFor)

        def f(fr):
            values = _aiter((yield from it(fr))) if is_async else iter((yield from it(fr)))
            while True:
                if is_async:
                    x = yield from _anext(values)
                else:
                    x = next(values, _UNSET)
                if x is _UNSET:
                    break
                put(fr, x)
                r = yield from body(fr)
                if r:
                    if r == _BREAK:
                        return None
                    if r == _RETURN:
                        return r
            return (yield from orelse(fr))
        return f

    g_AsyncFor = g_For

    def g_With(self, n, s):
        is_async = isinstance(n, _ast.AsyncWith)
        if len(n.items) > 1:
            inner = type(n)(n.items[1:], n.body, None)
            n = type(n)(n.items[:1], [inner], None)
        cm, put, body = self.value(n.items[0].context_expr, s), self.target(n.items[0].optional_vars, s) if n.items[0].optional_vars else None, self.g_block(n.body, s)
        names = ("__aenter__", "__aexit__", "asynchronous context manager") if is_async else ("__enter__", "__exit__", "context manager")

        def f(fr):
            m = yield from cm(fr)
            enter, leave = _special(m, names[0], names[2]), _special(m, names[1], names[2])
            x = enter(m)
            if is_async:
                x = yield from _await(x)
            try:
                if put:
                    put(fr, x)
                r = yield from body(fr)
            except BaseException as e:
                x = leave(m, type(e), e, e.__traceback__)
                if is_async:
                    x = yield from _await(x)
                if not x:
                    raise
                return None
            x = leave(m, None, None, None)
            if is_async:
                yield from _await(x)
            return r
        return f

    g_AsyncWith = g_With

    def g_Try(self, n, s):
        body, handlers, orelse, final = self.g_block(n.body, s), self.handlers(n, s, self.g_block), self.g_block(n.orelse, s), self.g_block(n.finalbody, s)

        def main(fr):
            try:
                r = yield from body(fr)
            except BaseException as e:
                for kind, put, h in handlers:
                    if kind is None or _matches(e, kind(fr)):
                        if put:
                            put(fr, e)
                        try:
                            return (yield from h(fr))
                        finally:
                            if put:
                                put(fr, _UNSET)
                raise
            return r or (yield from orelse(fr))
        return self.finishing(main, final)

    def finishing(self, main, final):
        def f(fr):
            try:
                r = yield from main(fr)
            except BaseException:
                r = yield from final(fr)
                if r:
                    return r
                raise
            kept = fr.ret
            q = yield from final(fr)
            if q:
                return q
            fr.ret = kept
            return r
        return f

    def star_handlers(self, n, s, value, block):
        return [(value(h.type, s), self.setter(h.name, s) if h.name else None, block(h.body, s)) for h in n.handlers]

    def s_TryStar(self, n, s):
        """Through the generator form, which never suspends here."""
        run = self.g_TryStar(n, s)

        def f(fr):
            g = run(fr)
            try:
                next(g)
            except StopIteration as e:
                return e.value
        return f

    def g_TryStar(self, n, s):
        body, orelse, final = self.g_block(n.body, s), self.g_block(n.orelse, s), self.g_block(n.finalbody, s)
        handlers = self.star_handlers(n, s, self.value, self.g_block)

        def main(fr):
            from _exceptiongroup import _Star
            r = left = None
            try:
                r = yield from body(fr)
            except BaseException as e:
                star = _Star(e)
                for kind, put, h in handlers:
                    found = star._match_((yield from kind(fr)))
                    if found is None:
                        continue
                    try:
                        raise found
                    except BaseException as g:
                        if put:
                            put(fr, g)
                        try:
                            yield from h(fr)
                        except BaseException as x:
                            star._raised_(x, x is found)
                        finally:
                            if put:
                                put(fr, _UNSET)
                left = star._finish_()
                if left is None:
                    return None
                raise left
            return r or (yield from orelse(fr))
        return self.finishing(main, final)

    def g_Match(self, n, s):
        subject, cases = self.value(n.subject, s), [(self.pattern(c.pattern, s), self.value(c.guard, s) if c.guard else None, self.g_block(c.body, s)) for c in n.cases]

        def f(fr):
            v = yield from subject(fr)
            for p, guard, body in cases:
                if _match_case(p, fr, v) and (guard is None or (yield from guard(fr))):
                    return (yield from body(fr))
        return f


def _match_case(p, fr, v):
    """The names of a pattern are bound only once all of it matches."""
    found = []
    if not p((fr, found), v):
        return False
    for put, x in found:
        put(fr, x)
    return True


def _clone_comp(n, names):
    c = _clone(n)
    c.generators = [_clone(g) for g in n.generators]
    names.of[id(c)] = names.of[id(n)]
    names.kept = getattr(names, "kept", []) + [c]      # ids stay valid while the node lives
    return c


def _aiter(x):
    f = getattr(type(x), "__aiter__", None)
    if f is None:
        raise TypeError(f"'async for' requires an object with __aiter__ method, got {type(x).__name__}")
    return f(x)


def _anext(x):
    try:
        return (yield from _await(type(x).__anext__(x)))
    except StopAsyncIteration:
        return _UNSET


_SELF = (bool, bytearray, bytes, dict, float, frozenset, int, list, set, str, tuple)


def _import(g, name, names, level):
    b = g.get("__builtins__")
    f = b.get("__import__") if isinstance(b, dict) else None
    return (f or __import__)(name, g, None, names or (), level)


# ---------- the builtins ----------
_IMPLY_NO_DEDENT, _INCOMPLETE = 0x200, 0x4000
_FLAGS = _IMPLY_NO_DEDENT | _INCOMPLETE | _ast.PyCF_ONLY_AST | _ast.PyCF_TYPE_COMMENTS | _ast.PyCF_OPTIMIZED_AST | _ast.PyCF_ALLOW_TOP_LEVEL_AWAIT
_FUTURE = 0x1FF0000 | 0x200
_FUTURE_ANNOTATIONS = 0x1000000


class _IncompleteInputError(SyntaxError):
    pass


def compile(source, filename, mode, flags=0, dont_inherit=False, optimize=-1, *, _feature_version=-1):
    if mode not in ("exec", "eval", "single"):
        raise ValueError("compile() mode must be 'exec', 'eval' or 'single'" if mode != "func_type" else "Viper: compile() mode 'func_type' is not supported")
    if flags & ~(_FLAGS | _FUTURE):
        raise ValueError("compile(): unrecognised flags")
    if not isinstance(filename, str):
        import os
        filename = os.fsdecode(filename)
    if _ready and mode == "exec" and not flags and type(source) is str:
        made = _ready.get(_viper.text_key(source))
        if made:
            code = _viper.new_code(filename, "<module>", 1)
            code.co_flags = 0
            code.co_consts = (None,)
            code.co_names = made[1]
            code.co_freevars = code.co_cellvars = ()
            code._viper_unit = _Ready(made[0], source, filename)
            code._viper_same = mode, source
            return code
    if isinstance(source, _ast.AST):
        if flags & _ast.PyCF_ONLY_AST:
            return source
        want = {"exec": _ast.Module, "eval": _ast.Expression, "single": _ast.Interactive}[mode]
        if not isinstance(source, want):
            raise TypeError(f"expected {want.__name__} node, got {type(source).__name__}")
        tree, text = source, None
    else:
        if not isinstance(source, (str, bytes, bytearray, memoryview)):
            raise TypeError("compile() arg 1 must be a string, bytes or AST object")
        try:
            tree = _parse(source, filename, mode)
        except SyntaxError as e:
            if flags & _INCOMPLETE and getattr(e, "incomplete", False):
                raise _IncompleteInputError(*e.args) from None
            raise
        if flags & _IMPLY_NO_DEDENT and isinstance(source, str) and source.rpartition("\n")[2][:1] in (" ", "\t"):
            raise _IncompleteInputError("incomplete input", (filename, 1, 1, source, 1, 1))
        if flags & _ast.PyCF_ONLY_AST:
            return tree
        text = source if isinstance(source, str) else bytes(source).decode()
    unit = _Unit(tree, filename, text, bool(flags & _FUTURE_ANNOTATIONS))
    code = _viper.new_code(filename, "<module>", 1)
    code.co_flags = 0
    code.co_consts = (None,)
    code.co_names = tuple(dict.fromkeys(name for _, name in unit.names.uses))
    code.co_freevars = code.co_cellvars = ()
    code._viper_unit = unit
    if text is not None:
        code._viper_same = mode, text
    return code


def _unit(source, mode, what, future=False):
    if isinstance(source, types.CodeType):
        unit = getattr(source, "_viper_unit", None)
        if unit is None:
            raise NotImplementedError(f"Viper: {what}() of the code of a compiled function is not supported")
        return unit
    if not isinstance(source, (str, bytes, bytearray, memoryview)):
        raise TypeError(f"{what}() arg 1 must be a string, bytes or code object")
    text = source if isinstance(source, str) else bytes(source).decode()
    return _Unit(_parse(source, "<string>", mode), "<string>", text, future)


class _Unknown(dict):
    """The locals of a function that did not tell them."""
    def __init__(self, g, what): self._g, self._what = g, what

    def __missing__(self, name):
        if name in self._g or hasattr(builtins, name):
            raise KeyError(name)
        raise NotImplementedError(f"Viper: {self._what}() does not know if '{name}' is a local name of the function that called it: give it the namespaces")


def _spaces(g, l, what):
    if g is None:
        names = _viper.caller_names(2)
        if names is None:
            raise NotImplementedError(f"Viper: {what}() reached through another name needs its globals")
        g = names[0]
        if l is None:
            l = _Unknown(g, what) if names[1] is None else names[1]
    if not isinstance(g, dict) and not _viper.is_module_dict(g):
        raise TypeError(f"{what}() globals must be a dict, not {type(g).__name__}" if what == "exec" else "globals must be a dict")
    if l is None:
        l = g
    elif not hasattr(l, "__getitem__"):
        raise TypeError(f"{'locals must be a mapping' if what == 'eval' else f'locals must be a mapping or None, not {type(l).__name__}'}")
    if "__builtins__" not in g:
        g["__builtins__"] = builtins
    return g, l


def eval(source=_viper, /, globals=None, locals=None):
    if source is _viper:
        raise TypeError("eval() takes at least 1 positional argument (0 given)")
    g, l = _spaces(globals, locals, "eval")
    return _unit(source, "eval", "eval").run(g, l)


def exec(source=_viper, /, globals=None, locals=None, *, closure=None):
    if source is _viper:
        raise TypeError("exec() takes at least 1 positional argument (0 given)")
    g, l = _spaces(globals, locals, "exec")
    _unit(source, "exec", "exec").run(g, l)


def _here(name, g, l, future=False):
    """eval or exec as written in the source of the program, where the namespaces are known. future: that file has `from __future__ import annotations`."""
    def f(source, /, globals=None, locals=None, **kw):
        if globals is None:
            globals, locals = g, l if locals is None else locals
        if future and name == "exec" and not kw and isinstance(source, (str, bytes, bytearray, memoryview)):
            globals, locals = _spaces(globals, locals, "exec")
            return _unit(source, "exec", "exec", True).run(globals, locals)
        return _MINE[name](source, globals, locals, **kw)
    return f


_MINE = {"eval": eval, "exec": exec, "compile": compile}
for _k, _v in _MINE.items():
    _v.__module__ = "builtins"
    setattr(builtins, _k, _v)

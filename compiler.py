"""Viper's Python-semantics backend: Python AST -> C++20 on top of runtime/viper_rt.

Every expression is lowered to a sequence of C++ statements that leave the result
in a temporary, so evaluation order, short-circuiting and `yield` behave exactly
as in Python. Type annotations are never required and never trusted.
"""
import gc
import ast
import copy
import contextlib
import os
import builtins as _builtins
import csv
import http
import importlib.util
import inspect
import json
import keyword
import locale
import math
import operator
import re
import sys
import tokenize
import sysconfig
import types
from pathlib import Path

import build
import cmodules
import tables
import templates

ROOT = Path(__file__).resolve().parent
PYLIB = ROOT / "pylib"
NATIVE_MODULES = {"math", "sys", "_time", "_os", "_mt", "_re", "_viper", "builtins"}
C_HALVES = {"_asyncio": "asyncio", "_contextvars": "contextvars", "_datetime": "datetime", "_decimal": "decimal", "_elementtree": "xml.etree.ElementTree", "_io": "io", "_pickle": "pickle", "_queue": "queue",
            "_signal": "signal", "_statistics": "statistics", "_uuid": "uuid", "_warnings": "warnings", "_zoneinfo": "zoneinfo"}      # what a program that imports one of these gets
OTHER_SYSTEM = {"posix", "_posixsubprocess", "_posixshmem", "fcntl", "grp", "pwd", "resource", "syslog", "termios"} if sys.platform == "win32" else {"nt", "_winapi", "msvcrt", "winreg", "winsound"}      # there is no such module here, and programs ask for it to know
EXTENSIONS = {"_capi", "_tik", "_tok", "_watch", "_fiber", "_orj", "_rawcall", "_bcryptrt", "_crypt", "_ckeys", "_ossl", "_unix", "_net", "_mp", "_zlib", "_tls", "_cjk", "_ucd", "_nd", "_sqlite", "_proc", "_lock", "_accel", "_xml", "_hash", "_dec", "_dt", "_aio", "_win", "_mmap", "_ctypes_rt", "_csvrt", "_iter", "_membuf", "_picklert", "_bz2rt", "_lzmart", "_array"}      # native modules linked only when used
NATIVE_MODULES |= EXTENSIONS
# Packages that do nothing without their compiled half: those who import them "if there are" go on without.
TOKENIZERS = "0.23"          # the versions whose Rust half pylib/tokenizers stands for
CRYPTOGRAPHY = 51            # the oldest version whose Rust half pylib/cryptography stands for
MAKE_MODELS = {"TypeAdapter", "create_model", "model_rebuild", "rebuild", "rebuild_dataclass", "validate_call"}      # of pydantic: names_types
PYWIN32 = {"pywintypes", "win32api", "win32job"}      # what pylib has of pywin32, for programs that have pywin32
SPARE = {"typing_extensions"}      # pylib has them only for when they are not installed
PYDANTIC_CORE = "2.50"       # the versions whose Rust half pylib/pydantic_core stands for
COMPILED = {"cryptography": "Rust", "cffi": "C", "nacl": "C", "OpenSSL": "C, by way of cffi", "bcrypt": "Rust", "pydantic_core": "Rust", "orjson": "Rust", "tokenizers": "Rust"}
LIBRARIES = {"_bz2": "bzlib.h", "_lzma": "lzma.h"}      # modules that need a C library which may not be there
BUILTINS = {n for n in dir(_builtins) if not n.startswith("__")} - {"_IncompleteInputError", "copyright", "credits", "license"} | {"__import__"}
GROUPS = {"ExceptionGroup": "_exceptiongroup", "BaseExceptionGroup": "_exceptiongroup", "anext": "_asyncgen", "eval": "_pyexec", "exec": "_pyexec", "compile": "_pyexec"}      # builtins written in pylib
UNSUPPORTED_BUILTINS = {"globals", "locals", "help"}
OPS = {ast.Add: "ADD", ast.Sub: "SUB", ast.Mult: "MUL", ast.Div: "DIV", ast.FloorDiv: "FDIV", ast.Mod: "MOD",
       ast.Pow: "POW", ast.LShift: "LSH", ast.RShift: "RSH", ast.BitAnd: "AND", ast.BitOr: "OR",
       ast.BitXor: "XOR", ast.MatMult: "MATMUL"}
FAST = {ast.Add: "add", ast.Sub: "sub", ast.Mult: "mul", ast.Div: "div_", ast.FloorDiv: "fdiv", ast.Mod: "mod"}
CMP = {ast.Lt: ("LT", "lt"), ast.LtE: ("LE", "le"), ast.Eq: ("EQ", "eq_"), ast.NotEq: ("NE", "ne_"),
       ast.Gt: ("GT", "gt"), ast.GtE: ("GE", "ge")}
FUNCS = (ast.FunctionDef, ast.Lambda, ast.GeneratorExp)
COMPS = (ast.ListComp, ast.SetComp, ast.DictComp)


TRANSFORMS = {"base64": "base64_codec", "bz2": "bz2_codec", "hex": "hex_codec", "quopri": "quopri_codec", "quotedprintable": "quopri_codec", "rot13": "rot_13", "uu": "uu_codec", "zip": "zlib_codec", "zlib": "zlib_codec"}
TRANSFORMS |= {"base64codec": "base64_codec", "bz2codec": "bz2_codec", "hexcodec": "hex_codec", "quopricodec": "quopri_codec", "uucodec": "uu_codec", "zlibcodec": "zlib_codec", "undefined": "undefined"}


def host_constants(name):
    """The numbers and strings of a C module of this Python, as assignments: they are those of the operating system."""
    if name == "posix" and sys.platform == "win32":
        return "pass"
    m = importlib.import_module(name)
    if name == "_opcode":                           # which opcodes have what: they change with every Python
        import opcode
        kinds = ("arg", "const", "name", "jump", "free", "local", "exc")
        return (f"_HAS = {({k: {op for op in opcode.opmap.values() if (f := getattr(m, 'has_' + k, None)) and f(op)} for k in kinds})!r}; _ONE = {list(getattr(m, 'get_intrinsic1_descs', list)())!r}; "
                f"_TWO = {list(getattr(m, 'get_intrinsic2_descs', list)())!r}; _NB = {list(getattr(m, 'get_nb_ops', list)())!r}")
    return "; ".join(f"{n} = {v!r}" for n, v in vars(m).items() if (type(v) in (int, str) or type(v) is dict and n.endswith("conf_names") or n == "confstr_names") and not n.startswith("_"))


def cjk_names():
    return {n for c in tables.CJK for n in tables.names_of(c)} - {"936", "949", "950", "932"}


ISO2022 = {"hz", "hzgb", "hzgb2312", "csiso2022jp", "csiso2022kr"} | {f"iso2022{x}" for x in ("kr", "jp", "jp1", "jp2", "jp3", "jp2004", "jpext")}


def plain_generator(f):
    """Whether nothing in the generator can notice that it is closed: no try, with or yield from."""
    todo = list(f.body) if isinstance(f.body, list) else [f.body]
    while todo:
        n = todo.pop()
        if isinstance(n, (ast.Try, ast.TryStar, ast.With, ast.AsyncWith, ast.AsyncFor, ast.YieldFrom, ast.Await)):
            return False
        if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            todo += children(n)
    return True


def children(node):
    """ast.iter_child_nodes, faster and without Load, Store and Del."""
    out = []
    for name in node._fields:
        v = getattr(node, name, None)
        if v.__class__ is list:
            out += [x for x in v if isinstance(x, ast.AST)]
        elif isinstance(v, ast.AST) and not isinstance(v, ast.expr_context):
            out.append(v)
    return out


def walk(node):
    """ast.walk, faster: every module is visited many times."""
    todo = [node]
    for n in todo:
        if n.__class__ is not ast.Constant and n.__class__ is not ast.Name:
            todo += children(n)
        yield n


def docstring(node):
    """The text a docstring has at run time: without the indentation, and with its last lines."""
    raw = ast.get_docstring(node, clean=False)
    if raw is None:
        return None
    first, *rest = raw.expandtabs().split("\n")
    margin = min((len(x) - len(x.lstrip(" ")) for x in rest if x.strip(" ")), default=0)
    return "\n".join([first.lstrip(" ")] + [x[min(margin, len(x) - len(x.lstrip(" "))):] for x in rest])


def annotated_inside(body):
    """Whether an `x: T` stands in an if, a try... of the body of a class."""
    todo = list(body)
    while todo:
        n = todo.pop()
        if isinstance(n, ast.AnnAssign):
            return True
        if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.expr)):
            todo += children(n)
    return False


PRIVATE = re.compile(r"""(?ix) ^\. | ~$ | ^\#.*\#$ | ^id_(rsa|dsa|ecdsa|ed25519) | ^__pycache__$ | ^Thumbs\.db$
    | \.(py[cdiw]?|bak|old|orig|rej|sw[a-p]|tmp|key|pem|p12|pfx|jks|keystore|kdbx|ppk|sqlite3?|db|db3|sql|log|env)$""")


def is_private(path):
    """A file, relative to its folder, that is not meant to be given away with the program."""
    return any(PRIVATE.search(x) for x in path.parts)


_folds = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.LShift: operator.lshift, ast.RShift: operator.rshift,
          ast.BitAnd: operator.and_, ast.BitOr: operator.or_, ast.BitXor: operator.xor, ast.USub: operator.neg, ast.UAdd: operator.pos, ast.Invert: operator.invert}


def constant_of(n):
    """The number an expression of constant numbers gives (60 * 60, -2**31), None for the others, for those that fail and for numbers above 128 bits."""
    if isinstance(n, ast.Constant):
        return n.value if type(n.value) in (int, float) else None
    if isinstance(n, ast.UnaryOp):
        args = [constant_of(n.operand)]
    elif isinstance(n, ast.BinOp):
        args = [constant_of(n.left)]
        if args[0] is None:
            return None
        args.append(constant_of(n.right))
    else:
        return None
    if None in args:
        return None
    try:
        if isinstance(n.op, (ast.Pow, ast.LShift)):
            a, b = args
            if type(a) is int and type(b) is int and (b > 128 or a.bit_length() * (b if isinstance(n.op, ast.Pow) else 1) > 128):
                return None
            r = a ** b if isinstance(n.op, ast.Pow) else a << b
        else:
            r = _folds[type(n.op)](*args)
    except (KeyError, TypeError, ArithmeticError, ValueError):
        return None
    ok = r.bit_length() <= 128 if type(r) is int else type(r) is float and r - r == 0 and (r != 0 or math.copysign(1, r) > 0)
    return r if ok else None


class CompileError(Exception):
    pass


def cname(s):
    return "".join(c if c.isascii() and (c.isalnum() or c == "_") else f"_u{ord(c):x}_" for c in s)


def cstr(s):
    out = []
    for b in s.encode("utf-8", "surrogatepass"):
        c = chr(b)
        out.append(c if 32 <= b < 127 and c not in '"\\?' else f"\\{b:03o}")
    return '"' + "".join(out) + '"'


class Scope:
    def __init__(self, kind, node, parent, uid):
        self.kind, self.node, self.parent, self.uid = kind, node, parent, uid
        self.bound, self.globals, self.nonlocals = {}, set(), set()
        self.params, self.deleted, self.cells = [], set(), set()
        self.free = {}              # (def scope, name) -> None, ordered
        self.is_gen = kind == "genexp"
        self.kind_of_gen = 1        # as FuncInfo::gen: 1 generator, 2 coroutine, 3 async generator
        self.class_cell = False
        self.eaten = False          # a generator expression that the call around it uses up at once: a loop in its place
        self.static = {}            # of a class: what its methods assign to self, for __static_attributes__
        self.qual = ""

    @property
    def owner(self):
        s = self
        while s.kind in ("comp", "class"):
            s = s.parent
        return s

    def bind(self, name):
        self.bound[name] = self.bound.get(name, 0) + 1


class Ready(ast.expr):
    """A value already in a C++ variable."""
    def __init__(self, var):
        super().__init__()
        self.var = var


class Unit:
    """One C++ translation unit; `library` code is compiled with fewer optimizations."""
    def __init__(self, name, code, library):
        self.name, self.code, self.library = name, code, library
        self.packages = []          # .dist-info folders of the packages in the program, in its last unit
        self.in_c = []              # modules in C of those packages (cmodules.CModule), in the same place
        self.sourceless = set()     # packages whose C sources are missing: (name, version)


class Module:
    def __init__(self, name, path, src, is_pkg):
        self.name, self.path, self.is_pkg, self.uids = name, path, is_pkg, 0
        self.tree = ast.parse(src, filename=str(path))
        self.scopes, self.uses = {}, []
        self.direct = {}
        self.hands_eval, self.says_django = None, "django" in src
        self.ann = 0                # annotations: 0 left out, 1 kept as strings, 2 evaluated
        self.scope = None

    @property
    def package(self):
        return self.name if self.is_pkg else self.name.rpartition(".")[0]


def annotations(fn):
    """(name, expression) for every annotation of a function, in the order they are evaluated."""
    a = fn.args
    ps = a.args + a.posonlyargs + ([a.vararg] if a.vararg else []) + a.kwonlyargs + ([a.kwarg] if a.kwarg else [])
    return [(p.arg, p.annotation) for p in ps if p.annotation] + ([("return", fn.returns)] if fn.returns else [])


def top_names(tree):
    """What a module binds at its top level, when it is still being loaded: it imports, further on, the module that asks."""
    names, todo = {}, list(tree.body)
    while todo:
        n = todo.pop(0)
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names[n.name] = None
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            names.update((a.asname or a.name.split(".")[0], None) for a in n.names if a.name != "*")
        elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            names[n.id] = None
        elif not isinstance(n, (ast.Lambda, *COMPS, ast.GeneratorExp)):
            todo += children(n)
    return names


def replaced_builtins(tree, modules):
    """The builtins that a module may give to another one, which then has to look for its own first: `shutil.open = f`,
    `setattr(shutil, "open", f)`, `patch("shutil.open")`, `patch.object(shutil, "open")`."""
    names, out, roots = {n: None for n in walk(tree)}, set(), set()
    for n in names:
        if isinstance(n, ast.Import):
            roots |= {a.asname or a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and not n.level:
            roots |= {a.asname or a.name for a in n.names if f"{n.module}.{a.name}" in modules}
        elif isinstance(n, ast.Assign) and is_module_value(n.value):
            roots |= {t.id for t in n.targets if isinstance(t, ast.Name)}

    def module(x):
        while isinstance(x, ast.Attribute):
            x = x.value
        return isinstance(x, ast.Name) and x.id in roots or is_module_value(x)

    for n in names:
        if isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Store) and n.attr in BUILTINS and module(n.value):
            out.add(n.attr)
        elif isinstance(n, ast.Call) and len(n.args) > 1 and isinstance(n.args[1], ast.Constant) and n.args[1].value in BUILTINS \
                and getattr(n.func, "attr", getattr(n.func, "id", "")) in ("setattr", "object", "delattr") and (module(n.args[0]) or not isinstance(n.func, ast.Name)):
            out.add(n.args[1].value)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and (m := re.fullmatch(r"(?:[\w.%{}]+)?\.(\w+)", n.value)) and m[1] in BUILTINS and not n.value.startswith("builtins."):
            out.add(m[1])
    return out - UNSUPPORTED_BUILTINS - set(GROUPS)


def is_module_value(x):
    """sys.modules[...] or importlib.import_module(...)"""
    return isinstance(x, ast.Subscript) and getattr(x.value, "attr", "") == "modules" or isinstance(x, ast.Call) and getattr(x.func, "attr", getattr(x.func, "id", "")) == "import_module"


class Analyzer(ast.NodeVisitor):
    """Builds the scope tree of a module and finds captured variables."""

    def __init__(self, mod, comp):
        self.m, self.c, self.cls, self.augmented, self.outside = mod, comp, None, None, []
        self.s = mod.scope = Scope("module", mod.tree, None, comp.uid())
        for n in ("__name__", "__file__", "__doc__", "__package__", "__path__"):
            self.s.bind(n)
        if mod.path == comp.main_path or mod in comp.with_spec:
            self.s.bind("__spec__")
        mod.spelled = {}
        for st in mod.tree.body:
            self.visit(st)
        if any(name in ("globals", "exec", "vars", "setattr") for _, name in mod.uses) and not comp.external_module(mod):
            for x in walk(mod.tree):
                if isinstance(x, ast.Constant) and isinstance(x.value, str):
                    mod.spelled.update(dict.fromkeys(w for w in re.findall(r"\w+", x.value) if w in BUILTINS))
            comp.attr_stores.update(mod.spelled)
        for scope, name in mod.uses:
            self.capture(scope, name)
        for scope, name in self.outside:                # nonlocal
            if (d := resolve(scope, name)) and name in d.bound:
                d.bind(name)

    def mangle(self, n):
        return mangle(n, self.cls)

    def use(self, name):
        self.m.uses.append((self.s, name))

    def store(self, name):
        s = self.s
        if name in s.globals:
            self.m.scope.bind(name)
        elif name not in s.nonlocals:
            s.bind(name)
        else:
            self.outside.append((s, name))
        self.use(name)

    def capture(self, scope, name):
        d = resolve(scope, name)
        if d is None or in_namespace(d, scope, name):
            return
        o = scope.owner
        while o is not d.owner:
            o.free[(d, name)] = None
            d.cells.add(name)
            o = o.parent.owner

    def enter(self, kind, node):
        s = Scope(kind, node, self.s, self.c.uid())
        self.m.scopes[node] = s
        self.s = s
        return s

    def prescan(self, body, s):
        """global/nonlocal declarations apply to the whole scope."""
        stack = list(body)
        while stack:
            n = stack.pop()
            if isinstance(n, ast.Global):
                s.globals.update(self.mangle(x) for x in n.names)
            elif isinstance(n, ast.Nonlocal):
                s.nonlocals.update(self.mangle(x) for x in n.names)
            elif not isinstance(n, (ast.FunctionDef, ast.ClassDef, ast.Lambda, ast.AsyncFunctionDef)):
                stack.extend(children(n))

    def func_args(self, a):
        for d in a.defaults + [d for d in a.kw_defaults if d]:
            self.visit(d)

    def visit_FunctionDef(self, n):
        for d in n.decorator_list:
            self.visit(d)
        self.func_args(n.args)
        if self.m.ann == 2:
            for _, a in annotations(n):
                self.visit(a)
        if self.m.ann and hasattr(n, "type_param_names"):
            self.visit(n.type_param_names)
        self.store(self.mangle(n.name))
        s = self.enter("function", n)
        if hasattr(n, "is_async"):
            s.is_gen, s.kind_of_gen = True, 2
        self.prescan(n.body, s)
        self.params(n.args, s)
        for st in n.body:
            self.visit(st)
        self.s = s.parent

    def params(self, a, s):
        for p in a.posonlyargs + a.args + a.kwonlyargs + [x for x in (a.vararg, a.kwarg) if x]:
            s.params.append(self.mangle(p.arg))
            s.bind(self.mangle(p.arg))

    def visit_Lambda(self, n):
        self.func_args(n.args)
        s = self.enter("function", n)
        self.params(n.args, s)
        self.visit(n.body)
        self.s = s.parent

    def visit_ClassDef(self, n):
        for e in n.decorator_list + n.bases + [k.value for k in n.keywords]:
            self.visit(e)
        self.store(self.mangle(n.name))
        s = self.enter("class", n)
        self.prescan(n.body, s)
        old, self.cls = self.cls, n.name
        for st in n.body:
            self.visit(st)
        self.cls = old
        self.s = s.parent

    def comp(self, n, elts):
        gens = n.generators
        self.visit(gens[0].iter)
        s = self.enter("genexp" if isinstance(n, ast.GeneratorExp) else "comp", n)
        for i, g in enumerate(gens):
            if g.is_async:
                self.awaits(n)
            if i:
                self.visit(g.iter)
            self.visit(g.target)
            for c in g.ifs:
                self.visit(c)
        for e in elts:
            self.visit(e)
        self.s = s.parent

    def visit_ListComp(self, n): self.comp(n, [n.elt])
    def visit_SetComp(self, n): self.comp(n, [n.elt])
    def visit_GeneratorExp(self, n): self.comp(n, [n.elt])
    def visit_DictComp(self, n): self.comp(n, [n.key, n.value])

    def visit_NamedExpr(self, n):
        self.visit(n.value)
        old = self.s
        while self.s.kind in ("comp", "genexp"):
            self.s = self.s.parent
        self.store(self.mangle(n.target.id))
        self.s = old
        self.use(self.mangle(n.target.id))

    def visit_Name(self, n):
        name = self.mangle(n.id)
        if isinstance(n.ctx, ast.Load):
            self.use(name)
            if name in ("super", "__class__"):
                self.class_cell()
        else:
            if name == "__class__" and name in self.s.nonlocals:
                self.class_cell()
            self.store(name)
            if isinstance(n.ctx, ast.Del):
                self.s.deleted.add(name)

    def class_cell(self):
        """What a function calls __class__ is the class around it, and so for the body of a class in a method."""
        s = self.s.parent if self.s.kind == "class" else self.s
        while s and s.kind != "class":
            s = s.parent
        if s:
            s.class_cell = True
            self.use("__class__")

    def visit_AugAssign(self, n):
        self.augmented = n.target
        self.generic_visit(n)

    ASKS_LOCALS = {"f_locals", "getgeneratorlocals", "getcoroutinelocals", "getasyncgenlocals", "getargvalues"}

    def visit_Attribute(self, n):
        self.c.asks_locals |= n.attr in self.ASKS_LOCALS and not self.c.external_module(self.m)
        if not isinstance(n.ctx, ast.Load):
            self.c.attr_stores.add(n.attr)
            self.c.empty_cells |= n.attr == "cell_contents" and isinstance(n.ctx, ast.Del)
        if isinstance(n.ctx, ast.Store) and isinstance(n.value, ast.Name) and n.value.id == "self" and n is not self.augmented:
            s = self.s
            while s.kind in ("comp", "genexp"):
                s = s.parent
            s = s.parent
            while s and s.kind != "class":
                s = s.parent
            if s:
                s.static[n.attr] = None
        self.visit(n.value)

    def visit_AnnAssign(self, n):
        if self.m.ann == 2 and self.s.kind != "function":
            self.visit(n.annotation)
        if self.m.ann and self.s.kind == "module":
            self.s.bound.setdefault("__annotations__", 1)
        if n.value:
            self.visit(n.value)
        if n.value or not isinstance(n.target, ast.Name):
            self.visit(n.target)
        else:
            self.s.bound.setdefault(self.mangle(n.target.id), 1)

    def visit_ExceptHandler(self, n):
        if n.type:
            self.visit(n.type)
        if n.name:
            self.store(self.mangle(n.name))
            self.s.deleted.add(self.mangle(n.name))
        for st in n.body:
            self.visit(st)

    def visit_Import(self, n):
        for a in n.names:
            self.store(self.mangle(a.asname or a.name.split(".")[0]))

    def visit_ImportFrom(self, n):
        self.c.asks_locals |= any(a.name in self.ASKS_LOCALS for a in n.names) and not self.c.external_module(self.m)
        for a in n.names:
            if a.name == "*":
                for x in [] if hasattr(n, "viper_missing") else self.c.star_names(self.m, n):
                    self.store(x)
            else:
                self.store(self.mangle(a.asname or a.name))

    def visit_MatchAs(self, n):
        if n.pattern:
            self.visit(n.pattern)
        if n.name:
            self.store(self.mangle(n.name))

    def visit_MatchStar(self, n):
        if n.name:
            self.store(self.mangle(n.name))

    def visit_MatchMapping(self, n):
        self.generic_visit(n)
        if n.rest:
            self.store(self.mangle(n.rest))

    def visit_Yield(self, n):
        self.generic_visit(n)
        s = self.s.owner
        s.is_gen = True
        if s.kind_of_gen == 2:
            s.kind_of_gen = 3
            self.c.asyncgen(self.m)

    visit_YieldFrom = visit_Yield

    def awaits(self, n):
        """`await` in a generator expression makes it asynchronous; elsewhere it needs `async def`."""
        s = self.s.owner
        if s.kind == "genexp":
            if s.kind_of_gen == 1:
                s.kind_of_gen = 3
                self.c.asyncgen(self.m)
        elif s.kind_of_gen == 1:
            self.c.err(self.m, n, "'await' outside async function")

    def visit_If(self, n):
        if is_type_checking(n.test):
            for st in n.orelse:
                self.visit(st)
        else:
            self.generic_visit(n)

    def visit_Await(self, n):
        self.awaits(n)
        self.generic_visit(n)

    visit_AsyncFor = visit_AsyncWith = visit_Await


def is_type_checking(t):
    return (isinstance(t, ast.Name) and t.id == "TYPE_CHECKING") or \
           (isinstance(t, ast.Attribute) and t.attr == "TYPE_CHECKING")


def plain_decorators(n):
    """Whether leaving out an unused function has no side effect."""
    return all(ast.unparse(d).split("(")[0].split(".")[-1] in (
        "staticmethod", "classmethod", "property", "setter", "deleter", "getter", "wraps", "lru_cache", "cache",
        "cached_property", "contextmanager", "total_ordering") for d in n.decorator_list)


def asked_names(st, arg):
    """The names for which `if arg == "name":` or `if arg in ("a", "b"):` holds, when that is all `st` does."""
    if isinstance(st, ast.If) and not st.orelse and isinstance(st.test, ast.Compare) and len(st.test.ops) == 1 \
            and isinstance(st.test.ops[0], (ast.Eq, ast.In)) and ast.unparse(st.test.left) == arg:
        try:
            v = ast.literal_eval(st.test.comparators[0])
        except ValueError:
            return None
        names = [v] if isinstance(st.test.ops[0], ast.Eq) else v
        if isinstance(names, (list, tuple, set)) and all(isinstance(x, str) for x in names):
            return names
    return None


def script_functions(tree):
    """Functions that only the `if __name__ == "__main__":` block of a library module calls."""
    blocks = [n for n in tree.body if isinstance(n, ast.If) and ast.unparse(n.test) == "__name__ == '__main__'"]
    used = {x.id for b in blocks for x in walk(b) if isinstance(x, ast.Name)}
    for n in tree.body:
        if n not in blocks and used:
            used -= {x.id for x in walk(n) if isinstance(x, ast.Name)} | {x.value for x in walk(n) if isinstance(x, ast.Constant) and isinstance(x.value, str)}
    return used & {"main", "_main", "test", "_test", "usage", "_usage"}


def name_ends(e, assigned, depth=0):
    """The known beginnings and ends of a name put together at run time: {("visit_", "")} for `"visit_" + kind`; nothing for one that is written out."""
    if isinstance(e, ast.Constant):
        return set()
    if isinstance(e, ast.JoinedStr) and e.values:
        a, b = e.values[0], e.values[-1]
        return {(a.value if isinstance(a, ast.Constant) else "", b.value if isinstance(b, ast.Constant) else "")}
    if isinstance(e, ast.BinOp) and isinstance(e.op, ast.Add):
        a, b = ({(x.value, x.value)} if isinstance(x, ast.Constant) and isinstance(x.value, str) else name_ends(x, assigned, depth) or {("", "")} for x in (e.left, e.right))
        return {(p, s) for p, _ in a for _, s in b}
    text = e.left if isinstance(e, ast.BinOp) and isinstance(e.op, ast.Mod) else e.func.value if isinstance(e, ast.Call) and isinstance(e.func, ast.Attribute) and e.func.attr == "format" else None
    if isinstance(text, ast.Constant) and isinstance(text.value, str):
        parts = re.split(r"%(?:\(\w+\))?[a-z]" if isinstance(e, ast.BinOp) else r"\{[^}]*\}", text.value)
        return {(parts[0], parts[-1])}
    if isinstance(e, ast.IfExp):
        return name_ends(e.body, assigned, depth) | name_ends(e.orelse, assigned, depth)
    if isinstance(e, ast.Name) and depth < 3 and e.id in assigned:
        return set().union(*(name_ends(x, assigned, depth + 1) for x in assigned[e.id]))
    return {("", "")}


def static_test(t):
    """Value of a platform or version test that is already known when compiling, else None."""
    if isinstance(t, ast.UnaryOp) and isinstance(t.op, ast.Not):
        v = static_test(t.operand)
        return None if v is None else not v
    if isinstance(t, ast.BoolOp):
        vals, stop = [static_test(v) for v in t.values], isinstance(t.op, ast.Or)
        return stop if stop in vals else None if None in vals else not stop
    known = {"os.name": os.name, "sys.platform": sys.platform, "sys.version_info": sys.version_info[:2]}
    if isinstance(t, ast.Call) and isinstance(t.func, ast.Attribute) and t.func.attr == "startswith" \
            and ast.unparse(t.func.value) == "sys.platform" and isinstance(t.args[0], ast.Constant):
        return sys.platform.startswith(t.args[0].value)
    if isinstance(t, ast.Compare) and len(t.ops) == 1:
        a, b, op = known.get(ast.unparse(t.left)), t.comparators[0], type(t.ops[0])
        try:
            b = ast.literal_eval(b)
        except ValueError:
            return None
        if a is None or op not in (ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.In, ast.NotIn):
            return None
        if isinstance(a, tuple):
            if not isinstance(b, tuple) or len(b) > 2:
                return None
            a = a[:max(len(b), 1)] if op in (ast.Eq, ast.NotEq) else a
        return {ast.Eq: lambda: a == b, ast.NotEq: lambda: a != b, ast.Lt: lambda: a < b, ast.LtE: lambda: a <= b,
                ast.Gt: lambda: a > b, ast.GtE: lambda: a >= b, ast.In: lambda: a in b, ast.NotIn: lambda: a not in b}[op]()
    return None


def mangle(n, cls):
    if cls and n.startswith("__") and not n.endswith("__") and "." not in n and cls.strip("_"):
        return "_" + cls.lstrip("_") + n
    return n


def resolve(scope, name, skip_class=False):
    """Scope defining `name` as a local/cell/class variable, or None for globals."""
    s = scope
    while s.kind != "module":
        if s.kind == "class" and (s is not scope or skip_class):
            if name == "__class__" and s.class_cell:
                return s
        elif name in s.globals:
            return None
        elif name in s.bound and name not in s.nonlocals:
            return s
        s = s.parent
    return None


def in_namespace(d, scope, name):
    """Whether the variable `name` that code in `scope` finds in scope d is an entry of the namespace of a class."""
    return d.kind == "class" and (name != "__class__" or d is scope)


class Fn:
    """State of the C++ function being emitted."""

    def __init__(self, scope):
        self.scope, self.lines, self.ind = scope, [], 1
        self.ctx, self.sure, self.line = [], set(), None
        self.near = None                                # what a raise meets first: the number of a try with handlers, False for a finally or a with, None for nothing
        self.near_used = set()
        self.near_call = None                           # the call that a short try is about
        self.copied = []                                # (variable, place) of the parameters that get other values, until declare()


REPLACED = {    # modules whose source only works with the interpreter's own import machinery
    "requests.packages": "from .compat import chardet\nimport urllib3, idna\nimport urllib3.exceptions, urllib3.util\n",
    "niquests.packages": "import urllib3_future as urllib3, idna, charset_normalizer\nimport charset_normalizer as chardet\nimport urllib3_future.exceptions, urllib3_future.util\n",
}
RENAMED = {     # packages that those modules show under a name of their own
    "requests.packages.": {"urllib3": "urllib3", "idna": "idna", "chardet": "chardet"},
    "niquests.packages.": {"urllib3": "urllib3_future", "idna": "idna", "charset_normalizer": "charset_normalizer", "chardet": "charset_normalizer"},
}
_sre_codes = importlib.import_module("re._constants")
def host_definitions(src, names, edits):
    """The top-level definitions of a CPython module with these names, in their order there; edits: (old, new) texts."""
    names, out, lines = set(names), [], src.splitlines(True)
    for n in ast.parse(src).body:
        t = [getattr(x, "id", None) for x in walk(n.targets[0])] if isinstance(n, ast.Assign) else [getattr(n, "name", None)]
        if names.intersection(t):
            names.difference_update(t)
            out.append("".join(lines[min([n.lineno] + [d.lineno for d in getattr(n, "decorator_list", ())]) - 1:n.end_lineno]))
    assert not names, names
    out = "\n\n".join(out)
    for old, new in edits:
        done = old.sub(lambda m: new, out) if isinstance(old, re.Pattern) else out.replace(old, new)
        assert done != out, old
        out = done
    return out


HOST_EDITS = {
    "inspect": [("eval(value, globals, locals)", "_annoteval.run(_annoteval.parse(value), globals, locals)"),
                ("text_sig = base.__text_signature__", "text_sig = _class_params(base)")],
    "traceback": [       # no source lines, so no carets under them
        ("linecache.getline(", "_getline("), ("            linecache.lazycache(filename, f.f_globals)\n", ""), ("            linecache.checkcache(filename)\n", "            pass\n"),
        ("textwrap.indent(text_gen, indent_str, lambda line: True)", "_indent(text_gen, indent_str)"), ("textwrap.indent(text, indent_str, lambda line: True)", "_indent(text, indent_str)"),
        (re.compile(r"    @property\n    def _dedented_lines.*?(?=    @property\n    def line)", re.S), ""), (re.compile(r"    def _should_show_carets.*?(?=    def format\()", re.S), ""),
        (re.compile(r"        if frame_summary._dedented_lines and.*?(?=        if frame_summary.locals:)", re.S), "        if frame_summary.line:\n            row.append('    ' + frame_summary.line + '\\n')\n"),
        ("isinstance(self.__notes__, collections.abc.Sequence)", "_is_sequence(self.__notes__)"), ("collections.deque(frame_gen, maxlen=-limit)", "tuple(frame_gen)[limit:]"),
        ("""warnings.warn('Deprecated in 3.13. Use exc_type_str instead.',
                      DeprecationWarning, stacklevel=2)""", "_warn('Deprecated in 3.13. Use exc_type_str instead.')"),
        ("list(frame.f_builtins)", "list(vars(builtins))"), (re.compile(r"    try:\n        import _suggestions\n.*?(?=    # Compute closest)", re.S), ""),
    ],
}


def io_layers(src):
    """The buffered and text layers of the io module, out of CPython's own version of them in Python, with the messages of the one in C."""
    def cls(name): return re.search(rf"^class {name}\b.*?(?=^class |\Z)", src, re.M | re.S)[0].rstrip() + "\n\n\n"
    out = "".join(map(cls, ("_BufferedIOMixin", "BufferedReader", "BufferedWriter", "BufferedRWPair", "BufferedRandom", "IncrementalNewlineDecoder", "TextIOWrapper")))
    for old, new in IO_LAYERS:
        assert re.search(old, out, re.M | re.S), old
        out = re.sub(old, lambda m: new, out, flags=re.M | re.S)
    return out


NATIVE_LAYER = """
    def __new__(cls, raw=None, buffer_size=DEFAULT_BUFFER_SIZE, *args, **kwargs):
        if cls is %s and _viper.file_layer(raw) == 1 and raw.%s and buffer_size > 0:
            return _viper.file_buffer(raw, buffer_size)
        return super().__new__(cls)

    __module__ = "_io"
    _raw = None
    _detached = False

    def __getattr__(self, name):
        if name in ("_read_lock", "_write_lock"):
            raise ValueError("I/O operation on uninitialized object")
        raise AttributeError(f"'{type(self).__module__}.{type(self).__qualname__}' object has no attribute '{name}'")
"""
IO_LAYERS = [       # (pattern, text) for io_layers
    (r"(?<=\()BufferedIOBase(?=\):)", "_BufferedIOBase"), (r"(?<=\()TextIOBase(?=\):)", "_TextIOBase"), (r"(?<=class IncrementalNewlineDecoder)\(codecs.IncrementalDecoder\)", ""),
    (r"        codecs.IncrementalDecoder.__init__\(self, errors=errors\)\n", "        self.errors = errors\n"),
    (r"(?<=class BufferedReader\(_BufferedIOMixin\):\n)", NATIVE_LAYER % ("BufferedReader", "readable()")),
    (r"(?<=class BufferedWriter\(_BufferedIOMixin\):\n)", NATIVE_LAYER % ("BufferedWriter", "writable()")),
    (r"(?<=class BufferedRandom\(BufferedWriter, BufferedReader\):\n)", NATIVE_LAYER % ("BufferedRandom", "readable() and raw.writable() and raw.seekable()")),
    (r"(?<=class BufferedRWPair\(_BufferedIOBase\):\n)", "\n    __module__ = '_io'\n"), (r"(?<=class IncrementalNewlineDecoder:\n)", "\n    __module__ = '_io'\n"),
    (r"(?<=class TextIOWrapper\(_TextIOBase\):\n)", """
    def __new__(cls, buffer=None, encoding=None, errors=None, newline=None, line_buffering=False, write_through=False, *args, **kwargs):
        if cls is TextIOWrapper and _viper.file_layer(buffer) == 2 and (newline is None or isinstance(newline, str)) and (encoding is None or isinstance(encoding, str) and _viper.file_codec(encoding)):
            return _viper.file_text(buffer, "utf-8" if encoding in (None, "locale") else encoding, errors or "strict", newline, line_buffering, write_through)
        return super().__new__(cls)

    __module__ = "_io"
"""),
    # what a detached layer says
    (r"        return self._raw\n", "        if self._raw is None:\n            raise ValueError('raw stream has been detached' if self._detached else 'I/O operation on uninitialized object')\n        return self._raw\n"),
    (r"        return self._buffer\n", "        if self._buffer is None:\n            raise ValueError('underlying buffer has been detached' if self._detached else 'I/O operation on uninitialized object')\n        return self._buffer\n"),
    (r"        if self.raw is None:\n            raise ValueError\(\"raw stream already detached\"\)\n        self.flush\(\)\n", "        self.flush()\n"),
    (r"        if self.buffer is None:\n            raise ValueError\(\"buffer is already detached\"\)\n", ""),
    (r"self.raw is not None and not self.closed", "not self.closed"), (r"self.buffer is not None and not self.closed", "not self.closed"), (r"self.raw is None or self.closed", "self.closed"),
    (r"\"invalid buffer size\"", "'buffer size must be strictly positive'"), (r"\"invalid number of bytes to read\"", "'read length must be non-negative or -1'"), (r"\"invalid whence value\"", "f'whence value {whence} unsupported'"),
    (r"\"can't write str to binary stream\"", "\"a bytes-like object is required, not 'str'\""),
    (r"\"flush on closed file\"", "'flush of closed file'"),
    (r"\"can't write %s to text stream\" %\n +s.__class__.__name__", "f'write() argument must be str, not {_name(s)}'"),
    (r"\"illegal newline type: %r\" % \(type\(newline\),\)", "f\"TextIOWrapper() argument 'newline' must be str or None, not {_name(newline)}\""), (r"\"illegal newline value: %r\" % \(newline,\)", "f'illegal newline value: {newline}'"),
    (r"f\"\{size!r\} is not an integer\"", "f\"argument should be integer or None, not '{type(size).__name__}'\""),
    (r"\"tell on closed file\"|\"write to closed file\"(?=\)\n        if not isinstance\(s, str\))|\"read from closed file\"", "'I/O operation on closed file.'"),
    # what comes from the raw stream is checked, and asked for with readinto
    (r"avail = min\(len\(self\._read_buf\) - self\._read_pos, len\(buf\)\)", "avail = min(len(self._read_buf) - self._read_pos, len(buf) - written)"),      # a mistake there
    (r"(?=        if size is not None and size < -1:)", "        self._checkClosed('read of closed file')\n"),
    (r"(?=    def _reset_read_buf\(self\):\n)", """    def flush(self): return self.raw.flush()

    def readline(self, size=-1):
        self._checkClosed("readline of closed file")
        return super().readline(size)

    def _raw_read(self, n):
        b = bytearray(n)
        k = self.raw.readinto(b)
        if k is None:
            return None
        try:
            k = _index(k)
        except TypeError as e:
            raise OSError("raw readinto() failed") from e
        if not 0 <= k <= n:
            raise OSError(f"raw readinto() returned invalid length {k} (should have been between 0 and {n})")
        return bytes(b) if k == n else bytes(memoryview(b)[:k])

"""), (r"self\.raw\.read\((?=wanted|to_read)", "self._raw_read("),
    (r"        except AttributeError:\n(?=            (?:return|pass))", "        except (AttributeError, ValueError):\n"),
    (r"        _BufferedIOMixin.__init__\(self, raw\)\n        if buffer_size <= 0:\n            raise ValueError\((.*?)\)\n", "        self._raw = None\n        buffer_size = _index(buffer_size)\n        if buffer_size <= 0:\n            raise ValueError('buffer size must be strictly positive')\n        _BufferedIOMixin.__init__(self, raw)\n"),
    # the sizes and positions
    (r"        if size is not None and size < -1:", "        if size is not None:\n            size = _index(size)\n        if size is not None and size < -1:"),
    (r"(?<=        self._checkClosed\(\"read of closed file\"\)\n)", "        size = _index(size)\n"), (r"(?<=        self._checkClosed\(\"peek of closed file\"\)\n)", "        size = _index(size)\n"),
    (r"        if whence not in valid_seek_flags:", "        whence, pos = _index(whence), _index(pos)\n        if whence not in valid_seek_flags:"),
    (r"        if whence == SEEK_CUR:\n", "        whence = _index(whence)\n        if whence == SEEK_CUR:\n"),
    (r"    def readline\(self, size=None\):\n(.*?)        if size is None:\n            size = -1\n.*?                size = size_index\(\)\n", """    _finalizing = False

    def readline(self, size=-1):
        if self.closed:
            raise ValueError("I/O operation on closed file.")
        size = _index(size)
"""),
    (r"(?<=        self._raw = raw\n)", "\n    _finalizing = False\n\n    def _dealloc_warn(self, source): pass\n"),
    # the order of the writes, and when the newlines seen are forgotten, are those of the C version too
    (r"            # XXX we can implement some more tricks.*?            return written\n", """            view = memoryview(b).cast("B")
            size, buf = len(view), self._write_buf
            if len(buf) + size <= self.buffer_size:
                buf += view
                return size
            try:
                self._flush_unlocked()
            except BlockingIOError as e:
                room = self.buffer_size - len(buf)
                buf += view[:room]
                if size <= room:
                    return size
                raise BlockingIOError(errno.EAGAIN, "write could not complete without blocking", room)
            written = 0
            while size - written > self.buffer_size:
                n = self.raw.write(view[written:])
                if n is None:
                    buf += view[written:written + self.buffer_size]
                    raise BlockingIOError(errno.EAGAIN, "write could not complete without blocking", written + self.buffer_size)
                if n < 0 or n > size - written:
                    raise OSError(f"raw write() returned invalid length {n} (should have been between 0 and {size - written})")
                written += n
            buf += view[written:]
            return size
"""),
    (r"                decoder.setstate\(\(b'', dec_flags\)\)\n", "                decoder.setstate((b'', dec_flags)) if position or dec_flags else decoder.reset()\n"),
    (r"        if cookie == 0 and self._decoder:", "        if start_pos == 0 and dec_flags == 0 and self._decoder:"),
    (r"_CHECK_ERRORS", "False"), (r"_CHUNK_SIZE = 2048", "_CHUNK_SIZE = 8192"),
    (r"        if not codecs.lookup", "        import codecs\n        if not codecs.lookup"),
    (r"        make_encoder = ", "        import codecs\n        make_encoder = "), (r"        make_decoder = ", "        import codecs\n        make_decoder = "),
    (r"os\.linesep", "_linesep"),
    # text waits here, as in the C version, until there is a chunk of it
    (r"        self\.buffer\.write\(b\)\n        if self\._line_buffering and \(haslf or \"\\r\" in s\):\n            self\.flush\(\)\n", """            now = self._line_buffering and (haslf or "\\r" in s)
        while self._waiting and self._waiting + len(b) > self._CHUNK_SIZE:
            self._writeflush()
        self._pending.append(b)
        self._waiting += len(b)
        if self._waiting >= self._CHUNK_SIZE or now or self._write_through:
            self._writeflush()
        if now:
            self.flush()
""".replace("            now", "        now", 1)),
    (r"(?=    def flush\(self\):\n        self\.buffer\.flush\(\)\n)", """    def _writeflush(self):
        if self._waiting:
            b, self._pending, self._waiting = b"".join(self._pending), [], 0
            self.buffer.write(b)

"""),
    (r"(?<=    def flush\(self\):\n)(?=        self\.buffer\.flush\(\)\n)", "        if self.closed:\n            raise ValueError('I/O operation on closed file.')\n        self._writeflush()\n"),
    (r"(?=        decoder = self\._decoder or self\._get_decoder\(\)\n        if size < 0:)", "        self._writeflush()\n"),
    (r"(?=        self\._check_newline\(newline\)\n        encoding = text_encoding)", "        self._buffer, self._detached, self._pending, self._waiting = None, False, [], 0\n"),
    (r"(?=        encoder = self\._encoder or self\._get_encoder\(\)\n        # XXX)", "        if self._encoder is None and not self.buffer.writable():\n            raise UnsupportedOperation('not writable')\n"),
    (r"(?<=        b = encoder\.encode\(s\)\n)", "        if not isinstance(b, bytes):\n            raise TypeError(f\"encoder should return a bytes object, not '{type(b).__name__}'\")\n"),
    (r"(?<=            newline = self\._readnl\n)", "        elif newline is not None and not isinstance(newline, str):\n            raise TypeError(f\"reconfigure() argument 'newline' must be str or None, not {_name(newline)}\")\n"),
    (r"raise TypeError\(\"invalid errors: %r\" % errors\)\n", "raise TypeError(f\"reconfigure() argument 'errors' must be str or None, not {_name(errors)}\")\n        else:\n            _codec_name(errors)\n"),
    (r"raise TypeError\(\"invalid encoding: %r\" % encoding\)\n", "raise TypeError(f\"reconfigure() argument 'encoding' must be str or None, not {_name(encoding)}\")\n            encoding.encode()\n"),
    (r"raise ValueError\(\"invalid encoding: %r\" % encoding\)", "raise TypeError(f\"TextIOWrapper() argument 'encoding' must be str or None, not {_name(encoding)}\")"),
    (r"raise ValueError\(\"invalid errors: %r\" % errors\)", "raise TypeError(f\"TextIOWrapper() argument 'errors' must be str or None, not {_name(errors)}\")\n            _codec_name(errors)"),
    (r"(?<=        self\._raw = None\n)(?=        return raw)", "        self._detached = True\n"), (r"(?<=        self\._buffer = None\n)(?=        return buffer)", "        self._detached = True\n"),
    (r"(?<=    _buffer = None\n)", "    _detached = False\n"),
]


PATCHES = {     # source changes for standard modules that rely on interpreter internals
    **({"xml.etree.ElementTree": [('"<%s %r at %#x>"', '"<%s %r at 0x%016X>"')]} if sys.platform == "win32" else {}),      # as its half in C writes addresses
    "scrapy.utils.misc": [("        src = inspect.getsource(func)\n", """        try:                                # it only warns of a generator that returns a value: there is no source to see it in
            src = inspect.getsource(func)
        except OSError:
            return False
""")],
    "OpenSSL._util": [("from cryptography.hazmat.bindings.openssl.binding import Binding\n", "from _pyopenssl_ffi import ffi, lib\n"), ("binding = Binding()\nffi = binding.ffi\nlib: Any = binding.lib\n", "")],
    "typeguard._decorators": [("""    module_source = _get_module_source(f)
    if module_source is None:
""", """    try:                         # its way without the source, there for the tests of pytest
        return wrap_with_type_checks(f)
    except TypeError:
        module_source = None
    if module_source is None:
"""), ("""    type_hints = get_type_hints(f, f.__globals__, include_extras=True)
""", """    try:
        type_hints = get_type_hints(f, f.__globals__, include_extras=True)
    except NameError:            # the class that is being made: looked up when the function is called
        type_hints = {k: ForwardRef(v) if isinstance(v, str) else v for k, v in f.__annotations__.items()}
""")],
    "random": [("import _random\n", "import _random\nimport _mt\n"),
               ("    def _randbelow_with_getrandbits(self, n):", "    _randbelow_with_getrandbits = _mt.m_below\n\n    def _below_(self, n):")],
    "copy": [("import weakref\n", "import weakref\nimport _viper\nfrom copyreg import __newobj__\n"),
             ("        rv = reductor(x)\n    else:\n        reductor = getattr(x, \"__reduce_ex__\", None)\n        if reductor is not None:\n            rv = reductor(4)", "        rv = reductor(x)\n    else:\n        y = _viper.copy_plain(x, _reconstruct, __newobj__)\n        if y is not None:\n            return y\n        reductor = getattr(x, \"__reduce_ex__\", None)\n        if reductor is not None:\n            rv = reductor(4)")],
    "selectors": [("import select\n", "import select\nimport _net\n"),
                  (re.compile(r"(?<=        timeout = None if timeout is None else max\(timeout, 0\)\n).*?        return ready\n(?=\n\nclass _PollLike)", re.S), "        return _net.ready(self._readers, self._writers, self._fd_to_key, timeout)\n")],
    # With callbacks waiting and no file but its own to look at, the loop asks the system only now and then: nobody else can have news for it.
    "asyncio.base_events": [("        event_list = self._selector.select(timeout)\n", """        if timeout == 0 and self._unasked < 32 and self._selector.__class__.__module__ == "selectors" and len(getattr(self._selector, "_fd_to_key", ())) == 1 == getattr(self, "_internal_fds", 0):
            self._unasked += 1
            event_list = []
        else:
            self._unasked = 0
            event_list = self._selector.select(timeout)
"""), ("class BaseEventLoop(events.AbstractEventLoop):\n", "class BaseEventLoop(events.AbstractEventLoop):\n    _unasked = 0\n"),
        ("        ntodo = len(self._ready)\n", "        ntodo = _aio.run_ready(self, len(self._ready))\n"), ("import collections\n", "import collections\nimport _aio\n"), (re.compile(r"\Z"), "\n\n_aio.setup_loop(BaseEventLoop)\n")],
    # Its languages are modules, not folders
    **dict.fromkeys(("cohere.client", "cohere.bedrock_client", "cohere.manually_maintained.tokenizers"), [("from tokenizers import Tokenizer  # type: ignore", (      # only to count tokens here; without it the server does
        "try:\n    from tokenizers import Tokenizer\nexcept ImportError:\n    class Tokenizer:\n        @staticmethod\n        def from_str(text): raise ImportError('Viper does not have the package tokenizers')"))]),
    "holidays.registry": [("                self.entity = getattr(importlib.import_module(self.module_name), self.entity_name)", """                try:
                    self.entity = getattr(importlib.import_module(self.module_name), self.entity_name)
                except ModuleNotFoundError as e:
                    raise NotImplementedError(f"a program made by Viper has only the countries and markets that are written in its source: {self.entity_name} is not there") from e""")],
    "neo4j._optional_deps": [("    import numpy as np", "    raise ImportError")], "neo4j._codec.hydration.http.v2.temporal": [("    import numpy\n", "    raise ImportError\n")],      # it wants its dates
    "faker.factory": [("Invalid configuration for faker locale `{locale}`", "Invalid configuration for faker locale `{locale}` (a program made by Viper has only en_US and those written in its source)")],
    "sanic.config": [('"TOUCHUP": _default', '"TOUCHUP": False')],         # it rewrites its own source code, to leave out the signals that nobody waits for
    "pendulum.locales.locale": [("import import_module, resources", "import import_module, util"), ("        locale_path = cast(Path, resources.files(__package__).joinpath(actual_locale))\n", ""),
                                ("while not locale_path.exists():", 'while util.find_spec(f"pendulum.locales.{actual_locale}") is None:')],
    "tiktoken.registry": [("import tiktoken_ext\n", "import tiktoken_ext\nimport tiktoken_ext.openai_public\n")],      # it looks for the modules there are
    "urllib.parse": [("import functools\n", "import functools\nimport _accel\n"),
                     ("        netloc = self.netloc\n        _, _, hostinfo = netloc.rpartition('@')\n", "        netloc = self.netloc\n        if type(netloc) is str:\n            return _accel.url_host(netloc)\n        _, _, hostinfo = netloc.rpartition('@')\n"),
                     ("        separator = '%' if isinstance(hostname, str) else b'%'\n", "        if type(hostname) is str and '%' not in hostname:\n            return hostname.lower()\n        separator = '%' if isinstance(hostname, str) else b'%'\n"),
                     ("    url, scheme, _coerce_result = _coerce_args(url, scheme)\n    # Only lstrip", "    parts = _accel.url_split(url, scheme, allow_fragments)\n    if parts is not None:\n        return SplitResult(*parts)\n    url, scheme, _coerce_result = _coerce_args(url, scheme)\n    # Only lstrip"),
                     ("    scheme, netloc, url, query, fragment, _coerce_result = (\n", "    whole = _accel.url_unsplit(components)\n    if whole is not None:\n        return whole\n    scheme, netloc, url, query, fragment, _coerce_result = (\n"),
                     ("            encoding = 'utf-8'\n        if errors is None:\n            errors = 'strict'\n", "            if errors is None:\n                quoted = _accel.url_quote(string, safe)\n                if quoted is not None:\n                    return quoted\n            encoding = 'utf-8'\n        if errors is None:\n            errors = 'strict'\n"),
                     ("    if encoding is None:\n        encoding = 'utf-8'\n    if errors is None:\n        errors = 'replace'\n    return ''.join(", "    if encoding is None:\n        encoding = 'utf-8'\n    if errors is None:\n        errors = 'replace'\n    if encoding == 'utf-8':\n        text = _accel.url_unquote(string)\n        if text is not None:\n            return text\n    return ''.join(")],
    "asyncio.events": [("    running_loop, pid = _running_loop.loop_pid\n    if running_loop is not None and pid == os.getpid():\n        return running_loop\n", "    return _own.running_loop()\n"),
                       ("    _running_loop.loop_pid = (loop, os.getpid())\n", "    _own.set_running_loop(loop)\n"), ("class _RunningLoop(threading.local):\n    loop_pid = (None, None)\n\n\n_running_loop = _RunningLoop()\n", "import _lock as _own\n"),
                       ("        try:\n            self._context.run(self._callback, *self._args)\n        except (SystemExit, KeyboardInterrupt):\n            raise\n        except BaseException as exc:\n", "        try:\n            self._context.run(self._callback, *self._args)\n        except (SystemExit, KeyboardInterrupt):\n            raise\n        except BaseException as exc:\n            self._failed(exc)\n\n    def _failed(self, exc):\n        if True:\n"),
                       ("class AbstractServer:\n", "import _aio\n_aio.setup_handles(Handle, TimerHandle, contextvars.copy_context)\nHandle._failed      # called from C++\n\n\nclass AbstractServer:\n")],
    "asyncio.futures": [("'Result is not ready.'", "'Result is not set.'"), (re.compile(r"f'\{self\._state\}: \{self!r\}'"), "'invalid state'"),
                        ("_PyFuture = Future\n", "import _aio\n_aio.setup_future(Future, _FINISHED, exceptions.InvalidStateError, exceptions.CancelledError)\n_PyFuture = Future\n")],
    "asyncio.tasks": [("    def __wakeup(self, future):\n", """    def _odd_yield(self, result):
        blocking = getattr(result, '_asyncio_future_blocking', None)
        if blocking is None:
            if inspect.isgenerator(result):
                why = f'yield was used instead of yield from for generator in task {self!r} with {result!r}'
            else:
                why = f'Task got bad yield: {result!r}'
        elif futures._get_loop(result) is not self._loop:
            why = f'Task {self!r} got Future {result!r} attached to a different loop'
        elif not blocking:
            why = f'yield was used instead of yield from in task {self!r} with {result!r}'
        elif result is self:
            why = f'Task cannot await on itself: {self!r}'
        else:
            result._asyncio_future_blocking = False
            result.add_done_callback(self.__wakeup, context=self._context)
            self._fut_waiter = result
            if self._must_cancel and self._fut_waiter.cancel(msg=self._cancel_message):
                self._must_cancel = False
            return
        self._loop.call_soon(self.__step, RuntimeError(why), context=self._context)

    def __wakeup(self, future):
"""), ("_py_current_task = current_task\n", "import _aio\n_aio.setup_task(Task, _current_tasks, _register_task, _enter_task, _leave_task, _task_name_counter)\nTask._odd_yield      # called from C++\n_py_current_task = current_task\n")],
    "_collections_abc": [(re.compile(r"\Z"), "\nimport _viper\n_viper.match_abc(Sequence, Mapping)\nif \"array\" in sys.modules:\n    MutableSequence.register(sys.modules[\"array\"].array)\n")],
    "timeit": [("_globals = globals\n", "_globals = lambda: globals()\n")],
    "py_compile": [("import importlib._bootstrap_external\n", "")],
    "genericpath": [("import os\nimport stat\n", "import stat\n"), (re.compile(r"\Z"), "\nimport os\n")],      # os imports it back: in CPython os is always there already
    "html": [("import re as _re\n", "import re as _re\nfrom _accel import escape as _escape\n"), ('    s = s.replace("&", "&amp;")', '    if type(s) is str:\n        return _escape(s, 1 if quote else 0)\n    s = s.replace("&", "&amp;")')],
    "pickle": [("from _pickle import PickleBuffer", "from _picklebuffer import PickleBuffer"), ("    Pickler, Unpickler = _Pickler, _Unpickler\n    dump, dumps, load, loads = _dump, _dumps, _load, _loads\n", "    from _viper_pickle import Pickler, Unpickler, dump, dumps, load, loads\n"),
               ("        self.current_frame = io.BytesIO(self.file_read(frame_size))\n", "        frame = self.file_read(frame_size)\n        if len(frame) < frame_size:\n            raise UnpicklingError(\"pickle data was truncated\")\n        self.current_frame = io.BytesIO(frame)\n"),
               ("    def find_class(self, module, name):\n        # Subclasses", "    def _exactly(self, n):\n        d = self._unframer.read(n)\n        if len(d) < n:\n            raise UnpicklingError(\"pickle data was truncated\")\n        return d\n\n"
                "    def _line(self, least=2):\n        d = self._unframer.readline()\n        if len(d) < least or d[-1] != 10:\n            raise UnpicklingError(\"pickle data was truncated\")\n        return d\n\n    def find_class(self, module, name):\n        # Subclasses"),
               ("        self.read = self._unframer.read\n", "        self.read = self._exactly\n"), ("        self.readline = self._unframer.readline\n", "        self.readline = self._line\n"),
               ("        self.append(str(self.readline()[:-1], 'raw-unicode-escape'))", "        self.append(str(self._line(1)[:-1], 'raw-unicode-escape'))"),
               ("        read = self.read\n        dispatch = self.dispatch\n", "        read = self._unframer.read\n        dispatch = self.dispatch\n"),
               ("                    raise EOFError\n                assert isinstance(key, bytes_types)\n                dispatch[key[0]](self)\n",
                "                    raise EOFError(\"Ran out of input\")\n                f = dispatch.get(key[0])\n                if f is None:\n                    raise UnpicklingError(f\"invalid load key, '{key.decode() if 32 <= key[0] < 127 else '\\\\x%02x' % key[0]}'.\")\n                f(self)\n"),
               ("        except _Stop as stopinst:\n            return stopinst.value\n", "        except _Stop as stopinst:\n            return stopinst.value\n        except IndexError as e:\n            if len(self.stack) > 2 or str(e) not in (\"pop from empty list\", \"list index out of range\"):\n                raise\n"
                "            raise UnpicklingError(\"unexpected MARK found\" if self.metastack else \"unpickling stack underflow\") from None\n"),
               ("        items = self.stack\n        self.stack = self.metastack.pop()\n", "        items = self.stack\n        if not self.metastack:\n            raise UnpicklingError(\"could not find MARK\")\n        self.stack = self.metastack.pop()\n"),
               ("            return getattr(sys.modules[module], name)\n\n    def load_reduce", "            try:\n                return getattr(sys.modules[module], name)\n            except AttributeError:\n                raise AttributeError(f\"Can't get attribute {name!r} on {sys.modules[module]!r}\") from None\n\n    def load_reduce")],
    "networkx.utils.decorators": [
        ("return argmap._lazy_compile(__wrapper)(*args, **kwargs)", "return argmap._lazy_compile(func)(*args, **kwargs)"),      # it would give the function another __code__
        ("            real_func = func.__argmap__.compile(func.__wrapped__)\n", "            real_func = func.__dict__.get('_viper_real')\n            if real_func is None:\n"
         "                real_func = func.__dict__['_viper_real'] = func.__argmap__.compile(func.__wrapped__)\n                real_func.__defaults__ = func.__defaults__\n                real_func.__kwdefaults__ = func.__kwdefaults__\n            return real_func\n")],
    "shutil": [("    else:\n        if dir_fd is not None:\n            raise NotImplementedError(\"dir_fd unavailable", "    else:\n        if isinstance(path, bytes) and os.name != \"nt\":\n            path = os.fsdecode(path)\n        if dir_fd is not None:\n            raise NotImplementedError(\"dir_fd unavailable")],
    # The small functions that a page calls for each of its values. The classes of texts are made as their __new__ would, for the text itself.
    "markupsafe": [("    if type(s) is str:\n        return Markup(_escape_inner(s))\n", "    kind = type(s)\n    if kind is str:\n        return _accel.escaped(Markup, s, 2)\n    if kind is Markup:\n        return _accel.text_of(Markup, s)\n    if kind is int or kind is float:\n        return _accel.text_of(Markup, str(s))\n"), ("import string\n", "import string\nimport _accel\n"),
                   ("        if hasattr(object, \"__html__\"):\n            object = object.__html__()\n\n        if encoding is None:\n", "        if encoding is None and type(object) is str:\n            return _accel.text_of(cls, object)\n\n        if hasattr(object, \"__html__\"):\n            object = object.__html__()\n\n        if encoding is None:\n")],
    "django.utils.html": [("    if isinstance(text, Promise):\n        text = str(text)\n    if hasattr(text, \"__html__\"):\n        return text.__html__()\n", "    if type(text) is str:\n        return _accel.escaped(SafeString, text, 1)\n    if type(text) is SafeString:\n        return text\n    if isinstance(text, Promise):\n        text = str(text)\n    if hasattr(text, \"__html__\"):\n        return text.__html__()\n"),
                          ("    return SafeString(html.escape(str(text)))\n", "    text = str(text)\n    return _accel.escaped(SafeString, text, 1) if type(text) is str else SafeString(html.escape(text))\n"), ("import html\n", "import html\nimport _accel\n")],
    "django.db.models.base": [("        pre_init.send(sender=cls, args=args, kwargs=kwargs)\n", "        if pre_init.receivers:\n            pre_init.send(sender=cls, args=args, kwargs=kwargs)\n"),
                              ("        post_init.send(sender=cls, instance=self)\n", "        if post_init.receivers:\n            post_init.send(sender=cls, instance=self)\n"),
                              ("    def __del__(self):\n        self.fields_cache.clear()\n", "    def __del__(self):\n        cache = self.__dict__.get(\"fields_cache\")\n        if cache:\n            cache.clear()\n")],
    "django.template.context": [("        for d in reversed(self.dicts):\n            if key in d:\n                return d[key]\n        raise KeyError(key)\n", "        value = _accel.from_dicts(self.dicts, key, _accel)\n        if value is not _accel:\n            return value\n        for d in reversed(self.dicts):\n            if key in d:\n                return d[key]\n        raise KeyError(key)\n"),
                                ("        return any(key in d for d in self.dicts)\n", "        for d in self.dicts:\n            if key in d:\n                return True\n        return False\n"), ("from copy import copy\n", "from copy import copy\nimport _accel\n")],
    "django.template.base": [("                    if not hasattr(type(current), \"__getitem__\"):\n                        raise TypeError\n                    current = current[bit]\n",
                              "                    value = _accel.field_value(current, bit, _accel)\n                    if value is not _accel:\n                        current = value\n                    else:\n                        if not hasattr(type(current), \"__getitem__\"):\n                            raise TypeError\n                        current = current[bit]\n"),
                             ("    value = template_localtime(value, use_tz=context.use_tz)\n    value = localize(value, use_l10n=context.use_l10n)\n", "    if type(value) is SafeString or type(value) is str:       # what the two functions below give back as it is\n        return conditional_escape(value) if context.autoescape else str(value)\n    value = template_localtime(value, use_tz=context.use_tz)\n    value = localize(value, use_l10n=context.use_l10n)\n"),
                             ("import inspect\nimport logging\n", "import inspect\nimport _accel\nimport logging\nfrom django.utils.safestring import SafeString\n")],
    "django.utils.formats": [("    return numberformat.format(\n        value,\n        get_format(\"DECIMAL_SEPARATOR\", lang, use_l10n=use_l10n),\n        decimal_pos,\n        get_format(\"NUMBER_GROUPING\", lang, use_l10n=use_l10n),\n        get_format(\"THOUSAND_SEPARATOR\", lang, use_l10n=use_l10n),\n        force_grouping=force_grouping,\n        use_l10n=use_l10n,\n    )\n",
                              "    three = _format_cache.get(lang)          # the other keys are pairs\n    if three is None:\n        three = (get_format(\"DECIMAL_SEPARATOR\", lang, use_l10n=use_l10n), get_format(\"NUMBER_GROUPING\", lang, use_l10n=use_l10n), get_format(\"THOUSAND_SEPARATOR\", lang, use_l10n=use_l10n))\n        _format_cache[lang] = three\n"
                              "    return numberformat.format(value, three[0], decimal_pos, three[1], three[2], force_grouping, use_l10n)\n")],
    "django.utils.numberformat": [("    # Make the common case fast\n", "    if type(number) is str and not use_grouping:\n        text = _accel.number_text(number, decimal_sep, decimal_pos)\n        if text is not None:\n            return text\n    # Make the common case fast\n"), ("from decimal import Decimal\n", "from decimal import Decimal\nimport _accel\n")],
    "django.utils.safestring": [("    if hasattr(s, \"__html__\"):\n        return s\n", "    if type(s) is str:\n        return _accel.text_of(SafeString, s)\n    if hasattr(s, \"__html__\"):\n        return s\n"), ("from functools import wraps\n", "from functools import wraps\nimport _accel\n")],
    "django.utils.functional": [("    __getattr__ = new_method_proxy(getattr)", "    __getattr__ = _accel.lazy_ask(new_method_proxy(getattr), empty)"),
                                ("    def __getattribute__(self, name):\n        if name == \"_wrapped\":\n            # Avoid recursion", "    @_accel.lazy_get\n    def __getattribute__(self, name):\n        if name == \"_wrapped\":\n            # Avoid recursion"),
                                ("import copy\n", "import copy\nimport _accel\n"),
                                ("            if any(\n                isinstance(arg, Promise)\n                for arg in itertools.chain(args, kwargs.values())\n            ):\n                return lazy_func(*args, **kwargs)\n",
                                 "            for arg in args:\n                if isinstance(arg, Promise):\n                    return lazy_func(*args, **kwargs)\n            if kwargs:\n                for arg in kwargs.values():\n                    if isinstance(arg, Promise):\n                        return lazy_func(*args, **kwargs)\n")],
    "django.core.handlers.wsgi": [("            content_length = int(environ.get(\"CONTENT_LENGTH\"))\n", "            content_length = environ.get(\"CONTENT_LENGTH\")\n            content_length = 0 if content_length is None else int(content_length)\n")],
    "django.template.defaultfilters": [("    try:\n        input_val = str(text)\n        d = Decimal(input_val)\n", "    number = _dec.half_up(text, arg)\n    if number is not None:\n        return mark_safe(formats.number_format(number, abs(arg) if \".\" in number else 0, use_l10n=use_l10n, force_grouping=force_grouping))\n    try:\n        input_val = str(text)\n        d = Decimal(input_val)\n"),
                                       ("import re\n", "import re\nimport _dec\n")],
    "asgiref.local": [("        try:\n            return self._storage().data[key]\n", "        storage = self._data.get(None)\n        try:\n            return ({} if storage is None or storage.thread_id != threading.get_ident() else storage.data)[key]\n"),
                      (re.compile(r"(?s)\A(?=.*\.thread_id\b)(.*?)        # Lock acquisition inlined here for performance reasons\.\n        self\._lock\.acquire\(\)\n        try:\n            return getattr\(self\._storage, key\)\n        finally:\n            self\._lock\.release\(\)\n"),
                       lambda m: m[1] + "        storage = self._storage               # no lock to look at a value\n        held = storage._data.get(None)\n        if held is not None and held.thread_id == threading.get_ident() and key in held.data:\n            return held.data[key]\n"
                       "        if _accel.unseen():\n            raise AttributeError(key)\n        return getattr(storage, key)\n"), ("import asyncio\n", "import asyncio\nimport _accel\n")],
    "werkzeug.urls": [("        parts = iter(pattern.split(value))\n", "        if type(value) is str and \"%\" not in value:\n            return value\n        parts = iter(pattern.split(value))\n"),
                      ("    try:\n        data = domain.encode(\"ascii\")\n", "    if type(domain) is str and domain.isascii() and \"xn--\" not in domain.lower():\n        return domain\n    try:\n        data = domain.encode(\"ascii\")\n")],
    # No exception for a header that is not there.
    "werkzeug.datastructures.headers": [("        try:\n            rv = self._get_key(key)\n        except KeyError:\n            return default\n\n        if type is None:\n",
                                          "        if self.__class__ is Headers:\n            low = key.lower()\n            for k, rv in self._list:\n                if k.lower() == low:\n                    break\n            else:\n                return default\n        else:\n            try:\n                rv = self._get_key(key)\n            except KeyError:\n                return default\n\n        if type is None:\n"),
                                         ("        try:\n            self._get_key(key)\n        except KeyError:\n            return False\n\n        return True\n",
                                          "        if self.__class__ is Headers:\n            low = key.lower()\n            for k, _ in self._list:\n                if k.lower() == low:\n                    return True\n            return False\n        try:\n            self._get_key(key)\n        except KeyError:\n            return False\n\n        return True\n")],
    "markupsafe._native": [(re.compile(r"(?s)^def _escape_inner\(.*"), "import _accel\n\n\ndef _escape_inner(s, /): return _accel.escape(s, 2)\n")],
    "collections": [(re.compile(r"    namespace = \{\n        '_tuple_new'.*?        __new__\.__defaults__ = defaults\n", re.S), """    __new__ = _nt_new(typename, field_names, defaults)
    __new__.__doc__ = f'Create new instance of {typename}({arg_list})'
"""), (re.compile(r"class _OrderedDictKeysView.*?(?=try:\n    from _collections import OrderedDict)", re.S), ""),
                    ("from _collections import _tuplegetter", "from _collections import _tuplegetter, _nt_new")],
    "socket": [("__all__.extend(os._get_exports_list(_socket))", "__all__.extend(n for n in dir(_socket) if n[0] != '_' and type(getattr(_socket, n)) is not type(os))"),
               *((f'if hasattr(_socket.socket, "{x}"):', "if sys.platform != 'win32':") for x in ("sendmsg", "recvmsg"))],
    "ntpath": [(re.compile(r"    from nt import _path_isdir as isdir\n.*?(?=except ImportError)", re.S), "    from nt import _path_isjunction as isjunction\n")],
    "http.client": [("globals().update(http.HTTPStatus.__members__)",
                     "; ".join(f"{x} = http.HTTPStatus.{x}" for x in http.HTTPStatus.__members__))],
    "six": [('''    exec_("""def raise_from(value, from_value):
    try:
        raise value from from_value
    finally:
        value = None
""")''', """    def raise_from(value, from_value):
        raise value from from_value"""),
            ('if globals().get("__spec__") is not None:\n    __spec__.submodule_search_locations = []', "")],
    # exec is not available: the generated methods come from runtime/rt_data.inc.
    "dataclasses": [("import inspect\n", "import _viper\n"), ("inspect.get_annotations(cls)", "_annotations(cls)"),
                    (re.compile(r"    if not getattr\(cls, '__doc__'\):.*?cls\.__name__ \+ text_sig\)\n", re.S), "    if _viper.shows_docs() and not getattr(cls, '__do' 'c__', None):\n        _viper.class_put(cls, '__do' 'c__', _signature_text(cls, init, std_init_fields, kw_only_init_fields))\n"),
                    (re.compile(r"class _FuncBuilder:.*?(?=def _is_classvar)", re.S), '''
def _signature_text(cls, init, fields, keywords):
    """The docstring of a class that has none, None if only the signature of its own __init__ would tell."""
    if not init:
        return cls.__name__ + "()" if cls.__init__ is object.__init__ else None
    def ann(t):
        if getattr(t, "__module__", None) == "typing":
            return repr(t).replace("typing.", "")
        if isinstance(t, types.GenericAlias):
            return str(t)
        if isinstance(t, type):
            return t.__qualname__ if t.__module__ == "builtins" else f"{t.__module__}.{t.__qualname__}"
        return repr(t)
    def one(f):
        d = f.default
        return f"{f.name}: {ann(f.type)}" + ("" if d is MISSING and f.default_factory is MISSING else f" = {'<factory>' if d is MISSING else repr(d)}")
    return f"{cls.__name__}({', '.join([*map(one, fields), *['*'][:len(keywords)], *map(one, keywords)])})"


def _annotations(cls):
    """The annotations of the class itself. Those that are text in quotes keep them when the program does not read annotations."""
    return {k: v[1:-1] if isinstance(v, str) and v[:1] in ("'", '"') and v[-1:] == v[:1] else v
            for k, v in cls.__dict__.get("__annotations__", {}).items()}


class _FuncBuilder:
    def __init__(self, cls): self.cls, self.fns = cls, []

    def add(self, fn, overwrite_error=False, unconditional=False): self.fns.append((fn, overwrite_error, unconditional))

    def add_fns_to_class(self, cls):
        for fn, error, unconditional in self.fns:
            if unconditional:
                setattr(cls, fn.__name__, fn)
            elif _set_new_attribute(cls, fn.__name__, fn) and error:
                raise TypeError(f'Cannot overwrite attribute {fn.__name__} in class {cls.__name__}'
                                + ('' if error is True else ' ' + error))


def _init_fn(fields, std_fields, kw_only_fields, frozen, has_post_init, self_name, func_builder, slots):
    seen_default = None
    for f in std_fields:
        if f.init:
            if not (f.default is MISSING and f.default_factory is MISSING):
                seen_default = f
            elif seen_default:
                raise TypeError(f'non-default argument {f.name!r} follows default argument {seen_default.name!r}')
    plan = []
    for f in fields:
        if f._field_type is _FIELD_INITVAR:
            continue
        if f.default_factory is not MISSING:
            plan.append((f.name, 1 if f.init else 2, f.default_factory))
        elif f.init:
            plan.append((f.name, 0, None))
        elif slots and f.default is not MISSING:
            plan.append((f.name, 3, f.default))
    given = [_HAS_DEFAULT_FACTORY if f.default is MISSING and f.default_factory is not MISSING else f.default for f in (*std_fields, *kw_only_fields)]
    n = len(std_fields)
    post = [f.name for f in fields if f._field_type is _FIELD_INITVAR] if has_post_init else None
    fn = _viper.dc_init(func_builder.cls, self_name, [f.name for f in std_fields], [f.name for f in kw_only_fields],
                        [d for d in given[:n] if d is not MISSING], given[n:], MISSING, plan, frozen, post, _HAS_DEFAULT_FACTORY)
    fn.__annotations__ = {**{f.name: f.type for f in (*std_fields, *kw_only_fields)}, 'return': None}
    func_builder.add(fn)


def _frozen_get_del_attr(cls, fields, func_builder):
    names = [f.name for f in fields]
    func_builder.add(_viper.dc_frozen(cls, names, False, FrozenInstanceError), True)
    func_builder.add(_viper.dc_frozen(cls, names, True, FrozenInstanceError), True)


'''),
                    (re.compile(r"    self_tuple = _tuple_str\('self', flds\)\n    func_builder\.add_fn\('__hash__'.*?unconditional_add=True\)", re.S),
                     "    func_builder.add(_viper.dc_hash(cls, [f.name for f in flds]), False, True)"),
                    ("func_builder = _FuncBuilder(globals)", "func_builder = _FuncBuilder(cls)"),
                    (re.compile(r"    if repr:\n        flds = .*?(?=    if frozen:\n        _frozen_get)", re.S), '''
    if repr:
        func_builder.add(_viper.dc_repr(cls, [f.name for f in field_list if f.repr]))
    compared = [f.name for f in field_list if f.compare]
    if eq:
        func_builder.add(_viper.dc_eq(cls, compared))
    if order:
        for i in range(4):
            func_builder.add(_viper.dc_order(cls, compared, i), 'Consider using functools.total_ordering')

''')],
    # Decimal has no limit on the digits of an int.
    "dbm": [("                mod = __import__(name, fromlist=['open'])\n", """                if name == 'dbm.sqlite3':
                    import dbm.sqlite3 as mod
                elif name == 'dbm.gnu':
                    import dbm.gnu as mod
                elif name == 'dbm.ndbm':
                    import dbm.ndbm as mod
                else:
                    import dbm.dumb as mod
""")],
    "xml.dom.domreg": [("        mod = __import__(mod, {}, {}, ['getDOMImplementation'])\n", "        import xml.dom.minidom as mod\n")],
    "codeop": [("import __future__\n", "import __future__\nfrom _pyexec import _IncompleteInputError\n")],
    "_pydecimal": [("digits.append(digit)", "digits.append(digit + 0)"),      # True is 1
                   ("                    self._exp = value[2]\n                    self._is_special = False\n",
                    "                    if not -2**63 <= value[2] < 2**63:\n                        raise OverflowError('Python int too large to convert to C ssize_t')\n"
                    "                    self._exp = value[2]\n                    self._is_special = False\n"), (re.compile(r"raise ValueError\('Invalid tuple size.*?'\)", re.S), "raise ValueError('argument must be a sequence of length 3')"), (re.compile(r"\"Invalid sign\..*?\"\)", re.S), "'sign must be an integer with the value 0 or 1')"),
                   (re.compile(r"\"The second value in the tuple must .*?9\.\"\)", re.S), "'coefficient must be a tuple of digits')"), ("for digit in value[1]:", "for digit in value[1] if isinstance(value[1], (list, tuple)) else ('',):"),
                   (re.compile(r"\"The third value in the tuple must .*?'N'\.\"\)", re.S), "\"string argument in the third position must be 'F', 'n' or 'N'\" if isinstance(value[2], str) else 'exponent must be an integer')"),
                   ('"Cannot convert %r to Decimal" % value', 'f"conversion from {type(value).__name__} to Decimal is not supported"'), ("Cannot convert NaN to integer", "cannot convert NaN to integer"), ("Cannot convert infinity to integer", "cannot convert Infinity to integer"),
                   ("Cannot convert signaling NaN to float", "cannot convert signaling NaN to float"),
                   ("_signals = [Clamped, DivisionByZero, Inexact, Overflow, Rounded,\n            Underflow, InvalidOperation, Subnormal, FloatOperation]", "_signals = [Clamped, InvalidOperation, DivisionByZero, Inexact, FloatOperation, Overflow, Rounded, Subnormal, Underflow]"),
                   (re.compile(r"            raise TypeError\(\"%s must be an integer\" % name\)\n.*?(?=        return object)", re.S), "            raise TypeError('an integer is required')\n        if not -2**63 <= value < 2**63:\n            raise OverflowError('Python int too large to convert to C ssize_t')\n"
                    "        if vmin != '-inf' and value < vmin or vmax != 'inf' and value > vmax:\n            raise ValueError({'prec': 'valid range for prec is [1, MAX_PREC]', 'Emin': 'valid range for Emin is [MIN_EMIN, 0]', 'Emax': 'valid range for Emax is [0, MAX_EMAX]'}.get(name) or f'valid values for {name} are 0 or 1')\n"),
                   ('"%s must be a signal dict" % d', "'argument must be a signal dict'"), ('"%s is not a valid signal dict" % d', "'invalid signal dict'"), ('"%s: invalid rounding mode" % value', "_ROUNDINGS"), ('"%s cannot be deleted" % name', "'context attributes cannot be deleted'"),
                   (re.compile(r'"Unable to convert %s to Decimal" % (\w+)'), lambda m: f'f"conversion from {{type({m[1]}).__name__}} to Decimal is not supported"'), ('"Invalid format specifier: " + format_spec', "'invalid format string'"), ('"argument must be int or float."', "'argument must be int or float'"),
                   ("    if context in (DefaultContext,", "    if not isinstance(context, Context):\n        raise TypeError('argument must be a context')\n    if context in (DefaultContext,"),
                   (re.compile(r"(?<=    def __round__\(self, n)=None(?=\))"), "=_same"), ("        if n is not None:\n            # two-argument form", "        if n is not _same:\n            # two-argument form"), ("'Second argument to round should be integral'", "'optional arg must be an integer'"),
                   ("import math as _math\n", "import math as _math\n_same = object()\n"),
                   (re.compile(r"    def (?:compare|same_quantum|compare_signal|compare_total|compare_total_mag|copy_sign|to_eng_string)\(self[^\n]*context=None\):\n(?:        \"\"\".*?\"\"\"\n)?", re.S), lambda m: m[0] + "        if context is not None and not isinstance(context, Context):\n            raise TypeError('optional argument must be a context')\n"),
                   ("        raise error(explanation)\n", "        raise error([condition])\n"),        # the signals, as the C version shows them
                   (re.compile(r"( +)if context is None:\n +context = getcontext\(\)\n"), lambda m: f"{m[0]}{m[1]}elif not isinstance(context, Context):\n{m[1]}    raise TypeError('optional argument must be a context')\n"),
                   (re.compile(r"( +)if rounding is None:\n +rounding = context\.rounding\n"), lambda m: f"{m[0]}{m[1]}elif rounding not in Decimal._pick_rounding_function:\n{m[1]}    raise TypeError(_ROUNDINGS)\n"),
                   ("##### crud for parsing strings", "_ROUNDINGS = 'valid values for rounding are:\\n  [ROUND_CEILING, ROUND_FLOOR, ROUND_UP, ROUND_DOWN,\\n   ROUND_HALF_UP, ROUND_HALF_DOWN, ROUND_HALF_EVEN,\\n   ROUND_05UP]'\n##### crud for parsing strings"),
                   ("##### crud for parsing strings", "_dec.setup(Decimal, Context, DefaultContext, _current_context_var, getcontext, Inexact, Rounded, FloatOperation, _signals, DecimalTuple)\n##### crud for parsing strings"),
                   ("        self.flags[error] = 1\n", "        self.flags[error] = True\n        if error is Overflow:                # both come with it\n            self.flags[Inexact] = self.flags[Rounded] = True\n"),
                   ("                return (context._raise_error(DivisionByZero, 'x // 0', sign),\n                        context._raise_error(InvalidOperation, 'x % 0'))",
                    "                r = context._raise_error(InvalidOperation, 'x % 0')\n                return (context._raise_error(DivisionByZero, 'x // 0', sign), r)"),
                   ("import math as _math", "import math as _math; import _dec; from _viper import free_str as _str, free_int as _int, digits as _digits"),
                   ("tuple(map(int, self._int))", "_digits(self._int)"),
                   (re.compile(r"\bstr\("), "_str("), (re.compile(r"\bint\("), "_int(")],
    "zoneinfo._zoneinfo": [('f"{self.__class__.__name__}(', 'f"{self.__class__.__module__}.{self.__class__.__name__}('), ("class ZoneInfo(tzinfo):\n", "class ZoneInfo(tzinfo):\n    __module__ = 'zoneinfo'\n")],
    "gettext": [(re.compile(r"        ns = \{'_as_int'.*?        return ns\['func'\]\n", re.S), "        from _plural import compile_rule\n        return compile_rule(result, _as_int)\n")],
    "_strptime": [("skip_file_prefixes=(os.path.dirname(__file__),)", "skip_file_prefixes=tuple([os.path.join(os.path.dirname(__file__), x) for x in ('_strptime.py', 'time.py', 'datetime.py', '_pydatetime.py')])"), ("import calendar\n", "import calendar\nimport _dt\n"), ("    for index, arg in enumerate([data_string, format]):\n", "    r = _dt.strptime(None, data_string, format)\n    if r is not None:\n        return r\n    for index, arg in enumerate([data_string, format]):\n")],
    "_pydatetime": [("from operator import index as _index\n", "from operator import index as _to_int\n\n_same = object()\n\ndef _given(year, month, day):\n    if day is _same and isinstance(year, (bytes, str)):\n        return year, None if month is _same else month, None\n    for i, (n, x) in enumerate((('year', year), ('month', month), ('day', day)), 1):\n        if x is _same:\n            raise TypeError(f\"function missing required argument '{n}' (pos {i})\")\n    return year, month, day\n\ndef _index(v):\n    v = _to_int(v)\n    if -2**31 <= v < 2**31:\n        return v\n    if sys.platform != 'win32' and -2**63 <= v < 2**63:      # a C long has 64 bits there\n        raise OverflowError('signed integer is greater than maximum' if v > 0 else 'signed integer is less than minimum')\n    raise OverflowError('Python int too large to convert to C long')\n"),
                    (re.compile(r"    def replace\(self.*?(?=\n    __replace__)", re.S), lambda m: m[0].replace("=None", "=_same").replace(" is None", " is _same")),
                    ("        y, m, d = _ord2ymd(n)\n        return cls(y, m, d)\n", "        n = _index(n)\n        if n < 1:\n            raise ValueError('ordinal must be >= 1')\n        y, m, d = _ord2ymd(n)\n        return cls(y, m, d)\n"),
                    ("    # Year is bounded this way because 9999-12-31 is (9999, 52, 5)\n", "    try:\n        year, week, day = _index(year), _index(week), _index(day)\n    except OverflowError:\n        raise ValueError('ISO calendar component out of range') from None\n"),
                    # the common forms, made natively
                    (re.compile(r"(?<=def __new__\(cls, )year, month=None, day=None"), "year=_same, month=_same, day=_same"), ("    microsecond = _index(microsecond)\n", "    microsecond = _index(microsecond)\n    fold = _index(fold)\n"),
                    ('        if (month is None and\n            isinstance(year, (bytes, str)) and len(year) == 4', '        r = _dt.new_date(cls, year, month, day)\n        if r is not None:\n            return r\n        year, month, day = _given(year, month, day)\n        if (month is None and\n            isinstance(year, (bytes, str)) and len(year) == 4'),
                    ('        if (isinstance(year, (bytes, str)) and len(year) == 10', '        r = _dt.new_datetime(cls, year, month, day, hour, minute, second, microsecond, tzinfo, fold)\n        if r is not None:\n            return r\n        year, month, day = _given(year, month, day)\n        if (isinstance(year, (bytes, str)) and len(year) == 10'),
                    ('        if (isinstance(hour, (bytes, str)) and len(hour) == 6', '        r = _dt.new_time(cls, hour, minute, second, microsecond, tzinfo, fold)\n        if r is not None:\n            return r\n        if (isinstance(hour, (bytes, str)) and len(hour) == 6'),
                    (re.compile(r"(?<=milliseconds=0, minutes=0, hours=0, weeks=0\):\n)"), "        r = _dt.new_timedelta(cls, days, seconds, microseconds, milliseconds, minutes, hours, weeks)\n        if r is not None:\n            return r\n        for n, x in (('microseconds', microseconds), ('milliseconds', milliseconds), ('seconds', seconds), ('minutes', minutes), ('hours', hours), ('days', days), ('weeks', weeks)):\n            if not isinstance(x, (int, float)):\n                raise TypeError(f'unsupported type for timedelta {n} component: {type(x).__name__}')\n"),
                    ("Invalid weekday: {day}", "Invalid day: {day}"), ("        return (f'{self.__class__.__name__}'", "        return (f'datetime.{self.__class__.__name__}'"),
                    ("        if isinstance(other, date):\n            days1", "        if isinstance(other, date) and not isinstance(other, datetime):\n            days1"),
                    ("subclass\")\n", "subclass, not type '%s'\" % type(tz).__name__)\n"),
                    (re.compile(r"(        if self\._tzinfo is not None:\n +assert s\[-1:\] == \"\)\"\n.*?\n)(        if self\._fold:\n.*?fold=1\)\"\n)", re.S), lambda m: m[2] + m[1]),
                    ("    try:\n        fmt = specs[timespec]\n", "    if not isinstance(timespec, str):\n        raise TypeError(f'isoformat() argument 1 must be str, not {type(timespec).__name__}')\n    try:\n        fmt = specs[timespec]\n"),
                    ("""        s = ("%04d-%02d-%02d%c" %""", """        if not isinstance(sep, str) or len(sep) != 1:
            raise TypeError(f"isoformat() argument 1 must be a unicode character, not {type(sep).__name__}")
        if not isinstance(timespec, str):
            raise TypeError(f"isoformat() argument 2 must be str, not {type(timespec).__name__}")
        s = ("%04d-%02d-%02d%c" %"""),
                    (re.compile(r"def _get_class_module\(self\):\n(?:    .*\n)+"), "def _get_class_module(self): return 'datetime.' if self.__class__.__module__ == 'datetime' else ''\n"), (re.compile(r'"%s\.%s\('), '"%s%s('),
                    ('__all__ = ("date"', '__name__ = "datetime"\nimport _dt\n__all__ = ("date"'), (re.compile(r"\Z"), "\n_dt.setup(datetime, timedelta, date, time, tzinfo)\n"),
                    ("        import _strptime\n", "        for i, a in ((1, date_string), (2, format)):\n            if not isinstance(a, str):\n                raise TypeError(f'strptime() argument {i} must be str, not {type(a).__name__}')\n        r = _dt.strptime(cls, date_string, format)\n        if r is not None:\n            return r\n        import _strptime\n"),
                    ("        return _wrap_strftime(self, format, self.timetuple())\n", "        r = _dt.strftime(self, format)\n        if r is not None:\n            return r\n        if not isinstance(format, str):\n            raise TypeError(f'strftime() argument 1 must be str, not {type(format).__name__}')\n        return _wrap_strftime(self, format, self.timetuple())\n"),
                    ("        frac, t = _math.modf(t)\n", "        if t != t:\n            raise ValueError('Invalid value NaN (not a number)')\n        if not -2**63 <= t < 2**63:\n            raise OverflowError('timestamp out of range for platform time_t')\n        if not utc:\n            r = _dt.from_timestamp(cls, t, tz)\n            if r is not None:\n                return r\n        frac, t = _math.modf(t)\n"),
                    ('        """Return integer POSIX timestamp."""\n', '        r = _dt.mktime(self)\n        if r is not None:\n            return r\n'),
                    (re.compile('        """Construct a date from a string in ISO 8601 format\\."""' + r'\n.*?(?=\n    (?:@classmethod|def ))', re.S), "        if not isinstance(date_string, str):\n            raise TypeError('fromisoformat: argument must be str')\n        r = _dt.iso(0, date_string)\n        if r is None:\n            raise ValueError(f'Invalid isoformat string: {date_string!r}')\n        return cls(*r)\n"),
                    (re.compile('        """Construct a time from a string in one of the ISO 8601 formats\\."""' + r'\n.*?(?=\n    (?:@classmethod|def ))', re.S), "        if not isinstance(time_string, str):\n            raise TypeError('fromisoformat: argument must be str')\n        r = _dt.iso(1, time_string)\n        if r is None:\n            raise ValueError(f'Invalid isoformat string: {time_string!r}')\n        *r, z = r\n        return cls(*r, z if z is None else timezone.utc if z == (0, 0) else timezone(timedelta(0, *z)))\n"),
                    (re.compile('        """Construct a datetime from a string in one of the ISO 8601 formats\\."""' + r'\n.*?(?=\n    (?:@classmethod|def ))', re.S), "        r = _dt.parse(cls, date_string)\n        if r is not None:\n            return r\n        if not isinstance(date_string, str):\n            raise TypeError('fromisoformat: argument must be str')\n        r = _dt.iso(2, date_string)\n        if r is None:\n            raise ValueError(f'Invalid isoformat string: {date_string!r}')\n        *r, z = r\n        return cls(*r, z if z is None else timezone.utc if z == (0, 0) else timezone(timedelta(0, *z)))\n"),
                    # the messages of the C version
                    ('"timedelta(hours=24).")', '"timedelta(hours=24), not %r." % (offset,))'),
                    ('raise OverflowError("timedelta # of days is too large: %d" % d)', 'raise OverflowError("days=%d; must have magnitude <= 999999999" % d if abs(d) < 2**31 else "Python int too large to convert to C int")'),
                    ("        delta += other\n", "        try:\n            delta += other\n        except OverflowError:\n            raise OverflowError('date value out of range') from None\n"),
                    ("'year must be in %d..%d' % (MINYEAR, MAXYEAR), year)", "f'year {year} is out of range')"), ("'day must be in 1..%d' % dim, day)", "'day is out of range for month')"),
                    (re.compile(r"(?<=raise ValueError\('month must be in 1\.\.12'), month"), ""),
                    (re.compile(r"(?<=must be in 0\.\.59'), \w+|(?<=in 0\.\.23'), \w+|(?<=0\.\.999999'), \w+|(?<=either 0 or 1'), \w+"), ""),
                    (re.compile(r'"result out of range"'), '"date value out of range"'), ('"cannot compare naive and aware times"', '"can\'t compare offset-naive and offset-aware times"'),
                    ('"cannot compare naive and aware datetimes"', '"can\'t compare offset-naive and offset-aware datetimes"'), ('"cannot mix naive and timezone-aware time"', '"can\'t subtract offset-naive and offset-aware datetimes"')],
    # The source lines are not there to be shown.
    "warnings": [("            import linecache\n            line = linecache.getline(msg.filename, msg.lineno)", "            line = linecache = None"),
                 ("    import linecache\n    linecache.getlines(filename, module_globals)\n", ""), ("import linecache, traceback", "import traceback"), ("line = linecache.getline(filename, lineno)", "line = ''"),
                 (re.compile(r"            import tracemalloc\n.*?(?=        if tb is not None)", re.S), "            suggest_tracemalloc, tb = True, None\n        except Exception:\n            pass\n\n")],
    # The version comes from sys.getwindowsversion, not from running `ver`.
    "platform": [("supported_platforms=('win32', 'win16', 'dos')", "supported_platforms=()")],
    # Of Python's Makefile on Linux: there is no Python installation around a compiled program.
    "sysconfig": [(re.compile(r"(?<=def _init_posix\(vars\):\n).*?(?=\ndef )", re.S), """    vars.update(TZPATH="/usr/share/zoneinfo:/usr/lib/zoneinfo:/usr/share/lib/zoneinfo:/etc/zoneinfo", EXT_SUFFIX=".so", SOABI="", Py_GIL_DISABLED=0)

""")],
    # _winapi, msvcrt and _posixsubprocess come from pylib; on Windows communicate() reads the pipes with native threads.
    "multiprocessing.spawn": [("import runpy\n", "import _viper\n"), ("    if getattr(sys, 'frozen', False):\n        return ([sys.executable,", "    if True:\n        return ([os.fsdecode(get_executable()),"),
                              (re.compile(r"def _fixup_main_from_name.*?(?=def import_main_path)", re.S), """def _fixup_main_from_path(main_path):
    if getattr(sys.modules.get('__main__'), '__file__', None) != main_path:         # a forked process has it already
        _viper.import_main()


_fixup_main_from_name = _fixup_main_from_path


""")],
    "multiprocessing.popen_spawn_win32": [("WINENV = not _path_eq(sys.executable, sys._base_executable)", "WINENV = False")],
    "re._constants": [
                      ("    globals().update({item.name: item for item in items})\n", ""),
                      ("del OPCODES[-2:]", ", ".join(map(str, _sre_codes.OPCODES)) + ", MIN_REPEAT, MAX_REPEAT = OPCODES\ndel OPCODES[-2:]"),
                      ("\n# replacement operations", "\n" + "\n".join(f"{', '.join(map(str, getattr(_sre_codes, x)))} = {x}" for x in ("ATCODES", "CHCODES")) + "\n\n# replacement operations")],
    "multiprocessing.reduction": [("register(type(list.append), _reduce_method_descriptor)\nregister(type(int.__add__), _reduce_method_descriptor)\n", "")],     # all functions written in C have one type here, and pickle knows them
    "multiprocessing.resource_tracker": [("args += ['-c', cmd % r]", "args = [exe, '--multiprocessing-tracker', str(r)]")],
    "subprocess": [("                args = list2cmdline(args)\n", "                args = list2cmdline(os._once(executable or (args := list(args))[0], args) if args else args)\n"),
                   ("            else:\n                args = list(args)\n\n            if shell:", "            else:\n                args = list(args)\n                args = os._once(executable or args[0], args) if args else args\n\n            if shell:"),
                   ("""try:
    import msvcrt
except ModuleNotFoundError:
    _mswindows = False
else:
    _mswindows = True""", """_mswindows = sys.platform == "win32"
if sys.platform == "win32":
    import msvcrt"""), ("if _mswindows:\n    import _winapi", 'import _viper_pipe\nif sys.platform == "win32":\n    import _winapi'),
                   ("io.open(p2cwrite, 'wb', bufsize)", "_viper_pipe.open_pipe(p2cwrite, 'w', bufsize)"),
                   ("io.open(c2pread, 'rb', bufsize)", "_viper_pipe.open_pipe(c2pread, 'r', bufsize)"),
                   ("io.open(errread, 'rb', bufsize)", "_viper_pipe.open_pipe(errread, 'r', bufsize)"),
                   (re.compile(r"            # Start reader threads feeding into a list.*?            return \(stdout, stderr\)\n", re.S), '''\
            for f in (self.stdout, self.stderr):
                if f:
                    _viper_pipe.drain(f)
            if self.stdin:
                self._stdin_write(input)
            for f in (self.stdout, self.stderr):
                if f and not _viper_pipe.drained(f, self._remaining_time(endtime)):
                    raise TimeoutExpired(self.args, orig_timeout)
            result = []
            for f in (self.stdout, self.stderr):
                result.append(f.read() if f else None)
                if f:
                    f.close()
            return tuple(result)
''')],
    # The console functions of Windows need ctypes; print() already writes Unicode.
    "click._compat": [(re.compile(r"from ?\._winconsole import _get_windows_console_stream"), "_get_windows_console_stream = lambda f, encoding, errors: None")],
    "paramiko.ed25519key": [("import nacl.signing\n", "import _ed25519 as nacl\n")],
    "cryptography.utils": [("""    if not isinstance(module, _ModuleWithDeprecations):
        sys.modules[module_name] = module = _ModuleWithDeprecations(module)
    dv = _DeprecatedValue(value, message, warning_class)
""", """    dv = _DeprecatedValue(value, message, warning_class)
    if name is not None:
        if "_deprecated_names" not in vars(module):
            module._deprecated_names = {}
            module.__getattr__ = _deprecated_getter(module)
        vars(module).pop(name, None)
        module._deprecated_names[name] = dv
        return dv
"""), ("def deprecated(\n", """def _deprecated_getter(module):          # a module cannot take the place of another
    def __getattr__(name):
        dv = module._deprecated_names.get(name)
        if dv is None:
            raise AttributeError(f"module {module.__name__!r} has no attribute {name!r}")
        warnings.warn(dv.message, dv.warning_class, stacklevel=2)
        return dv.value
    return __getattr__


def deprecated(\n""")],
    **{f"cryptography.hazmat.primitives.asymmetric.{m}": [(re.compile(r"utils\.deprecated\(\n    \w+,(?=[^)]*\n    name=\"(\w+With\w+)\")"), lambda m: f"utils.deprecated(\n    {m[1]},")] for m in ("dh", "dsa")},      # the other name is gone by then
    "deepdiff.helper": [(re.compile(r"= np\.(complex64|complex128|cdouble|complexfloating|datetime64)\b"), lambda m: f"= getattr(np, '{m[1]}', type('{m[1]}', (), {{}}))")],      # Viper's numpy has no complex numbers and dates
    "billiard.einfo": [(re.compile(r"= code\.(co_names|co_nlocals|co_stacksize)$", re.M), lambda m: f"= getattr(code, '{m[1]}', {'()' if m[1] == 'co_names' else 0})")],
    # It loads a second copy of html.parser to change it; here the program shares one, changed.
    "markdown.htmlparser": [("htmlparser = importlib.util.module_from_spec(spec)\nspec.loader.exec_module(htmlparser)", "import html.parser as htmlparser")],
    # Signal handlers in Python are not supported: Ctrl+C ends the program at once.
    "concurrent.futures": [("def __getattr__(name):", "from concurrent.futures.thread import ThreadPoolExecutor\n\n\ndef __getattr__(name):")],
    # The three functions CPython reaches through their address.
    "ctypes": [("PyDLL(\"python dll\", None, _sys.dllhandle)", "PyDLL(\"python dll\", None, _exe_handle)"), ("from _ctypes import _memmove_addr, _memset_addr, _string_at_addr, _cast_addr", "from _ctypes import _memmove_addr, _memset_addr, _string_at, _cast"),
               ("from struct import calcsize as _calcsize", "from struct import calcsize as _calcsize\nfrom _ctypes import _exe_handle"),
               ("_cast = PYFUNCTYPE(py_object, c_void_p, py_object, py_object)(_cast_addr)\n", ""), ("_string_at = PYFUNCTYPE(py_object, c_void_p, c_int)(_string_at_addr)\n", ""),
               ("from _ctypes import _wstring_at_addr", "from _ctypes import _wstring_at"), ("    _wstring_at = PYFUNCTYPE(py_object, c_void_p, c_int)(_wstring_at_addr)\n", "")],
    "threading": [("def main_thread():", "import _viper\n_viper.at_shutdown(_shutdown)\n\n\ndef main_thread():")],
    # What only serves their own tests, a print for debugging or a command line would bring pytest, hypothesis, rich and pygments: a third of the program.
    "trio._core._run": [("    from hypothesis import register_random\n", "    raise NotImplementedError(\"trio's plugin for hypothesis is not in programs made by Viper\")\n    register_random = None\n"),
                        ("        from hypothesis.internal.reflection import get_pretty_function_description\n", "        get_pretty_function_description = None\n")],
    "trio.testing._raises_group": [("        from pytest import ExceptionInfo  # noqa: PT013\n", "        raise ImportError\n")],
    "pydantic._internal._core_utils": [("    from rich.pretty import pprint\n", "    raise NotImplementedError('pretty_print_core_schema() needs rich, which is not in programs made by Viper')\n    pprint = None\n")],
    "fastapi.routing": [("inspect.getsourcefile(func)", "getattr(getattr(inspect.unwrap(func), '__code__', None), 'co_filename', None)"),
                        ("inspect.getsourcelines(func)[1]", "getattr(getattr(inspect.unwrap(func), '__code__', None), 'co_firstlineno', None)")],
    "httpx": [("    from ._main import main\n", "    raise ImportError\n"), ("because the required \"\n            \"dependencies were not installed.\\nMake sure you've installed \"\n            \"everything with: pip install 'httpx[cli]'\"", "because \"\n            \"it is not in programs made by Viper.\"")],
    "pydantic._internal._docs_extraction": [("    if use_inspect or sys.version_info >= (3, 13):\n", "    import _viper\n    return _viper.field_docs(cls.__module__, cls.__qualname__)\n    if use_inspect or sys.version_info >= (3, 13):\n")],
    "typing": [("import types\n", "import types\nimport _annoteval\n"), ("compile(arg_to_compile, '<string>', 'eval')", "_annoteval.parse(arg_to_compile)"),
               ("eval(self.__forward_code__, globalns, localns)", "_annoteval.run(self.__forward_code__, globalns, localns)")],
}


class AsyncToDef(ast.NodeTransformer):
    """`async def` becomes `def` with a mark, so that everything about functions holds for both."""
    def visit_AsyncFunctionDef(self, n):
        self.generic_visit(n)
        new = ast.copy_location(ast.FunctionDef(**{x: getattr(n, x, None) for x in n._fields}), n)
        new.is_async = True
        return new


class TypeParams(ast.NodeTransformer):
    """PEP 695: `def f[T]`, `class A[T]` and `type X = ...` as ordinary statements with explicit TypeVars."""
    HELPER = "_tp_"

    def __init__(self):
        self.pending, self.in_class, self.n = [], False, 0

    @staticmethod
    def needed(tree):
        return any(getattr(n, "type_params", None) or type(n).__name__ == "TypeAlias" for n in walk(tree))

    def module(self, tree):
        tree = self.visit(tree)
        at = next((i for i, s in enumerate(tree.body) if not (isinstance(s, ast.ImportFrom) and s.module == "__future__")
                   and not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))), len(tree.body))
        tree.body[at:at] = ast.parse(f"import _typing as {self.HELPER}").body
        return ast.fix_missing_locations(tree)

    def declare(self, n, params):
        """Names for the type parameters and the statements that create them, which go before the outermost class."""
        self.n += 1
        names, out = {p.name: f"_tp{self.n}_{p.name}" for p in params}, []
        lazy = lambda e: ast.Lambda(ast.arguments([], [], None, [], [], None, []), e) if e else ast.Constant(None)
        for p in params:
            kind = type(p).__name__
            args = [ast.Constant(kind), ast.Constant(p.name), lazy(getattr(p, "bound", None)),
                    ast.Constant(isinstance(getattr(p, "bound", None), ast.Tuple)), lazy(getattr(p, "default_value", None))]
            call = ast.Call(ast.Attribute(ast.Name(self.HELPER, ast.Load()), "_param", ast.Load()), args, [])
            out.append(ast.copy_location(ast.Assign([ast.Name(names[p.name], ast.Store())], call), n))
        for st in out:
            Renamer(names).visit(st.value)
        return names, out

    def flush(self, n):
        if self.in_class:
            return n
        out, self.pending = self.pending + [n], []
        return out

    def params_tuple(self, n, names):
        n.type_param_names = ast.fix_missing_locations(ast.copy_location(ast.Tuple([ast.Name(x, ast.Load()) for x in names.values()], ast.Load()), n))

    def visit_FunctionDef(self, n):
        old, self.in_class, outer, self.pending = self.in_class, False, self.pending, []
        self.generic_visit(n)
        self.in_class, inner, self.pending = old, self.pending, outer
        if n.type_params:
            names, made = self.declare(n, n.type_params)
            rn = Renamer(names)
            n.args, n.body, n.returns = rn.visit(n.args), [rn.visit(s) for s in n.body], n.returns and rn.visit(n.returns)
            self.params_tuple(n, names)
            self.pending += made
        self.pending += inner
        return self.flush(n)

    def visit_ClassDef(self, n):
        old, self.in_class, outer, self.pending = self.in_class, True, self.pending, []
        self.generic_visit(n)
        self.in_class, inner, self.pending = old, self.pending, outer
        if n.type_params:
            names, made = self.declare(n, n.type_params)
            rn = Renamer(names)
            n.bases, n.keywords = [rn.visit(b) for b in n.bases], [rn.visit(k) for k in n.keywords]
            first = {}                                # names of the parameters that the body gives to something else: `type T = int`
            for i, s in enumerate(n.body):
                for x in own_scope(s):
                    if x in names:
                        first.setdefault(x, i)
            early = [x for x, i in first.items() if any(isinstance(y, ast.Name) and y.id == x and isinstance(y.ctx, ast.Load) for s in n.body[:i + 1] for y in walk(s))]
            body = Renamer(names, set(first))
            n.body, inner = [body.visit(s) for s in n.body], [rn.visit(s) for s in inner]
            n.body[:0] = [ast.copy_location(ast.Assign([ast.Name(x, ast.Store())], ast.Name(names[x], ast.Load())), n) for x in early]
            self.params_tuple(n, names)
            items = [ast.Starred(ast.Name(names[p.name], ast.Load()), ast.Load()) if type(p).__name__ == "TypeVarTuple"
                     else ast.Name(names[p.name], ast.Load()) for p in n.type_params]
            n.bases.append(ast.Subscript(ast.Attribute(ast.Name(self.HELPER, ast.Load()), "Generic", ast.Load()), ast.Tuple(items, ast.Load()), ast.Load()))
            n.body.insert(0, ast.copy_location(ast.Assign([ast.Name("__type_params__", ast.Store())], n.type_param_names), n))
            self.pending += made
        self.pending += inner
        return self.flush(n)

    def visit_TypeAlias(self, n):
        names, made = self.declare(n, n.type_params)
        value = Renamer(names).visit(n.value)
        code = f"{n.name.id} = {self.HELPER}.TypeAliasType({n.name.id!r}, {self.HELPER}._Lazy(lambda: 0), type_params=({''.join(x + ', ' for x in names.values())}))"
        st = ast.parse(code).body[0]
        st.value.args[1].args[0].body = value
        for x in walk(st):
            if hasattr(x, "lineno"):
                x.lineno = x.end_lineno = n.lineno
        self.pending += made
        return self.flush(st)


def annotation_text(e):
    """The text of an annotation; type parameters under the names that the program gives them."""
    return re.sub(r"\b_tp\d+_", "", ast.unparse(e))


def field_docs(n):
    """The texts under the fields of a class, as pydantic finds them in the source."""
    out = {}
    for a, b in zip(n.body, n.body[1:]):
        if isinstance(a, ast.AnnAssign) and isinstance(a.target, ast.Name) and isinstance(b, ast.Expr) and isinstance(b.value, ast.Constant) and isinstance(b.value.value, str):
            out[a.target.id] = inspect.cleandoc(b.value.value)
    return out


def own_scope(s):
    """The names that a statement binds in the scope it is in."""
    if isinstance(s, (ast.FunctionDef, ast.ClassDef)):
        return [s.name]
    out, todo = [], [s]
    while todo:
        n = todo.pop()
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            out.append(n.name)
        elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            out.append(n.id)
        elif isinstance(n, ast.alias):
            out.append((n.asname or n.name).split(".")[0])
        elif not isinstance(n, FUNCS + COMPS):
            todo.extend(ast.iter_child_nodes(n))
    return out


class Renamer(ast.NodeTransformer):
    """hidden: names that keep their own meaning in this class body, though not in the functions inside."""
    def __init__(self, names, hidden=()):
        self.names, self.hidden = names, hidden

    def visit_Name(self, n):
        if n.id not in self.hidden:
            n.id = self.names.get(n.id, n.id)
        return n

    def visit_ClassDef(self, n):
        if not self.hidden:
            return self.generic_visit(n)
        n.bases, n.keywords, n.decorator_list = [self.visit(x) for x in n.bases], [self.visit(x) for x in n.keywords], [self.visit(x) for x in n.decorator_list]
        inside = Renamer(self.names)
        n.body = [inside.visit(s) for s in n.body]
        return n

    def function(self, n):
        a = n.args
        own = {p.arg for p in a.posonlyargs + a.args + a.kwonlyargs + [x for x in (a.vararg, a.kwarg) if x]}
        body = n.body if isinstance(n.body, list) else [n.body]
        own |= {x.id for s in body for x in walk(s) if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store)}
        inner = Renamer({k: v for k, v in self.names.items() if k not in own})
        n.args = self.visit(a)
        if isinstance(n, ast.FunctionDef):
            n.returns = n.returns and self.visit(n.returns)
            n.decorator_list = [self.visit(d) for d in n.decorator_list]
        n.body = [inner.visit(s) for s in body] if isinstance(n.body, list) else inner.visit(n.body)
        return n

    visit_FunctionDef = visit_Lambda = function


class CHalves(ast.NodeTransformer):
    """`import _io` gives the module that Viper has in its place."""

    def visit_Import(self, n):
        for a in n.names:
            if a.name in C_HALVES:
                a.name, a.asname = C_HALVES[a.name], a.asname or a.name
        return n

    def visit_ImportFrom(self, n):
        if not n.level and n.module in C_HALVES:
            n.module = C_HALVES[n.module]
        return n


class LibraryPrune(ast.NodeTransformer):
    """Prepare library modules: drop code for other platforms and `__main__` blocks."""

    def visit_If(self, n):
        self.generic_visit(n)
        t = ast.unparse(n.test)
        v = False if t in ("__name__ == '__main__'", "TYPE_CHECKING", "typing.TYPE_CHECKING") else static_test(n.test)
        if v is None:
            return n
        return (n.body if v else n.orelse) or ast.copy_location(ast.Pass(), n)

    def visit_ClassDef(self, n):
        self.generic_visit(n)
        if not any(isinstance(d, ast.Name) and d.id == "global_enum" for d in n.decorator_list):
            return n
        names = [t.id for s in n.body if isinstance(s, ast.Assign) for t in s.targets if isinstance(t, ast.Name)]
        return [n] + ast.parse("\n".join(f"{x} = {n.name}.{x}" for x in names)).body


class SixMoves(ast.NodeTransformer):
    """`from six.moves import x` finds modules at run time: import the real ones instead."""
    BUILTINS = {"input", "range", "map", "zip", "filter"}
    NAMES = {"xrange": ("builtins", "range"), "unichr": ("builtins", "chr"), "reduce": ("functools", "reduce"), "intern": ("sys", "intern"),
             "reload_module": ("importlib", "reload"), "getcwd": ("os", "getcwd"), "getcwdb": ("os", "getcwdb"),
             "shlex_quote": ("shlex", "quote"), "StringIO": ("io", "StringIO"), "cStringIO": ("io", "StringIO"),
             "UserDict": ("collections", "UserDict"), "UserList": ("collections", "UserList"), "UserString": ("collections", "UserString"),
             "zip_longest": ("itertools", "zip_longest"), "filterfalse": ("itertools", "filterfalse")}
    MODULES = {"cPickle": "pickle", "http_client": "http.client", "http_cookies": "http.cookies", "http_cookiejar": "http.cookiejar",
               "html_parser": "html.parser", "html_entities": "html.entities", "urllib_parse": "urllib.parse", "urllib_error": "urllib.error",
               "collections_abc": "collections.abc", "BaseHTTPServer": "http.server", "socketserver": "socketserver"}

    def visit_ImportFrom(self, n):
        if n.level or not n.module or not f"{n.module}.".startswith("six.moves."):
            return n
        rest, out = n.module[len("six.moves"):].lstrip("."), []
        if rest:
            n.module = self.MODULES.get(rest, rest)
            return n
        for a in n.names:
            if a.name in self.BUILTINS or a.name in self.NAMES:
                m, x = self.NAMES.get(a.name, ("builtins", a.name))
                new = ast.ImportFrom(m, [ast.alias(x, a.asname or a.name)], 0)
            else:
                new = ast.Import([ast.alias(self.MODULES.get(a.name, a.name), a.asname or a.name)])
            out.append(ast.copy_location(new, n))
        return out


class NeedNames(Exception):
    """The program has a \\N{...}: its regular expressions may need the names of the characters."""


class NeedAnnotations(Exception):
    """The program reads annotations: start again, evaluating them."""


READS_ANNOTATIONS = re.compile(r"\b(__annotations__|get_type_hints|get_annotations|signature|getfullargspec|__type_params__|TypedDict|NamedTuple|singledispatch\w*)\b"
                               r"|dataclass[\s\S]*\bfields\b|\bfields\b[\s\S]*dataclass")


class MissingPackage(CompileError):
    """The program imports packages that are not installed: {module: message}."""
    def __init__(self, modules, sourceless=()):
        super().__init__("\n".join(modules.values()))
        self.modules, self.sourceless = modules, sourceless         # sourceless: installed, but written in C and without their sources


# Modules that CPython has loaded, or has inside it, before it looks into any folder: a file of the program with such a name is never imported.
ALWAYS_FIRST = {*sys.builtin_module_names, "abc", "codecs", "io", "os", "site", "stat", "genericpath", "ntpath", "posixpath", "_collections_abc", "_sitebuiltins", "zipimport", "encodings"} - {"__main__"}


_temp = re.compile(r"\bt\d+\b")
_repeats = re.compile(r"\b(?:for|while|do)\b|\[[&=]?\]")
_operator = re.compile(r"\s*V t\d+ = (?:add|sub|mul|div_|fdiv|mod|binop|format_v|repr_v|str_v)\((?:[A-Z]+, )?(\w+)(?:, (\w+))?\);")
_takes = re.compile(r"(?:callv|callm|callmm|callk|callkm|callkmm|direct|tuple_of|list_of|dict_of|fstring_of|unpack_into)$")


def used_up(lines):
    """The lines of a function, where a temporary value used only once gives itself away: the objects that an expression only passes through go when Python lets them go, and fewer references are counted."""
    uses = {}
    for i, s in enumerate(lines):
        for m in _temp.finditer(s):
            uses.setdefault(m[0], []).append((i, m.start()))
    lines, todo, dropped = list(lines), {}, {}
    for t, at in uses.items():
        first, col = at[0]
        i = at[-1][0]
        s = lines[i]
        if len(at) > 3 or len(at) == 3 and at[1][0] != i:       # other uses come before, not in a loop: only the last one takes it
            if any(lines[k][c - 1] == "&" for k, c in at) or at[-2][0] == i:
                continue
            at = [at[0], at[-1]]
        if len(at) not in (2, 3) or not lines[first].startswith(f"V {t} = ", col - 2) or i == first or "[&" in s or "[=" in s or _repeats.search(s):
            continue
        if len(at) == 3 and not (at[1][0] == i and at[1][1] < s.find(" : callv(") < at[2][1] and " ? direct(" in s and s.count(" ? ") == 1):      # one of two ways of calling
            continue
        op = len(at) == 2 and _operator.fullmatch(s)
        if op and (t == op[1] or t == op[2]):
            pass
        elif any(not _given_away(s, c, t) for _, c in at[1:]):
            continue
        depth, heads = len(lines[first]) - len(lines[first].lstrip()), []
        for x in lines[first + 1:i + 1]:
            ind = len(x) - len(x.lstrip())
            while heads and heads[-1][0] >= ind:
                heads.pop()
            if x.endswith("{"):
                heads.append((ind, x))
        if any(ind < depth or _repeats.search(x) for ind, x in heads):
            continue
        if op:
            dropped.setdefault(i, []).append((at[1][1], t))
        else:
            todo.setdefault(i, []).extend((c, t) for _, c in at[1:])
    for i, l in todo.items():
        s = lines[i]
        for c, t in sorted(l, reverse=True):
            s = f"{s[:c]}std::move({t}){s[c + len(t):]}"
        lines[i] = s
    for i, l in dropped.items():
        lines[i] += f" drop({', '.join(t for _, t in sorted(l))});"
    return lines


def _given_away(s, c, t):
    """Whether what stands around the temporary t, at the column c of a line, can take its value."""
    e = c + len(t)
    if s.endswith(f" = {t};") and e == len(s) - 1:
        return re.fullmatch(r"\s*(?:V )?\w+", s[:c - 3]) is not None
    if s[c - 1] not in "( " or s[e] not in ",)":
        return False
    if s.startswith(("getattr(", "getitem("), c - 8):
        return s[c - 9:c - 8] in " (" and s[e] == ","
    depth = 0
    for k in range(c - 1, -1, -1):
        if s[k] in ")}]":
            depth += 1
        elif s[k] in "({[":
            if not depth:
                return s[k] == "(" and s[c - 2:c] in (", ", s[k - 1:k + 1]) and _takes.search(s[:k]) is not None
            depth -= 1
    return False


_made = re.compile(r"(\s*)(V|Meth) (t\d+) = ([^;]*);")
_moved = re.compile(r"\s*(\w+|\(\*\w+\)) = std::move\((t\d+)\);")
_asked = re.compile(r"\s*(?:if \(!?|bool t\d+ = !?|if \(!\()truth\((t\d+)\)(?:\) \{|;|\)\) break;)")
_plain = re.compile(r"std::move\(\w+(?:\.v)?\)|V::(?:Int|Flt|Bool|Nil)\([^()]*\)|\(\*\w+\)")
_eats = re.compile(r"\s*(?:V t\d+ = |Raw t\d+\{|return |HeldV t\d+\{)?(callv|callm|callmm|callk|callkm|callkmm|getattr|getitem|tuple_of|list_of|dict_of|fstring_of|unpack_into)\([^()\"]*\)\}?;")


_bound = re.compile(r'ck([gf]?)\((\(\*\w+\)|\w+), ("(?:[^"\\]|\\.)*")\)')
_steady = re.compile(r"\s*(?:\(void\)|V t|Raw t|HeldV t|HeldMeth t|\{ Raw t|setattr\(|setitem\(|unpack_into\(|return |if \()")


def bound_first(lines):
    """Outside of try, the names without a value have their errors at the end of the function: the way of all the other times goes straight on."""
    out, ends, trying = [], {}, []
    for s in lines:
        ind = len(s) - len(s.lstrip())
        if trying and ind == trying[-1] and s.lstrip().startswith("}"):
            trying.pop()
        if s.rstrip().endswith("try {"):
            trying.append(ind)
        if not trying and "ck" in s and _steady.match(s) and " ? " not in s and "&&" not in s and "||" not in s:
            def there(m):
                k = ends.setdefault((m[1], m[3]), f"u_{len(ends)}")
                out.append(f"{' ' * ind}if (!{m[2]}.set()) goto {k};")
                return m[2]
            s = _bound.sub(there, s)
            if re.fullmatch(r"\s*\(void\)(?:\w+|\(\*\w+\));", s):
                continue
        out.append(s)
    if ends:                                            # a jump may not pass over a variable that starts later
        k = next((i for i, s in enumerate(out) if not s.startswith(("    const V& ", "    const Cell& ", "    Cell v_", "    Locals<", "    new (&", "    V v_"))), len(out))
        out[k:] = ["    {", *out[k:], "    }"]
    for (kind, name), k in ends.items():
        out.append(f"    {k}: " + (f"unbound_free({name});" if kind == "f" else f"unbound({name}, {'false' if kind == 'g' else 'true'});"))
    return out


def dense(lines):
    """The same lines with less code around each temporary value, for libraries. There every place where the processor has to jump counts more than what it does:
    a program runs through a great many of their functions, a few times each.

    A value taken by the very next line, before anything can fail, needs nothing that destroys it (Raw); one that is taken later needs it only when there is an exception (HeldV)."""
    lines = list(lines)
    uses, out = {}, []
    mine = {v for s in lines if "Locals<" in s for v in re.findall(r"&(v_\w+) = ", s)}
    for s in lines:                                     # V t2 = std::move(t1); just after t1
        m = _moved.fullmatch(s.replace(" V t", " t", 1)) if " V t" in s else None
        if m and out and (d := _made.fullmatch(out[-1])) and d[3] == m[2] and d[2] == "V":
            out[-1] = f"{d[1]}V {m[1]} = {d[4]};"
        elif out and s.lstrip().startswith("return t") and (d := _made.fullmatch(out[-1])) and s.strip() == f"return {d[3]};":
            out[-1] = f"{d[1]}return {d[4]};"
        elif (m := re.fullmatch(r"(\s*)return (v_\w+);", s)) and m[2] in mine and not any("lo_([&]" in x for x in lines):
            out.append(f"{m[1]}return std::move({m[2]});")
        else:
            out.append(s)
    lines = out
    for i, s in enumerate(lines):
        for m in _temp.finditer(s):
            uses.setdefault(m[0], []).append(i)
    gone = set()
    for i, s in enumerate(lines):
        if not (d := _made.fullmatch(s)):
            continue
        if len(uses[d[3]]) == 1 and d[2] == "V":        # nearly always None
            lines[i] = f"{d[1]}HeldV {d[3]}{{{d[4]}}};"
        if len(uses[d[3]]) != 2:
            t = d[3]
            if d[2] == "V" and f"std::move({t})" in lines[uses[t][-1]] and not any("[&" in lines[j] or f"&{t}" in lines[j] for j in uses[t]):
                lines[i] = f"{d[1]}HeldV {t}{{{d[4]}}};"
                for j in {*uses[t][1:]}:
                    lines[j] = re.sub(rf"\b{t}\b", f"{t}.v", lines[j])
            continue
        t, x, j = d[3], d[4], uses[d[3]][1]
        s = lines[j]
        if j == i or "[&" in s or "[&" in x or '"' in x and "{" in x:
            continue
        if d[2] == "V" and j == i + 1 and (m := _moved.fullmatch(s)):
            lines[i] = f"{d[1]}{{ Raw {t}{{{x}}}; put({m[1]}, {t}.v); }}"
            gone.add(j)
        elif d[2] == "V" and j == i + 1 and _asked.fullmatch(s):
            lines[i] = f"{d[1]}Raw {t}{{{x}}};"
            lines[j] = s.replace(f"truth({t})", f"truth_of({t}.v)")
        elif f"std::move({t})" in s:
            lines[j] = s.replace(f"std::move({t})", f"std::move({t}.v)")
            raw = d[2] == "V" and j == i + 1 and _eats.fullmatch(_plain.sub("", s))
            lines[i] = f"{d[1]}{'Raw' if raw else 'HeldV' if d[2] == 'V' else 'HeldMeth'} {t}{{{x}}};"
    lines = [s for i, s in enumerate(lines) if i not in gone]
    return bound_first(lines)


def source_text(path):
    """A Python source, in the encoding that its first lines name."""
    with tokenize.open(path) as f:
        return f.read()


def climbs(tree):
    """How many folders up from its own file a module looks: 1 for Path(__file__).parent, 2 for dirname(dirname(__file__))."""
    most = 0
    for n in walk(tree):
        k, e = 0, n
        while not isinstance(e, ast.Name):
            if isinstance(e, ast.Attribute):
                k += e.attr == "parent"
                e = e.value
            elif isinstance(e, ast.Subscript) and isinstance(e.value, ast.Attribute) and e.value.attr == "parents" and isinstance(e.slice, ast.Constant) and isinstance(e.slice.value, int):
                k += e.slice.value + 1
                e = e.value.value
            elif isinstance(e, ast.Call):
                k += ast.unparse(e.func).split(".")[-1] == "dirname"
                k += sum(isinstance(a, ast.Constant) and a.value in ("..", "../") for a in e.args[1:])
                e = e.args[0] if e.args else e.func
            else:
                break
        if isinstance(e, ast.Name) and e.id == "__file__":
            most = max(most, k)
    return most


class Compiler:
    def __init__(self, main_path, search=None, packages=None):
        self.main_path = Path(main_path).resolve()
        given = [Path(p).resolve() for p in (search or [])]
        installed = [p for p in given if next(p.glob("*.dist-info"), None)]      # a folder where pip installs is one of packages, not of the user's modules
        self.search = [self.main_path.parent] + [p for p in given if p not in installed]
        self.external = [Path(p) for p in dict.fromkeys(
            [*installed, *(packages or ()), sysconfig.get_path("purelib"), sysconfig.get_path("platlib"), sysconfig.get_path("stdlib")]) if p]
        self.external[-1:-1] = self.pywin32 = [d for b in self.external if (d := b / "win32" / "lib").is_dir()]      # its .pth file adds this folder
        self.fetched = [Path(p) for p in packages or ()]
        self.modules, self.order = {}, []
        self.n = 0
        self.attr_stores = set()
        self.field_docs = False                    # does a program that has pydantic want the texts under the fields of its models?
        self.asks_locals = False                   # do the user's modules mention f_locals?
        self.empty_cells = False                   # does the program say `del cell.cell_contents`?
        self.consts, self.const_lines, self.name_ids, self.key_lists = {}, [], {}, {}
        self.protos, self.bodies, self.infos = [], [], []
        self.warnings = []
        self.loading = []
        self.asked = set()                                       # attributes and imported names in the program's own files
        self.mentioned = {"keys", "write"}                       # the runtime itself calls these: dict(x), print(file=x)
        self.prefixes, self.suffixes, self.waiting, self.dead = set(), set(), {}, set()
        self.dotted, self.undots = set(), False          # "websocket.connect", for a package that calls the method websocket_connect: name.replace(".", "_")
        self.table_words = set()                         # the constants of tables of names to load: they mention nothing
        self.padded = set()                              # packages that put _ before a name
        self.made_names = {}                       # package or module -> beginnings and ends of the names its getattr() calls put together
        self.binary, self.dists, self.named, self.sites = {}, {}, set(), set()
        self.c_words, self.c_named = set(), set()
        self.in_c, self.sourceless = {}, set()      # modules in C of the packages; packages whose C sources are not here
        self.failed, self.full_opt, self.eval_ann, self.char_names = {}, False, False, False
        self.origin = {}
        self.with_spec, self.importers, self.in_try, self.tried, self.entry_points = [], set(), False, None, set()
        self.absent, self.lacking, self.evaluating = {}, set(), set()
        self.waiting_for_user, self.user_words = {}, set()      # as `waiting`, but for words of the user's program only
        self.preload, self.resources, self.optional, self.listings = [], {}, set(), {}
        self.templates, self.written = [], {}                    # (name, text) of Jinja templates; modules made by the compiler: {name: source}

    def uid(self):
        self.n += 1
        return self.n

    def err(self, mod, node, msg):
        raise CompileError(f"{mod.path}:{getattr(node, 'lineno', '?')}: {msg}")

    # ---- module loading ----
    def find(self, name):
        rel = "orjson/orjson" if name == "meteorjson.meteorjson" else name.replace(".", "/")      # the same under another name
        for base in self.search + [PYLIB] + self.external:
            if base in self.external and name in NATIVE_MODULES or base == PYLIB and name in OTHER_SYSTEM or base in self.search and name in ALWAYS_FIRST:
                continue
            if base == PYLIB and name in PYWIN32 and not self.pywin32:
                continue
            if base == PYLIB and name in SPARE and any((b / (name + ".py")).is_file() for b in self.external):
                continue
            if base in self.external and self.compiled(base / name.split(".")[0]):
                return None
            if name == "multipart" and (base / "multipart.py").is_file():      # python-multipart's package of the same name gives way to it
                return base / "multipart.py", False
            for p, pkg in ((base / rel / "__init__.py", True), (base / (rel + ".py"), False)):
                if p.is_file() and self.same_case(base, p):
                    return p, pkg
        for base in self.search + self.external:                 # a folder without __init__.py: a namespace package
            d = base / rel
            if d.is_dir() and self.same_case(base, d) and next(d.rglob("*.py"), None):
                return d / "__init__.py", True
        return None

    def cmodule(self, name):
        """A module that a package has in C and that Viper can compile from the sources of that package, or None."""
        top = cmodules.package(name)
        if top not in cmodules.PACKAGES or name == top and self.find(top):
            return None
        if top not in self.in_c:
            self.in_c[top] = {}
            dist, oldest, describe = cmodules.PACKAGES[top]
            info = next((d for b in self.external if (b / top.replace(".", "/") / "__init__.py").is_file() or next(b.glob(top + ".*.pyd" if sys.platform == "win32" else top + ".*.so"), None) for d in b.glob("*.dist-info") if d.name.lower().startswith(dist + "-")), None)
            version = info and info.name[len(dist) + 1:-10]
            if version and int(version.split(".")[0]) >= oldest:
                folder = cmodules.folder_of(dist, version)
                if folder.is_dir():
                    try:
                        self.in_c[top] = describe(folder, version)
                    except cmodules.SourceError as e:
                        self.warnings.append(str(e))
                else:
                    self.sourceless.add((dist, version))
        return self.in_c[top].get(name)

    def native(self, name):
        return name in NATIVE_MODULES or self.cmodule(name) is not None

    def there(self, name):
        return name in self.modules or self.cmodule(name) is not None

    def closed(self, top):
        """Why a package that does nothing without its compiled half cannot be used, or None."""
        if top not in COMPILED:
            return None
        if top == "cryptography" and (base := next((b for b in self.external if (b / top / "__about__.py").is_file()), None)):
            v = re.search(r'^__version__ = "([^"]+)"', (base / top / "__about__.py").read_text(encoding="utf-8"), re.M)[1]
            return None if int(v.split(".")[0]) >= CRYPTOGRAPHY else f"Viper has its own version of the compiled half of 'cryptography' {CRYPTOGRAPHY} and later, and {v} is installed"
        if top == "OpenSSL" and self.find("cryptography"):
            return self.closed("cryptography")
        if top == "bcrypt" and self.bcrypt():
            return None
        if top == "pydantic_core" and (v := self.pydantic_core()):
            return None if v.startswith(PYDANTIC_CORE + ".") else f"Viper has its own version of the compiled half of 'pydantic_core' {PYDANTIC_CORE}, and {v} is installed"
        if top == "orjson" and self.orjson():
            return None
        if top == "tokenizers" and (v := self.version_of("tokenizers")):
            return None if v.startswith(TOKENIZERS + ".") else f"Viper has its own version of the compiled half of 'tokenizers' {TOKENIZERS}, and {v} is installed"
        return f"'{top}' is a compiled library ({COMPILED[top]})"

    def orjson(self):
        """The version of orjson, when it is one whose compiled half pylib/orjson stands for."""
        v = self.version_of("orjson")
        return v if v and v.startswith("3.") else None

    def version_of(self, name):
        """The version of a package that is installed, or None."""
        d = next((d for b in self.external for d in b.glob(f"{name}-*.dist-info") if (b / name / "__init__.py").is_file()), None)
        return d and d.name[len(name) + 1:-10]

    def bcrypt(self):
        """The version of bcrypt, when it is one whose compiled half pylib/bcrypt stands for."""
        v = self.version_of("bcrypt")
        return v if v and int(v.split(".")[0]) >= 4 else None

    def pydantic_core(self):
        """The version of pydantic_core that is installed, or None."""
        return self.version_of("pydantic_core")

    def compiled(self, folder):
        """Whether a package is mostly C (pandas, scipy): its Python part alone is of no use. A few C modules are usually only faster versions."""
        if folder not in self.binary:
            self.binary[folder] = folder.name not in cmodules.PACKAGES and "site-packages" in folder.parts and folder.is_dir() and sum(1 for p in folder.rglob("*") if p.suffix in (".pyd", ".so")) > 12
        return self.binary[folder]

    def same_case(self, base, path):
        """Windows and macOS also find timeout.py for the class Timeout: compare with the real names."""
        while path != base:
            if path.parent not in self.listings:
                self.listings[path.parent] = set(os.listdir(path.parent))
            if path.name not in self.listings[path.parent]:
                return False
            path = path.parent
        return True

    def external_module(self, mod):
        if (known := self.origin.get(mod.path)) is None:      # asked for every node
            known = self.origin[mod.path] = (any(mod.path.is_relative_to(b) for b in [PYLIB] + self.external),
                                             PYLIB in mod.path.parents or mod.path.is_relative_to(self.external[-1]) and "site-packages" not in mod.path.parts)
        return known[0]

    def is_stdlib(self, mod):
        self.external_module(mod)
        return self.origin[mod.path][1]

    def load(self, name, path=None, is_pkg=False):
        if name in self.modules:
            return self.modules[name]
        if path is None:
            path, is_pkg = self.find(name)
        self.loading.append(name)
        before, done = list(self.modules), len(self.order)
        try:
            src = self.written[name] if name in self.written else source_text(path) if path.is_file() or not is_pkg else ""
            vendored = re.fullmatch(r".+\.(?:_?vendor(?:ed)?|_?extern(?:als)?|packages)\.(.+)", name)      # dynaconf.vendor.click
            for old, new in PATCHES.get("six" if name.endswith(".six") else vendored[1] if vendored and name not in PATCHES else name, ()) if any(path.is_relative_to(b) for b in self.external) else ():
                src = src.replace(old, new) if isinstance(old, str) else old.sub(new if callable(new) else lambda m: new, src)
            src = REPLACED.get(name, src)
            if name == "niquests.packages" and not self.find("urllib3_future"):
                raise CompileError("niquests is supported with urllib3_future beside it")
            if name in ("Crypto.Util._raw_api", "Cryptodome.Util._raw_api"):
                src = (PYLIB / "_pycryptodome.py").read_text(encoding="utf-8")
            if name == "meteorjson.meteorjson":
                src = src.replace("orjson", "meteorjson")
            if name in ("orjson.orjson", "meteorjson.meteorjson", "jiter.jiter", "tokenizers.tokenizers", "uuid_utils._uuid_utils", "watchfiles._rust_notify"):
                src = src.replace('__version__ = "0"', f"__version__ = {self.version_of(name.split('.')[0])!r}")
            if name == "bcrypt._bcrypt":
                src = src.replace('__version_ex__ = "0"', f"__version_ex__ = {self.bcrypt()!r}")
            if name == "pydantic_core._pydantic_core":
                src = src.replace('__version__ = "2.50.5"', f"__version__ = {self.pydantic_core()!r}")
            if re.fullmatch(r"phonenumbers\.(geodata|carrierdata|tzdata)\.data\d+", name):
                src = re.sub(r"\bu\((?=['\"])", "(", src)      # u("text") is the text: a table of constants takes much less to compile
            if name == "re._parser" and not self.char_names:
                src = src.replace("import unicodedata", 'raise NotImplementedError("\\\\N{...} in a regular expression that the program makes while it runs is not supported by Viper")')
            if name == "io" and path.parent == PYLIB:
                src = src.replace("_layers_ = None\n", io_layers((self.external[-1] / "_pyio.py").read_text(encoding="utf-8")), 1)
            if path.parent == PYLIB and (m := re.search(r'^_cpython_ = """(.*?)"""\n', src, re.M | re.S)):
                src = src[:m.start()] + host_definitions((self.external[-1] / path.name).read_text(encoding="utf-8"), m[1].split(), HOST_EDITS.get(name, ())) + src[m.end():]
            if path.is_relative_to(PYLIB) and "_host_constants_ = " in src:
                src = re.sub(r"_host_constants_ = (None|'\w+'|\"\w+\")", lambda m: host_constants(name if m[1] == "None" else m[1][1:-1]), src, count=1)
            mod = Module(name, path, src, is_pkg)
            if name.startswith(("Crypto.", "Cryptodome.")):         # it asks for its C libraries by name
                self.c_named |= {x.value for x in walk(mod.tree) if isinstance(x, ast.Constant) and isinstance(x.value, str) and x.value.startswith(name.split(".")[0] + ".") and self.cmodule(x.value)}
            if src.count("\n") > 0x1FFFF:                # the line and the file share one number
                for n in walk(mod.tree):
                    if getattr(n, "lineno", 0) > 0x1FFFF:
                        n.lineno = 0x1FFFF
            if name != "importlib" and (parts := set(re.findall(r"\bimportlib\.(machinery|util|abc)\b", src))):      # Python has loaded them before the program starts
                for n in walk(mod.tree):
                    if isinstance(n, ast.Import) and any(a.name == "importlib" and not a.asname for a in n.names):
                        n.names += [ast.alias(f"importlib.{x}") for x in sorted(parts)]
            mod.tree = AsyncToDef().visit(mod.tree)
            if TypeParams.needed(mod.tree):
                mod.tree = TypeParams().module(mod.tree)
            if (not self.is_stdlib(mod) or name in ("_pyio", "unittest.mock")) and any("import" in x and k in x for k in C_HALVES for x in src.splitlines()):
                mod.tree = CHalves().visit(mod.tree)
            if not self.is_stdlib(mod):
                self.asked |= {n.attr for n in walk(mod.tree) if isinstance(n, ast.Attribute)} | {a.name for n in walk(mod.tree) if isinstance(n, ast.ImportFrom) for a in n.names}
                if not self.eval_ann and READS_ANNOTATIONS.search(src):
                    raise NeedAnnotations
                if not self.char_names and "\\N{" in src:
                    raise NeedNames
                future = any(isinstance(s, ast.ImportFrom) and s.module == "__future__" and any(a.name == "annotations" for a in s.names)
                             for s in mod.tree.body)
                mod.ann = 0 if not self.eval_ann else 1 if future else 2
            if ("namedtuple(" in src or "make_dataclass(" in src) and name not in ("collections", "dataclasses"):      # which module calls it is not known at run time
                for c in walk(mod.tree):
                    if isinstance(c, ast.Call) and ast.unparse(c.func).split(".")[-1] in ("namedtuple", "make_dataclass") and all(k.arg not in ("module", None) for k in c.keywords):
                        c.keywords.append(ast.keyword("module", ast.copy_location(ast.Name("__name__", ast.Load()), c)))
            if "six.moves" in src:
                mod.tree = SixMoves().visit(mod.tree)
            if self.external_module(mod):
                script = script_functions(mod.tree) - self.asked
                mod.tree.body = [n for n in mod.tree.body if not (isinstance(n, ast.FunctionDef) and n.name in script)] or [ast.Pass()]
                mod.tree = LibraryPrune().visit(mod.tree)
            self.modules[name] = mod
            self.load_imports(mod)
            self.expand_enums(mod)
            self.load_dynamic(mod, src)
            outer, self.n = self.n, 0       # analysing a module can load another one
            Analyzer(mod, self)
            mod.uids, self.n = self.n, outer
            self.order.append(mod)
        except CompileError as e:      # forget everything loaded on behalf of this module
            self.modules = {k: self.modules[k] for k in before}
            del self.order[done:]
            self.failed[name] = str(e)
            raise
        finally:
            self.loading.pop()
        return mod

    def expand_enums(self, mod):
        """Spell out `IntEnum._convert_(...)`, which turns a module's constants into enum members at run time."""
        body = []
        for st in mod.tree.body:
            call = st.value if isinstance(st, ast.Expr) and isinstance(st.value, ast.Call) else None
            if call is None or not isinstance(call.func, ast.Attribute) or call.func.attr != "_convert_":
                body.append(st)
                continue
            source = next((k.value.id for k in call.keywords if k.arg == "source"), None)
            if source:
                names = set(self.modules[source].scope.bound)
            else:
                names = {x for s in mod.tree.body if isinstance(s, ast.ImportFrom) and s.names[0].name == "*"
                         for x in self.star_names(mod, s)}
            test = call.args[2]
            prefixes = tuple(c.args[0].value for c in walk(test) if isinstance(c, ast.Call) and c.args
                             and getattr(c.func, "attr", "") == "startswith")
            excluded = {c.comparators[0].value for c in walk(test) if isinstance(c, ast.Compare)}
            upper = "isupper" in ast.unparse(test)
            names = sorted(x for x in names if x.startswith(prefixes) and x not in excluded and (x.isupper() or not upper))
            cls, src = call.args[0].value, f"{source}." if source else ""
            pairs = ", ".join(f"({x!r}, {src}{x})" for x in names)
            code = f"{cls} = {ast.unparse(call.func.value)}({cls!r}, sorted([{pairs}], key=lambda t: (t[1], t[0])))\n"
            for new in ast.parse(code + "\n".join(f"{x} = {cls}.{x}" for x in names)).body:
                for x in walk(new):
                    if hasattr(x, "lineno"):
                        x.lineno = x.end_lineno = st.lineno
                body.append(new)
        mod.tree.body = body

    def load_dynamic(self, mod, src):
        """Modules and data files that `mod` can only reach at run time."""
        def attempt(name):
            try:
                self.require(name)
                return True
            except CompileError:
                return False
        if "__spec__" in src and not self.is_stdlib(mod) and mod.path != self.main_path and re.search(r"(?<![.\w\"'])__spec__\b", src) and attempt("importlib.util"):
            self.with_spec.append(mod)
            self.mention("find_spec")
        if "__spec__" in src and not self.is_stdlib(mod) and re.search(r"\.__spec__\b|[\"']__spec__[\"']", src) and attempt("importlib.util"):
            self.mention("find_spec")
        calls = {"import_module"} if "import_module(" in src and mod.path.parent != PYLIB / "importlib" else set()
        if "__import__(" in src and not self.is_stdlib(mod):
            calls.add("__import__")
        if calls:
            for st in [x for s in mod.tree.body for x in (s.body if isinstance(s, ast.ClassDef) else [s])]:
                if any(isinstance(c, ast.Call) and ast.unparse(c.func).split(".")[-1] in calls for c in walk(st)):
                    for c in walk(st):
                        if isinstance(c, ast.Constant) and isinstance(c.value, str) and c.value != mod.name \
                                and all(p.isidentifier() for p in c.value.split(".")) and self.find(c.value):
                            attempt(c.value)
        stdlib = self.is_stdlib(mod)
        if "find_spec(" in src and not self.external_module(mod):      # find_spec("pkg.module"), in the program itself
            for c in walk(mod.tree):
                if isinstance(c, ast.Call) and c.args and isinstance(x := c.args[0], ast.Constant) and isinstance(x.value, str) and re.search(r"(?i)find|spec|lazy", ast.unparse(c.func)) \
                        and x.value != mod.name and all(p.isidentifier() for p in x.value.split(".")) and self.find(x.value):
                    attempt(x.value)
        if mod.name == "numpy" and stdlib:
            self.wait(mod, "np.testing", "numpy.testing")          # numpy.testing after a plain "import numpy"
        if not stdlib and "exec(" in src:               # rl_exec("from reportlab.rl_settings import *", ...): a function of theirs over exec()
            for c in walk(mod.tree):
                if isinstance(c, ast.Call) and c.args and isinstance(x := c.args[0], ast.Constant) and isinstance(x.value, str) and re.search(r"\wexec$", ast.unparse(c.func)) \
                        and (m := re.fullmatch(r"(?:from|import) ([\w.]+)( import [\w, *]+)?", x.value)) and self.find(m[1]):
                    attempt(m[1])
        if not stdlib:
            self.wait_dynamic(mod, src)
        if ("importlib.resources" in src or "importlib_resources" in src or re.search(r"\bfrom importlib import .*\bresources\b", src) or "get_data(" in src or "__file__" in src or "getsourcefile(" in src or re.search(r"\b(?:template|static)_folder=", src)) and mod.package and not stdlib and self.external_module(mod):
            top = mod.path.parent
            if "resources" in src and self.reads_for_others(mod):
                top = top.parents[mod.package.count(".") - 1] if "." in mod.package else top
            files = sorted(top.rglob("*"))
            if "__file__" in src and top == mod.path.parent:       # Path(__file__).parent.parent / "data.txt": what stands there, and the folders that the module names
                strings = {c.value for c in walk(mod.tree) if isinstance(c, ast.Constant) and isinstance(c.value, str)}
                for up in list(top.parents)[:max(0, min(climbs(mod.tree) - 1, mod.package.count(".")))]:      # never above the package
                    if not (up / "__init__.py").is_file() or not any(up != b and up.is_relative_to(b) for b in self.external):
                        break
                    files += [f for f in sorted(up.iterdir()) for f in (sorted(f.rglob("*")) if f.is_dir() and f.name in strings else [f])]
                    top = up
            for f in files:
                if f.is_file() and f.suffix not in (".py", ".pyc", ".pyi", ".pyd", ".so", ".typed", ".po") and not any(x[0] == "." or x == "__pycache__" or x[-1] == "~" for x in f.relative_to(top).parts):
                    self.resources[f"{'/'.join(mod.package.split('.')[:mod.package.count('.') + 1 - len(mod.path.parent.relative_to(top).parts)])}/{f.relative_to(top).as_posix()}"] = f
                    self.template_words(f)
        for name in re.findall(r"""\bfiles\(\s*["']([\w.]+)["']""", src) if not stdlib and "resources" in src else ():      # files("package"), from a module in a folder of it
            if self.external_module(mod) and name.split(".")[0] == mod.name.split(".")[0] and name != mod.package and (found := self.find(name)) and found[1]:
                top = found[0].parent
                for f in sorted(top.rglob("*")):
                    if f.is_file() and f.suffix not in (".py", ".pyc", ".pyi", ".pyd", ".so", ".typed", ".po") and not any(x[0] == "." or x == "__pycache__" or x[-1] == "~" for x in f.relative_to(top).parts):
                        self.resources.setdefault(f"{name.replace('.', '/')}/{f.relative_to(top).as_posix()}", f)
        if not self.external_module(mod) and re.search(r"^\s*(?:from|import)\s+(?:flask|django|jinja2)\b", src, re.M):
            self.site_files(mod, embed=not re.search(r"^\s*(?:from|import)\s+jinja2\b", src, re.M))
        if mod.name == "zoneinfo._common" and importlib.util.find_spec("tzdata"):      # the time zones, as `pip install tzdata` brought them
            top = Path(importlib.util.find_spec("tzdata").origin).parent
            for f in [top / "zones", *(top / "zoneinfo").rglob("*")]:
                if f.is_file() and "." not in f.name and f.name != "leapseconds":
                    self.resources[f"tzdata/{f.relative_to(top).as_posix()}"] = f
        words = [c.value for c in walk(mod.tree) if isinstance(c, ast.Constant) and isinstance(c.value, str) and len(c.value) < 20]
        for c in walk(mod.tree):               # "utf-7 big5".split()
            if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute) and c.func.attr == "split" and isinstance(c.func.value, ast.Constant) and isinstance(c.func.value.value, str):
                words += c.func.value.value.replace(",", " ").split()
        words = {x.lower().replace("-", "").replace("_", "") for x in words}
        for codec in {"idna", "punycode"} & words:
            if mod.name not in ("encodings", "encodings.aliases", "encodings." + codec):
                attempt("encodings." + codec)
                self.mention("getregentry")
        if not stdlib and "codecs" in src:              # codecs.encode(data, "base64")
            for word in TRANSFORMS.keys() & words:
                attempt("encodings." + TRANSFORMS[word])
                self.mention("getregentry")
        if not stdlib and "_codecs" not in self.preload and words & {"utf7", "mbcs", "oem"} and attempt("_codecs"):
            self.preload.append("_codecs")
        if not stdlib and re.search(r"\bbuiltins\b", src):          # builtins.anext
            for word in ("ExceptionGroup", "anext"):
                if GROUPS[word] not in self.preload and word in src and attempt(GROUPS[word]):
                    self.preload.append(GROUPS[word])
        if not stdlib and "_pyexec" not in self.preload and re.search(r"\b(SourceFileLoader|spec_from_file_location)\b", src) and attempt("_pyexec"):      # they run files
            self.preload.append("_pyexec")
        if not stdlib and "_cjkcodecs" not in self.preload and words & cjk_names() and attempt("_cjkcodecs"):
            self.preload.append("_cjkcodecs")
        if not stdlib and "_iso2022" not in self.preload and words & ISO2022 and attempt("_iso2022"):
            self.preload.append("_iso2022")

    def jinja_templates(self):
        """The templates known now, compiled: see templates.py. Jinja itself runs here, so not if it was just downloaded."""
        found = self.find("jinja2") if "jinja2.environment" in self.modules and "_pyexec" in self.modules else None
        if not found or not any(found[0].is_relative_to(b) for b in self.external) or any(found[0].is_relative_to(p) for p in self.fetched):
            return
        own, options = [m for m in self.order if not self.external_module(m)], []
        for m in own:
            options += templates.options_in(m.tree)
        texts = [(name, f.read_text("utf-8", "replace")) for name, f in self.templates] + [x for m in own for x in templates.strings_in(m.tree)]
        src = templates.module(found[0].parent.parent, options, texts) if texts else None
        if src:
            self.written["_jinja_ready"] = src
            self.load("_jinja_ready", PYLIB / "_jinja_ready.py")
            self.preload.append("_jinja_ready")
            self.load_reachable()

    def template_words(self, path):
        """What a template uses can be used."""
        if path.suffix in (".html", ".htm", ".txt", ".xml", ".jinja", ".jinja2", ".j2", ".tmpl", ".svg", ".js"):
            for part in re.findall(r"\{\{.*?\}\}|\{%.*?%\}", path.read_text("utf-8", "replace"), re.S):
                for word in re.findall(r"[A-Za-z_]\w*", part):
                    self.mention(word)

    @staticmethod
    def reads_for_others(mod):
        """Whether the module reads the data of the package that it is told: def load(name, package): resources.read_text(package, name)."""
        for f in walk(mod.tree):
            if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
                params = {a.arg for a in [*f.args.posonlyargs, *f.args.args, *f.args.kwonlyargs]}
                if any(isinstance(c, ast.Call) and c.args and isinstance(c.args[0], ast.Name) and c.args[0].id in params and ast.unparse(c.func).split(".")[-1] in ("read_text", "read_binary", "open_text", "open_binary", "files", "path")
                       and (isinstance(c.func, ast.Name) or "resources" in ast.unparse(c.func)) for c in walk(f)):
                    return True
        return False

    def site_files(self, mod, embed=True):
        """The templates and the static files of a site, next to the modules of the user that make it."""
        top = mod.path.parent
        found = [f for d in ("templates", "jinja2", "static", "locale", "fixtures") for f in sorted((top / d).rglob("*")) if f.is_file()]
        if top in self.sites or not found:
            return
        self.sites.add(top)
        self.templates += [(f.relative_to(top / f.relative_to(top).parts[0]).as_posix(), f) for f in found if f.relative_to(top).parts[0] in ("templates", "jinja2") and f.suffix in templates.SUFFIXES]
        files = [f for f in found if not is_private(f.relative_to(top)) and f.resolve().is_relative_to(top.resolve())]
        names = lambda fs: ", ".join(f.relative_to(top).as_posix() for f in fs[:20]) + (f" and {len(fs) - 20} more" if len(fs) > 20 else "")
        if len(files) < len(found) and embed:
            self.warnings.append(f"{top}: not embedded because they look private: {names([f for f in found if f not in set(files)])}")
        for f in files:
            self.template_words(f)
        if embed and sum(f.stat().st_size for f in files) > 50_000_000:
            self.warnings.append(f"{top}: more than 50 MB of templates and static files: they are not embedded, ship them next to the program")
        elif embed and files:
            self.warnings.append(f"{top}: anyone who has the program can read these embedded files: {names(files)}")
            for f in files:
                self.resources["/".join([*(mod.package.split(".") if mod.package else ()), f.relative_to(top).as_posix()])] = f

    def distributions(self):
        """(name, .dist-info folder, top-level modules) of the packages that are part of the program."""
        used, found = frozenset(n.split(".")[0] for n in self.modules), []
        if used in self.dists:
            return self.dists[used]
        for base in self.search + self.external:
            for d in sorted(base.glob("*.dist-info")):
                meta, record = d / "METADATA", d / "RECORD"
                if not meta.is_file():
                    continue
                files = [f[0] for f in csv.reader(record.read_text("utf-8").splitlines()) if f] if record.is_file() else []
                tops = {f.split("/")[0].removesuffix(".py") for f in files if f.endswith(".py") and not f.startswith("..")}
                name = re.sub(r"[-_.]+", "-", re.search(r"^Name:\s*(\S+)", meta.read_text("utf-8", "replace"), re.M | re.I).group(1)).lower()
                if tops & used and name not in [x[0] for x in found]:
                    found.append((name, d, tops))
        self.dists[used] = found
        return found

    def package_metadata(self):
        """Embeds the metadata of those packages, for importlib.metadata."""
        for name, d, tops in self.distributions():
            self.resources[f"dist-info/{name}/METADATA"] = d / "METADATA"
            self.resources[f"dist-info/{name}/tops"] = "\n".join(sorted(tops)).encode()
            if (d / "entry_points.txt").is_file():
                self.resources[f"dist-info/{name}/entry_points.txt"] = d / "entry_points.txt"
        self.resources["dist-info/INDEX"] = "\n".join(x[0] for x in self.distributions()).encode()

    @staticmethod
    def wants_others(path, leaf):
        """Whether a module is about a package that is not the one it is in."""
        tops = re.findall(r"^(?:from|import) (\w+)", path.read_text("utf-8", "replace"), re.M)
        return any(t == leaf.strip("_") and t not in sys.stdlib_module_names for t in tops)

    def wait(self, mod, word, name, table=None):
        """Loads the module `name` once `word` is mentioned."""
        node = ast.Import([ast.alias(name)], lineno=1, col_offset=0, end_lineno=1, end_col_offset=0)
        (self.waiting if table is None else table).setdefault(word, []).append((mod, ast.If(ast.Constant(True), [node], [], lineno=1, col_offset=0)))

    def faker_locales(self, mod):
        """The providers of faker, each in the language that it has when nothing is said; the others are for programs that name them."""
        top = self.find("faker.providers")[0].parent
        for provider in sorted(f for f in top.iterdir() if (f / "__init__.py").is_file()):
            name = f"faker.providers.{provider.name}"
            self.wait(mod, "import", name)
            own = re.search(r'^default_locale = "(\w+)"', (provider / "__init__.py").read_text(encoding="utf-8"), re.M)
            for f in provider.iterdir():
                if (f / "__init__.py").is_file():
                    if f.name in ("en_US", own and own[1]):
                        self.wait(mod, "import", f"{name}.{f.name}")
                    for word in {f.name, f.name.replace("_", "-"), f.name.partition("_")[0]}:
                        if locale.normalize(word.replace("-", "_")).split(".")[0] == f.name:
                            self.wait(mod, word, f"{name}.{f.name}", self.waiting_for_user)

    def tops(self, mod):
        """The packages that a module imports from."""
        if not hasattr(mod, "tops"):
            mod.tops = {x.split(".")[0] for n in walk(mod.tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for x in ([a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""])}
        return mod.tops

    def named_module(self, mod, text):
        """A string with the name of a module, or of something in it, for a package that imports by name: "django.middleware.common.CommonMiddleware".

        The words waited for are "import" and "import <package>": `wait_dynamic` mentions them for the packages that do so.
        """
        text = text.replace(":", ".", 1)                # "uvicorn.loops.auto:auto_loop_setup"
        if text in self.named or not re.fullmatch(r"[A-Za-z_]\w*(\.[A-Za-z_]\w*)+", text):
            return
        parts, own = text.split("."), not self.external_module(mod)
        if parts[0] in sys.stdlib_module_names or not own and (self.is_stdlib(mod) or parts[0] != mod.name.split(".")[0] and parts[0] not in self.tops(mod)):
            return
        word, k = "import" if own else "import " + parts[0], len(parts)
        while k and not self.find(".".join(parts[:k])):
            k -= 1
        name = ".".join(parts[:k])
        if name == mod.name and k < len(parts):         # "pyramid.tweens.excview" in pyramid.tweens
            self.named.add(text)
            self.waiting.setdefault(word, []).append((mod, ast.Tuple([ast.Name(x) for x in parts[k:]])))
        if not k or name == mod.name:
            return
        self.named.add(text)
        self.wait(mod, word, name)
        self.waiting[word].append((mod, ast.Tuple([ast.Name(x) for x in parts[k:]])))
        path, is_pkg = self.find(name)
        if is_pkg and k == len(parts):                  # import_module("%s.base" % name)
            for f in path.parent.glob("*.py"):
                if f.stem != "__init__":
                    self.wait(mod, "import ." + f.stem, f"{name}.{f.stem}")

    def django_app(self, mod, name):
        """What Django looks for by itself in an application."""
        while name and not self.find(name):
            name = name.rpartition(".")[0]
        if name and not self.find(name)[1]:             # "shop.apps.ShopConfig"
            name = name.rpartition(".")[0]
        if not name or ("app", name) in self.named:
            return
        self.named.add(("app", name))
        self.wait(mod, "import", name)                  # it may hold only templates
        top = self.find(name)[0].parent
        for f in sorted(top.rglob("*")):
            if any(top.is_relative_to(b) for b in self.external) and f.is_file() and f.suffix not in (".py", ".pyc", ".pyi", ".po") and not any(x[0] == "." or x == "__pycache__" or x[-1] == "~" for x in f.relative_to(top).parts):
                self.resources[f"{name.replace('.', '/')}/{f.relative_to(top).as_posix()}"] = f
                self.template_words(f)
            if f.suffix != ".py":
                continue
            parts = f.relative_to(top).with_suffix("").parts
            if parts[-1] == "__init__":
                parts = parts[:-1]
            if not parts or name != "django.templatetags" and parts[0] not in ("locale",) * (name == "django.conf") + ("apps", "models", "admin", "templatetags", "migrations", "management"):
                continue
            word = "autodiscover" if parts[0] == "admin" else parts[-1] if name.startswith("django.") and parts[0] in ("management", "migrations") else "import"
            if parts[0] == "management" and len(parts) == 3:        # call_command("migrate")
                self.wait(mod, parts[-1], ".".join((name, *parts)), self.waiting_for_user)
            self.wait(mod, "execute_from_command_line" if parts[0] == "management" else "migrate" if word != "import" and parts[0] == "migrations" else word, ".".join((name, *parts)))

    def wait_dynamic(self, mod, src):
        """Modules imported by a name made at run time: loaded once the part of the name that varies, or the key of the table, is mentioned."""
        def wait(word, name, table=None):
            self.wait(mod, word, name, table)
        if mod.name == "babel.localedata":              # its data are pickles with objects of these
            self.load_import(mod, ast.copy_location(ast.Import([ast.alias(f"babel.{x}") for x in ("numbers", "dates", "plural")]), mod.tree.body[0]), True)
            self.mentioned |= {"NumberPattern", "DateTimePattern", "PluralRule", "Alias"}
        if mod.name == "faker.config":
            self.faker_locales(mod)
        if mod.name == "holidays.registry":             # {"italy": ("Italy", "IT", "ITA")}: the countries that the program names
            for d in [c for c in walk(mod.tree) if isinstance(c, ast.Dict)]:
                for k, v in zip(d.keys, d.values):
                    for folder in ("countries", "financial"):
                        if isinstance(v, ast.Tuple) and self.find(f"holidays.{folder}.{k.value}"):
                            for word in [x.value for x in v.elts] + [k.value]:
                                self.wait(mod, word, f"holidays.{folder}.{k.value}", self.waiting_for_user)
        self.field_docs |= "use_attribute_docstrings" in src and mod.name.split(".")[0] != "pydantic"
        if "import_module(" in src or "__import__(" in src or "import_string(" in src:
            self.mentioned.update(("import", "import " + mod.name.split(".")[0]))
            self.mentioned.update("import ." + x for x in re.findall(r"""import_module\(\s*f?["'](?:%s|\{\w+\})\.(\w+)["']""", src))
            tails = {}                               # import_module(f"pkg.{name}.module")
            inner = {}                               # __import__(f"pkg.{name}", ..., ["module"])
            numbered, listed = set(), set()          # listed: names in lists of the package, imported one after the other
            heads = {c.value for c in walk(mod.tree) if isinstance(c, ast.Constant) and isinstance(c.value, str) and re.fullmatch(r"[\w.]*\w\.", c.value)
                     and c.value.split(".")[0] in ("", mod.name.split(".")[0])}
            for c in walk(mod.tree):                # import_module("pkg.readers." + name), import_module(f"pkg._{name}")
                if isinstance(c, ast.Call) and c.args and ast.unparse(c.func).split(".")[-1] in ("import_module", "__import__"):
                    arg = c.args[0]
                    if isinstance(arg, ast.Name):       # path = f"._{name}"; import_module(path)
                        arg = next((s.value for s in walk(mod.tree) if isinstance(s, (ast.Assign, ast.AnnAssign)) and isinstance(s.value, (ast.JoinedStr, ast.BinOp)) and isinstance(x := s.targets[0] if isinstance(s, ast.Assign) else s.target, ast.Name) and x.id == arg.id), arg)
                    if isinstance(arg, (ast.Name, ast.Attribute, ast.Subscript)) and not self.is_stdlib(mod):
                        self.importers.add(mod.name.split(".")[0])
                    head = arg.left if isinstance(arg, ast.BinOp) and isinstance(arg.op, (ast.Add, ast.Mod)) else arg.values[0] if isinstance(arg, ast.JoinedStr) and arg.values else None
                    own = ast.unparse(head.value) if isinstance(head, ast.FormattedValue) else ""
                    own = next((ast.unparse(s.value) for s in walk(mod.tree) if isinstance(s, ast.Assign) and own and ast.unparse(s.targets[0]) == own), own)      # parent = __name__.rpartition(".")[0]
                    if own and own in ("__spec__.parent", "__package__", "__name__.rpartition('.')[0]", "__name__" if mod.is_pkg else "") \
                            and len(arg.values) > 1 and isinstance(arg.values[1], ast.Constant) and arg.values[1].value.startswith("."):
                        heads.add(arg.values[1].value)          # __import__(f"{__spec__.parent}.{plugin}")
                        lists = [t for t in (mod.tree, getattr(self.modules.get(mod.package), "tree", None)) if t]
                        listed |= {e.value for t in lists for x in walk(t) if isinstance(x, (ast.List, ast.Tuple)) for e in x.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)}
                    level = next((k.value for k in c.keywords if k.arg == "level"), c.args[4] if len(c.args) > 4 else None)
                    if isinstance(level, ast.Constant) and isinstance(level.value, int) and level.value > 0 and isinstance(head, ast.Constant) and isinstance(head.value, str) and "." not in head.value:
                        heads.add("." * level.value + head.value.split("%")[0])     # __import__("region_%s" % code, level=1): all of them
                        numbered.add("." * level.value + head.value.split("%")[0])
                    if isinstance(head, ast.Constant) and isinstance(head.value, str) and head.value.startswith(".") and len(c.args) > 1:      # import_module(f".protocols.http{n}", f"{top}.contrib")
                        base = c.args[1]
                        base = base.value if isinstance(base, ast.Constant) else mod.name.split(".")[0] + base.values[1].value if isinstance(base, ast.JoinedStr) and len(base.values) == 2 and isinstance(base.values[1], ast.Constant) else ""
                        if isinstance(base, str) and re.fullmatch(r"\w+(\.\w+)+", base) and base.split(".")[0] == mod.name.split(".")[0] and base != mod.package:
                            heads.add(base + head.value)
                            numbered |= {base + head.value} if head.value[-1] not in "._" else set()
                    if isinstance(head, ast.Constant) and isinstance(head.value, str) and "." in head.value:
                        heads.add(head.value.split("%")[0])
                        given = next((k.value for k in c.keywords if k.arg == "fromlist"), c.args[3] if len(c.args) > 3 else None)
                        if isinstance(given, (ast.List, ast.Tuple)):
                            inner[head.value.split("%")[0]] = [e.value for e in given.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
                        if isinstance(arg, ast.JoinedStr) and len(arg.values) == 3 and isinstance(arg.values[2], ast.Constant) and re.fullmatch(r"(\.\w+)+", arg.values[2].value):
                            tails[head.value] = arg.values[2].value
                        if re.fullmatch(r"[^%]*%0?\d*[dxX]", head.value):
                            numbered.add(head.value.split("%")[0])
            for head in sorted(heads):
                pkg, _, start = head.rpartition(".")
                pkg = pkg if not head.startswith(".") else (mod.package + "." + pkg.lstrip(".")).rstrip(".")
                path = self.find(pkg) if pkg else None
                if path and path[1]:
                    for f in sorted(path[0].parent.iterdir()):
                        leaf = f.stem if f.suffix == ".py" else f.name if (f / "__init__.py").is_file() else ""
                        if leaf.startswith(start) and leaf.replace("-", "_").isidentifier() and leaf != "__init__":      # also zh-Hans.py
                            # a plugin for another package (anyio._backends._trio) is there for programs that name it
                            if "_" in src and "snake" in src:       # import_module(f"._{camel_to_snake(name)}")
                                wait("".join(x.capitalize() for x in leaf[len(start):].split("_")), f"{pkg}.{leaf}")
                            for x in inner.get(head, ()):
                                if self.find(f"{pkg}.{leaf}.{x}"):
                                    wait(leaf[len(start):], f"{pkg}.{leaf}.{x}")
                            more = tails.get(head, "")
                            wait("import" if head in numbered or leaf in listed or leaf[len(start):].isdigit() else leaf[len(start):], f"{pkg}.{leaf}" + (more if more and self.find(f"{pkg}.{leaf}{more}") else ""), self.waiting_for_user if self.wants_others(f if f.suffix == ".py" else f / "__init__.py", leaf) else self.waiting)
        for c in walk(mod.tree):                    # @preload_module("pkg.module")
            for d in getattr(c, "decorator_list", ()):
                for x in d.args if isinstance(d, ast.Call) else ():
                    if isinstance(x, ast.Constant) and isinstance(x.value, str) and re.fullmatch(r"\w+(\.\w+)+", x.value) \
                            and x.value.split(".")[0] == mod.name.split(".")[0] and self.find(x.value):
                        wait(x.value.split(".")[0], x.value)
        lazy = mod.is_pkg and any(isinstance(n, ast.FunctionDef) and n.name == "__getattr__" for s in mod.tree.body for n in (s.body if isinstance(s, ast.If) else [s]))      # if not TYPE_CHECKING:
        for d in [c for c in walk(mod.tree) if isinstance(c, ast.Dict)]:      # {"Name": "pkg.module"}, {"Name": ("pkg.module", label, aliases)}
            for k, v in zip(d.keys, d.values):
                first = v.elts[0] if isinstance(v, (ast.Tuple, ast.List)) and v.elts else v
                if first is not v and len(v.elts) == 2 and ast.unparse(first) in ("__spec__.parent", "__package__", "__name__"):      # {"Name": (__spec__.parent, ".module")}
                    first = v.elts[1]
                    if isinstance(k, ast.Constant) and isinstance(k.value, str) and isinstance(first, ast.Constant) and first.value == "__module__":
                        first = ast.Constant("." + k.value)
                if not (isinstance(k, ast.Constant) and isinstance(k.value, str) and isinstance(first, ast.Constant) and isinstance(first.value, str)):
                    continue
                name = first.value
                if lazy and first is v and name[:1] != ".":      # {"Name": "module"}, next to the package's own __getattr__
                    name = "." + (k.value if name == "__module__" else name)
                if "." not in name or not all(x.isidentifier() for x in name.lstrip(".").split(".")):
                    continue
                name = f"{mod.package}{name}" if name.startswith(".") else name
                if name != mod.name and name.split(".")[0] == mod.name.split(".")[0] and self.find(name):
                    wait(k.value, name)
                    if first is not v:                  # looked up by another name too: get_lexer_by_name("python")
                        for c in walk(v):
                            if isinstance(c, ast.Constant) and isinstance(c.value, str) and c.value != first.value:
                                wait(c.value, name, self.waiting_for_user)

    def lazy_tables(self, mod):
        """load_lazily(globals(), {"module": ("Name", "Other")}) in a package: a module is loaded once one of its names is mentioned elsewhere."""
        for c in walk(mod.tree) if mod.is_pkg and self.external_module(mod) else ():
            if isinstance(c, ast.Call) and len(c.args) > 1 and isinstance(c.args[1], ast.Dict) and ast.unparse(c.args[0]) == "globals()":
                for k, v in zip(c.args[1].keys, c.args[1].values):
                    if isinstance(k, ast.Constant) and isinstance(k.value, str) and isinstance(v, (ast.Tuple, ast.List)) and self.find(f"{mod.name}.{k.value}"):
                        for word in [k.value] + [x.value for x in v.elts if isinstance(x, ast.Constant)]:
                            self.wait(mod, word, f"{mod.name}.{k.value}", *([self.waiting_for_user] if len(word) < 4 else []))
                            self.table_words |= {id(x) for x in (k, *v.elts)}
            elif isinstance(c, ast.Call) and len(c.args) > 1 and ast.unparse(c.args[0]) == "__name__":        # relative_import(__name__, [".module"], [".module.Name"])
                for x in [x.value for v in c.args[1:] if isinstance(v, (ast.Tuple, ast.List)) for x in v.elts if isinstance(x, ast.Constant) and isinstance(x.value, str)]:
                    if re.fullmatch(r"(\.\w+)+", x):
                        name = mod.name + x if self.find(mod.name + x) else mod.name + x.rpartition(".")[0]
                        if name != mod.name and self.find(name):
                            self.wait(mod, x.rpartition(".")[2], name)

    def load_imports(self, mod):
        """Load every module reachable from `mod`; missing ones are fatal unless guarded by try.

        Functions of library modules are looked at only once their name is mentioned by code
        that can run (see `load_reachable`); until then their imports are not loaded, and in
        the end those never mentioned are left out of the generated program.
        """
        self.lazy_tables(mod)
        self.scan(mod, mod.tree.body, False, self.external_module(mod) and mod.name != "_pyexec")       # its methods are found by the kind of node

    def written_builtin(self, mod, name):
        """A builtin that is a function of pylib."""
        if name in GROUPS and mod.name != GROUPS[name]:
            if any(getattr(s, "name", None) == name or isinstance(s, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in s.targets)
                   for s in mod.tree.body):                # re.compile is not compile
                return
            self.require(GROUPS[name])
            if GROUPS[name] == "_pyexec" and mod.name not in self.evaluating:      # the text may name anything the module does
                self.evaluating.add(mod.name)
                docs = {id(x.value) for x in walk(mod.tree) if isinstance(x, ast.Expr)}
                for c in walk(mod.tree):
                    if isinstance(c, ast.Constant) and isinstance(c.value, str) and id(c) not in docs:
                        for word in re.findall(r"[^\W\d]\w*", c.value):
                            self.mention(word)
                        if "import " in c.value:
                            try:
                                inner = ast.parse(c.value)
                            except (SyntaxError, ValueError):
                                continue
                            self.scan(mod, [x for x in walk(inner) if isinstance(x, (ast.Import, ast.ImportFrom)) and not getattr(x, "level", 0)], True, False)

    def takes_builtin(self, mod, name):
        """Whether the module has getattr(builtins, name). The one of six has its own functions for that."""
        return not self.is_stdlib(mod) and mod.name.split(".")[-1] != "six" and any(isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == "getattr" and len(c.args) > 1 and isinstance(c.args[1], ast.Constant)
                                                                                     and c.args[1].value == name and ast.unparse(c.args[0]).split(".")[-1] in ("builtins", "__builtins__", "__builtin__") for c in walk(mod.tree))

    def scan(self, mod, nodes, guarded, lazy):
        for n in nodes:
            if isinstance(n, ast.Name):
                self.mention(n.id)
                self.written_builtin(mod, n.id)
            elif isinstance(n, ast.Attribute):
                self.mention(n.attr)
                if not self.external_module(mod):
                    self.user_words.add(n.attr)
                if n.attr == "testing" and isinstance(n.value, ast.Name) and n.value.id in ("np", "numpy"):
                    self.mentioned.add("np.testing")
                if n.attr in ("eval", "exec") and isinstance(n.value, ast.Name) and n.value.id == "builtins":
                    self.written_builtin(mod, n.attr)
            elif isinstance(n, ast.Constant) and isinstance(n.value, str):
                self.named_module(mod, n.value)
                if n.value in ("eval", "exec", "compile") and self.takes_builtin(mod, n.value) and GROUPS[n.value] not in self.preload:
                    self.written_builtin(mod, n.value)
                    self.preload.append(GROUPS[n.value])
                if "." in n.value and re.fullmatch(r"[a-z]\w*(\.[a-z]\w*)+", n.value):
                    self.dotted.add(n.value.replace(".", "_"))
                if not self.external_module(mod):
                    self.user_words.add(n.value)
                    for x in re.findall(r"\b([a-z]\w*)(?:\+([a-z]\w*))?://", n.value):      # "sqlite+aiosqlite:///file.db"
                        self.mentioned.update(filter(None, x))
                if n.value.isidentifier() and id(n) not in self.table_words:
                    self.mention(n.value)
                    if n.value.endswith("_") and len(n.value) > 2:      # getattr(self, "visit_" + name)
                        self.prefixes.add(n.value)
                    if n.value.startswith("_") and len(n.value) > 3 and n.value[1] != "_":      # getattr(h, protocol + "_open")
                        self.suffixes.add(n.value)
                elif "-" in n.value and len(n.value) < 40 and n.value.replace("-", "_").isidentifier():      # the module zh-Hans.py
                    self.mention(n.value)
                elif "{{" in n.value:                   # "{{first_name}} {{last_name}}": looked up in an object
                    for x in re.findall(r"\{\{\s*(\w+)", n.value):
                        self.mention(x)
                elif " " in n.value and not self.is_stdlib(mod) and all(x.isidentifier() for x in n.value.split()):
                    for x in n.value.split():           # "sin cos tan".split()
                        self.mention(x)
                elif "%s" in n.value and n.value.split("%s")[0].isidentifier() and n.value.split("%s")[0].endswith("_") and len(n.value.split("%s")[0]) > 2:
                    self.prefixes.add(n.value.split("%s")[0])
                elif n.value in ("_{}", "_%s") and not self.is_stdlib(mod):      # "_{}".format(name): that name is somewhere else
                    self.padded.add(mod.name.split(".")[0])
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "replace" and [x.value for x in n.args if isinstance(x, ast.Constant)] == [".", "_"] and not self.is_stdlib(mod):
                self.undots = True
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "getattr" and len(n.args) > 1 and self.external_module(mod):
                self.made_name(mod, n.args[1], n.args[0])
            elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "get" and isinstance(n.func.value, ast.Attribute) and n.func.value.attr == "__dict__" and n.args \
                    and isinstance(n.args[0], ast.JoinedStr) and self.external_module(mod) and not self.is_stdlib(mod):      # cls.__dict__.get(f"_{name}")
                self.made_name(mod, n.args[0])
            elif isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Attribute) and n.targets[0].attr.endswith("_name") and isinstance(n.value, ast.JoinedStr) and self.external_module(mod) and not self.is_stdlib(mod):
                self.made_name(mod, n.value)             # cls.handler_name = f"on_{name}"
            if isinstance(n, (ast.Assign, ast.AugAssign, ast.keyword)) and not self.external_module(mod):
                target = n.arg if isinstance(n, ast.keyword) else getattr(n.targets[0] if isinstance(n, ast.Assign) else n.target, "id", None)
                if target in ("INSTALLED_APPS", "ROOT_URLCONF", "DATABASES", "TEMPLATES") and mod.says_django:
                    self.django_app(mod, "django.core")
                    self.django_app(mod, "django.conf")
                    self.django_app(mod, "django.templatetags")
                    for c in walk(n.value):
                        if isinstance(c, ast.Constant) and isinstance(c.value, str):
                            self.django_app(mod, c.value)
            if isinstance(n, ast.Assign) and isinstance(n.value, (ast.Tuple, ast.List)) and isinstance(n.targets[0], ast.Name) and re.search(r"extension|plugin|theme", n.targets[0].id) and self.external_module(mod) and not self.is_stdlib(mod) \
                    and all(isinstance(x, ast.Constant) and isinstance(x.value, str) and x.value != mod.name and self.find(x.value) for x in n.value.elts):      # a table of modules to import by name (sphinx)
                for x in n.value.elts:
                    self.load_import(mod, ast.copy_location(ast.Import([ast.alias(x.value)]), n), True)
            if isinstance(n, (ast.Import, ast.ImportFrom)):
                if not self.external_module(mod):
                    self.user_words.update(a.name for a in n.names)
                for a in n.names:
                    if a.asname not in (None, a.name) or not self.external_module(mod):      # a library that only passes a function on does not use it
                        self.mention(a.name)
                self.load_import(mod, n, guarded)
            elif isinstance(n, ast.If) and is_type_checking(n.test):
                self.scan(mod, n.orelse, guarded, lazy)
            elif isinstance(n, getattr(ast, "TryStar", ())):
                self.require("_exceptiongroup")
                for name in ("_match_", "_raised_", "_finish_"):
                    self.mention(name)
                self.scan(mod, children(n), guarded, lazy)
            elif isinstance(n, ast.Try):
                self.scan(mod, n.body, True, lazy)
                self.scan(mod, n.handlers, guarded or self.external_module(mod), lazy)     # fallbacks fail when reached
                self.scan(mod, n.orelse + n.finalbody, guarded, lazy)
            elif isinstance(n, ast.If) and static_test(n.test) is None and self.external_module(mod):       # `if PY2: import StringIO`
                self.scan(mod, [n.test], guarded, lazy)
                self.scan(mod, n.body + n.orelse, True, lazy)
            elif isinstance(n, ast.If) and static_test(n.test) is not None:
                live = static_test(n.test)
                self.scan(mod, n.body, guarded or not live, lazy)
                self.scan(mod, n.orelse, guarded or live, lazy)
            elif lazy and isinstance(n, ast.FunctionDef) and not n.name.startswith("__") and plain_decorators(n):
                self.waiting.setdefault(n.name, []).append((mod, n))
            elif lazy and isinstance(n, ast.FunctionDef) and n.name == "__getattr__" and nodes is mod.tree.body:       # names made on demand
                for st in n.body:
                    names = asked_names(st, n.args.args[0].arg) if n.args.args else None
                    for x in names or ():
                        self.waiting.setdefault(x, []).append((mod, st))
                    if not names:
                        self.scan(mod, [st], True, False)
            elif lazy and isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) == "__all__":
                pass
            else:
                if isinstance(n, FUNCS) and self.external_module(mod):      # an import in a library function fails if reached
                    guarded = True
                self.scan(mod, children(n), guarded, lazy and not isinstance(n, FUNCS))

    def made_name(self, mod, name, of=None):
        """getattr(visitor, "visit" + name): the functions of that package which it can reach have to stay."""
        if not hasattr(mod, "assigned"):
            mod.assigned = {}
            for x in walk(mod.tree):
                if isinstance(x, ast.Assign) and len(x.targets) == 1 and isinstance(x.targets[0], ast.Name):
                    mod.assigned.setdefault(x.targets[0].id, []).append(x.value)
        for ends in name_ends(name, mod.assigned):
            if any(ends):
                self.made_names.setdefault(mod.name.split(".")[0], set()).add(ends)
            elif not self.is_stdlib(mod) and getattr(of, "id", "") in ("self", "cls"):      # any method of the object
                self.made_names.setdefault((mod.name,), set()).add(ends)

    def can_be_made(self, mod, name):
        return any(name.startswith(a) and name.endswith(b) for k in (mod.name.split(".")[0], (mod.name,)) for a, b in self.made_names.get(k, ())) or (
            name[0] == "_" and name[1:] in self.mentioned and mod.name.split(".")[0] in self.padded)

    def mention(self, name):
        self.mentioned.add(name)
        if "." in name:
            self.mentioned.update(name.split("."))

    def load_reachable(self):
        alive = set()
        while True:
            if self.undots:
                self.mentioned |= self.dotted
            for word in [w for w in self.waiting if w.startswith("import ") and w not in self.mentioned]:      # plugins of a package that imports by name: names of modules in a text of theirs count
                top = word[7:]
                if any(m.name.split(".")[0] == top and not self.importers.isdisjoint(self.tops(m)) for m in list(self.modules.values()) if hasattr(m, "tree")):
                    self.mentioned.add(word)
            if "importlib.metadata" in self.modules and "entry_points" in self.mentioned:      # what the entry points load
                for _, d, _ in self.distributions():
                    if (d / "entry_points.txt").is_file():
                        text = (d / "entry_points.txt").read_text("utf-8")
                        if d not in self.entry_points:
                            self.entry_points.add(d)
                            for section in re.split(r"^(?=\[)", text, flags=re.M):
                                for name, module in re.findall(r"^\s*([\w.-]+)\s*=\s*([\w.]+)", section, re.M) if not re.match(r"\[(console|gui)_scripts", section) else ():
                                    if module.split(".")[0] in {x.split(".")[0] for x in self.modules} and self.find(module):      # scheduler.add_job(f, "interval")
                                        self.wait(self.main, name, module, self.waiting_for_user)
                        for module, attr in re.findall(r"=\s*([\w.]+)\s*:\s*([\w.]+)", text):
                            if module in self.modules:
                                self.mention(attr)
            for word in [x for x in self.waiting_for_user if x in self.user_words]:
                self.waiting.setdefault(word, []).extend(self.waiting_for_user.pop(word))
                self.mentioned.add(word)
            ready = [x for x in self.waiting if x in self.mentioned or x.startswith(tuple(self.prefixes)) or x.endswith(tuple(self.suffixes))]
            made = [(x, e) for x, v in self.waiting.items() if x not in self.mentioned for e in v if self.can_be_made(e[0], x)] if not ready else []
            if not ready and not made:
                break
            for x, e in made:
                self.waiting[x].remove(e)
                if not self.waiting[x]:
                    del self.waiting[x]
            for name, found in [(x, self.waiting.pop(x)) for x in ready] + [(x, [e]) for x, e in made]:
                for mod, n in found:
                    if self.modules.get(mod.name) is mod:
                        alive.add(n)
                        self.scan(mod, children(n), True, False)
        self.dead = {n for v in self.waiting.values() for _, n in v} - alive
        for n in self.dead:
            if isinstance(n, ast.If):
                n.body = [ast.copy_location(ast.Pass(), n)]

    def load_import(self, mod, n, guarded):
        if isinstance(n, ast.ImportFrom) and n.module == "__future__" and not n.level:
            return
        if isinstance(n, ast.ImportFrom) and (not n.level or mod.name.startswith("niquests")):      # requests and niquests show other packages under their own name
            name = self.absname(mod, n)
            for start, libs in RENAMED.items():
                if name.startswith(start) and (lib := libs.get((rest := name[len(start):]).split(".")[0])):
                    n.module, n.level = lib + rest[len(rest.split(".")[0]):], 0
        for name in [a.name for a in n.names] if isinstance(n, ast.Import) else [self.absname(mod, n)]:
            outer, self.in_try, tried = self.in_try, self.in_try or guarded and self.external_module(mod), self.tried
            same = tried is not None and tried.split(".")[0] == mod.name.split(".")[0] == name.split(".")[0]
            fallback = same and not guarded             # who imports this package goes on without it, if its compiled part is missing
            self.tried = name if guarded else tried if same else None
            try:
                self.require(name)
                if isinstance(n, ast.ImportFrom):
                    for a in n.names:
                        sub = f"{name}.{a.name}"
                        if a.name != "*" and not self.native(name) and self.modules[name].is_pkg and (self.find(sub) or self.cmodule(sub)):
                            self.require(sub)
                    if n.names[0].name == "*" and not self.native(name) and self.modules[name].is_pkg:
                        for x in self.public_names(self.modules[name])[0]:           # __all__ may name modules: they are imported
                            if isinstance(x, str) and x not in top_names(self.modules[name].tree) and self.find(f"{name}.{x}"):
                                self.require(f"{name}.{x}")
            except CompileError as e:
                self.in_try = outer
                if guarded:
                    self.optional.add(name)
                elif fallback and self.external_module(mod):
                    self.lacking.add(name)
                elif self.in_try and (top := name.split(".")[0]) not in sys.stdlib_module_names and (self.closed(top) or self.find(top) is None or any(self.compiled(b / top) for b in self.external)):
                    self.lacking.add(name.split(".")[0])     # a module that another one can do without
                elif self.external_module(mod) and (not self.installed(name) or isinstance(n, ast.ImportFrom) and n.names[0].name == "*"):
                    pass          # ImportError when the module runs
                elif (top := name.split(".")[0]) in OTHER_SYSTEM or top in ("_dbm", "_gdbm") or self.external_module(mod) and self.find(top) is None and importlib.util.find_spec(top) is None:
                    pass          # as in Python: the import fails when the program gets there
                elif self.external_module(mod) and name in ("_bz2", "_lzma"):     # those who ask can do without
                    self.lacking.add(name)
                elif self.external_module(mod):     # fails only if it is used
                    n.viper_absent = getattr(n, "viper_absent", set()) | {name}
                    self.lacking.add(name if self.find(top) else top)
                    continue
                else:
                    if "\n" in str(e) or ": " in str(e):
                        raise
                    top = name.split(".")[0]
                    if not self.external_module(mod) and (not self.installed(name) or cmodules.PACKAGES.get(cmodules.package(name), ("",))[0] in {d for d, _ in self.sourceless}):
                        self.absent.setdefault(top, f"{mod.path}:{n.lineno}: module '{top}' is not installed")
                        n.viper_missing = name
                        continue
                    self.err(mod, n, str(e))
                if not self.external_module(mod):
                    self.warnings.append(f"{mod.path}:{n.lineno}: optional import '{name}' disabled: {e}")
                n.viper_missing = name
            finally:
                self.in_try, self.tried = outer, tried

    def installed(self, name):
        """Whether Python has the top-level package of `name`, even if Viper cannot translate it."""
        top = name.split(".")[0]
        return self.find(top) is not None or top in sys.stdlib_module_names or importlib.util.find_spec(top) is not None

    def asyncgen(self, mod):
        """Asynchronous generators need their class at run time."""
        if mod.name != "_asyncgen" and "_asyncgen" not in self.preload:
            self.preload.append("_asyncgen")
            self.require("_asyncgen")

    def require(self, name):
        if name == "multiprocessing.spawn" and "_viper_mp" not in self.preload:
            self.preload.append("_viper_mp")
            self.require("_viper_mp")
        if name == "copyreg" and "_reduce" not in self.preload:      # pickle and copy
            self.preload.append("_reduce")
            self.require("_reduce")
        if name in NATIVE_MODULES and not any((b / f"{name}.py").is_file() for b in self.search):
            return
        if name in LIBRARIES and not build.has_header(LIBRARIES[name]):
            raise CompileError(f"module '{name}' needs {LIBRARIES[name]}: install the development files of that library")
        if why := self.closed(name.split(".")[0]):
            raise CompileError(f"module '{name}' cannot be translated: {why}")
        if name == "__main__":
            self.modules.setdefault(name, self.modules[self.main_path.stem])
            return
        parts = name.split(".")
        for i in range(1, len(parts) + 1):
            sub = ".".join(parts[:i])
            if sub in NATIVE_MODULES or sub in self.modules:
                continue
            if c := self.cmodule(sub):
                for word in c.words() if sub not in self.c_words else ():        # what it may call by name
                    self.mention(word)
                self.c_words.add(sub)
                for x in c.imports:
                    self.require(x)
                for x in c.maybe:
                    if x in NATIVE_MODULES or self.cmodule(x) or self.find(x):
                        try:
                            self.require(x)
                        except CompileError:
                            pass         # importing it fails when the program runs, as if it were not there
                for x in c.needs:
                    if x not in self.preload:
                        self.preload.append(x)
                        self.require(x)
                continue
            if sub in self.failed:
                raise CompileError(self.failed[sub])
            if self.find(sub) is None:
                chain = " -> ".join(self.loading[1:] + [name])
                if any(self.compiled(b / parts[0]) for b in self.external):
                    raise CompileError(f"module '{parts[0]}' is mostly written in C, and Viper does not have its own version of it yet"
                                       + (f" (needed by {chain})" if len(self.loading) > 1 else ""))
                raise CompileError(f"module '{name}' has no Python source that Viper can translate"
                                   + (f" (needed by {chain})" if len(self.loading) > 1 else ""))
            self.load(sub)

    def absname(self, mod, n):
        if not n.level:
            return n.module
        parts = mod.package.split(".") if mod.package else []
        parts = parts[:len(parts) - (n.level - 1)]
        return ".".join(parts + ([n.module] if n.module else []))

    def public_names(self, mod, seen=()):
        """The names in __all__, and whether they are certainly those."""
        names, sure = None, True

        def value(e):
            if isinstance(e, (ast.List, ast.Tuple)):
                out = []
                for x in e.elts:
                    if isinstance(x, ast.Constant):
                        out.append(x.value)
                    elif not isinstance(x, ast.Starred) or (v := value(x.value)) is None:
                        return None
                    else:
                        out += v
                return out
            if isinstance(e, ast.BinOp) and isinstance(e.op, ast.Add):
                a, b = value(e.left), value(e.right)
                return None if a is None or b is None else a + b
            if isinstance(e, ast.Call) and isinstance(e.func, ast.Name) and e.func.id in ("list", "tuple", "sorted") and len(e.args) == 1 and not e.keywords:
                return value(e.args[0])
            if isinstance(e, ast.Attribute) and e.attr == "__all__" and isinstance(e.value, ast.Name):
                for st in mod.tree.body:            # which module that name is
                    if isinstance(st, (ast.Import, ast.ImportFrom)):
                        for a in st.names:
                            if (a.asname or a.name) == e.value.id:
                                full = a.name if isinstance(st, ast.Import) else f"{self.absname(mod, st)}.{a.name}"
                                if full in self.modules and full not in seen and not self.native(full):
                                    v, ok = self.public_names(self.modules[full], (*seen, mod.name))
                                    return v if ok else None
            return None
        for st in mod.tree.body:
            v = False
            if isinstance(st, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                to = st.targets[0] if isinstance(st, ast.Assign) else st.target
                if isinstance(to, ast.Name) and to.id == "__all__":
                    v = value(st.value) if st.value else None
                    if not isinstance(st, ast.AugAssign):
                        names, sure = [], True
            elif isinstance(st, ast.Expr) and isinstance(st.value, ast.Call) and isinstance(f := st.value.func, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == "__all__" and len(st.value.args) == 1:
                arg = st.value.args[0]
                v = value(arg) if f.attr == "extend" else [arg.value] if f.attr == "append" and isinstance(arg, ast.Constant) else None
            if v is False:                          # any other statement that names it can change it
                if any(isinstance(x, ast.Name) and x.id == "__all__" for x in walk(st)):
                    sure = False
            elif v is None or names is None:
                sure = False
                names = names or []
            else:
                names = names + v
        return (names or [], sure and names is not None)

    def star_names(self, mod, n):
        name = self.absname(mod, n)
        if name in NATIVE_MODULES:
            import importlib
            return [x for x in dir(importlib.import_module(name)) if not x.startswith("_")]
        if name not in self.modules and (c := self.cmodule(name)):      # whatever may be a name of it: the program looks when it runs
            n.viper_sure = False
            return sorted(x for x in c.words() if not x.startswith("_") and not keyword.iskeyword(x))
        if not hasattr(n, "viper_names"):           # the answer must not change between the analysis and the code
            m = self.modules[name]
            n.viper_names, n.viper_sure = self.public_names(m)
            if not n.viper_sure:                    # the program looks at __all__ when it runs
                n.viper_names = list(dict.fromkeys(n.viper_names + [x for x in (m.scope.bound if m.scope else top_names(m.tree)) if n.viper_names or not x.startswith("_")]))
        return n.viper_names

    # ---- constants ----
    def nid(self, name):
        if name not in self.name_ids:
            self.name_ids[name] = "n_" + cname(name)
        return self.name_ids[name]

    def site(self):
        """Inline cache for one attribute access."""
        name = f"at_{self.uid()}"
        self.infos.append(f"static Site {name};")
        return name

    def const(self, v):
        if v is None:
            return "Nil_"
        if v is True or v is False:
            return "True_" if v else "False_"
        if v is ...:
            return "EllipsisV"
        key = (type(v), repr(v))
        if key in self.consts:
            return self.consts[key]
        if isinstance(v, int):
            code = f"V::Int({v}ll)" if abs(v) < 2 ** 63 else f"bigint(\"{v}\")"
        elif isinstance(v, float):
            code = f"V::Flt({'-' if v < 0 else ''}INFINITY)" if abs(v) == float("inf") else f"V::Flt({v!r})"
        elif isinstance(v, complex):
            code = f"complex_({v.real!r}, {'INFINITY' if v.imag == float('inf') else repr(v.imag)})"
        elif isinstance(v, str):
            code = f"str(std::string({cstr(v)}, {len(v.encode('utf-8', 'surrogatepass'))}))"
        elif isinstance(v, bytes):
            code = "bytes(std::string(\"" + "".join(f"\\{b:03o}" for b in v) + f"\", {len(v)}))"
        else:
            raise CompileError(f"{self.mod.path}: {type(v).__name__} constants are not supported")
        if isinstance(v, (int, float)) and "bigint" not in code and not (self.small() and self.scope.kind != "module"):
            return code
        name = f"k_{len(self.consts)}"
        self.consts[key] = name
        self.const_lines.append(f"    {name} = {code};")
        return name

    def big_literal(self, n):
        """Large constant displays become data parsed at run time: as code they take minutes to compile."""
        count = 0
        for x in walk(n):
            if isinstance(x, (ast.Tuple, ast.List, ast.Set, ast.Dict, ast.Constant, ast.UnaryOp)):
                count += 1
            elif not isinstance(x, (ast.expr_context, ast.USub)):
                return None
        if count < 100:
            return None
        out = bytearray()

        def put(x):
            if isinstance(x, ast.Dict):
                if None in x.keys:
                    raise ValueError
                out.extend(b"d%d;" % len(x.keys))
                for k, v in zip(x.keys, x.values):
                    put(k)
                    put(v)
            elif isinstance(x, (ast.Tuple, ast.List, ast.Set)):
                out.extend(b"%s%d;" % ({ast.Tuple: b"t", ast.List: b"l", ast.Set: b"e"}[type(x)], len(x.elts)))
                for e in x.elts:
                    put(e)
            else:
                v = ast.literal_eval(x)
                if v is None or v is True or v is False:
                    out.extend({None: b"N", True: b"T", False: b"F"}[v])
                elif isinstance(v, int) and abs(v) < 2 ** 63:
                    out.extend(b"i%d;" % v)
                elif isinstance(v, float) and v == v and abs(v) != float("inf"):
                    out.extend(b"f%r;" % v)
                elif isinstance(v, (str, bytes)):
                    b = v.encode("utf-8", "surrogatepass") if isinstance(v, str) else v
                    out.extend((b"s" if isinstance(v, str) else b"b") + b"%d;" % len(b) + b)
                else:
                    raise ValueError
        try:
            put(n)
        except ValueError:
            return None
        return self.tmp(f"literal({tables.lit(bytes(out))})")

    # ---- emission helpers ----
    def emit(self, s):
        self.f.lines.append("    " * self.f.ind + s)

    def tmp(self, code, typ="V"):
        t = f"t{self.uid()}"
        self.emit(f"{typ} {t} = {code};")
        return t

    class _Block:
        def __init__(self, c, head):
            self.c, self.head = c, head

        def __enter__(self):
            self.c.emit(self.head + " {")
            self.c.f.ind += 1

        def __exit__(self, *a):
            self.c.f.ind -= 1
            self.c.emit("}")

    def block(self, head=""):
        return self._Block(self, head)

    # ---- variables ----
    def var(self, d, name):
        """C++ lvalue holding the variable `name` defined in scope d."""
        v = f"v_{cname(name)}" + (f"_{d.uid}" if d.kind in ("comp", "class") else "")
        return f"(*{v})" if name in d.cells else v

    def gvar(self, name):
        return f"g_{cname(name)}"

    def load_name(self, name, scope=None, skip=False):
        scope = scope or self.scope
        d = resolve(scope, name, skip)
        if d is None:
            if name in self.mod.scope.bound:
                if name == "__builtins__" and self.mod is not self.main:
                    return f"({self.gvar(name)}.set() ? {self.gvar(name)} : getattr(native_module(\"builtins\"), {self.nid('__dict__')}))"
                if name == "__builtins__":
                    return f"({self.gvar(name)}.set() ? {self.gvar(name)} : native_module(\"builtins\"))"
                if name in BUILTINS and name not in UNSUPPORTED_BUILTINS | set(GROUPS):
                    self.builtins_used.add(name)      # the builtin is visible until the global is assigned
                    g = self.gvar(name)
                    return f"({g}.set() ? {g} : b_{name})"
                if name in GROUPS and self.mod.name != GROUPS[name] and GROUPS[name] in self.modules:
                    g = self.gvar(name)
                    return f"({g}.set() ? {g} : getattr({self.modref(GROUPS[name])}, {self.nid(name)}))"
                return f"ckg({self.gvar(name)}, {cstr(name)})"
            if self.mod.is_pkg and f"{self.mod.name}.{name}" in self.modules and name in BUILTINS and name not in UNSUPPORTED_BUILTINS | set(GROUPS):
                self.builtins_used.add(name)            # the submodule hides the builtin only once imported
                return self.tmp(f"module_name({self.imp(self.mod)}(), {self.nid(name)}, b_{name})")
            if self.mod.is_pkg and f"{self.mod.name}.{name}" in self.modules:
                return self.tmp(self.modref(f"{self.mod.name}.{name}"))    # submodules become attributes of the package
            if name == "__debug__":
                return "True_"
            if name == "__builtins__":                # a module in the main program, its dict elsewhere
                m = "native_module(\"builtins\")"
                return m if self.mod is self.main else self.tmp(f"getattr({m}, {self.nid('__dict__')})")
            if name in UNSUPPORTED_BUILTINS:
                if self.external_module(self.mod):    # library code: fail only if it is really reached
                    return f"unsupported({cstr(name)})"
                raise CompileError(f"{self.mod.path}:{self.f.line}: builtin '{name}' is not supported")
            if name in GROUPS:
                return self.tmp(f"getattr({self.modref(GROUPS[name])}, {self.nid(name)})")
            if name in BUILTINS:
                if name in self.mod.spelled:          # globals()["len"] = ... may hide it
                    return self.tmp(f"module_name({self.imp(self.mod)}(), {self.nid(name)})")
                self.builtins_used.add(name)
                return f"b_{name}"
            if not skip and not self.external_module(self.mod) and all(getattr(x, "viper_sure", True) for x in self.mod.tree.body if isinstance(x, ast.ImportFrom)):
                self.warnings.append(f"{self.mod.path}:{self.f.line}: undefined name '{name}'")
            if self.scope.kind == "class":                # the metaclass may have put it in the namespace
                t = f"t{self.uid()}"
                self.emit(f"V {t}; if (V* p = ns_{self.scope.uid}.get({self.nid(name)})) {t} = *p; else {t} = module_name({self.imp(self.mod)}(), {self.nid(name)});")
                return t
            return self.tmp(f"module_name({self.imp(self.mod)}(), {self.nid(name)})")
        if in_namespace(d, scope, name):
            t = f"t{self.uid()}"
            self.emit(f"V {t};")
            self.emit(f"if (V* p = ns_{d.uid}.get({self.nid(name)})) {t} = *p;")
            with self.block("else"):
                self.emit(f"{t} = {self.load_name(name, self.mod.scope, True)};")
            return t
        v = self.var(d, name)
        if (d, name) in self.f.sure or d.kind == "comp":
            return v
        s, own = scope, d.owner is self.f.scope
        while own and s is not d and s.kind == "comp":
            own, s = not s.eaten, s.parent
        return f"{'ck' if own else 'ckf'}({v}, {cstr(name)})"

    def can_go(self, d, name):
        """Can a variable that has a value lose it?"""
        return name in d.deleted or self.empty_cells and name in d.cells

    def store_name(self, name, val):
        d = resolve(self.scope, name)
        if d is None:
            self.emit(f"{self.gvar(name)} = {val};")
        elif in_namespace(d, self.scope, name):
            self.emit(f"ns_{d.uid}.put({self.nid(name)}, {val});")
        else:
            self.emit(f"{self.var(d, name)} = {val};")
            if not self.can_go(d, name):
                self.f.sure.add((d, name))

    def lvalue(self, name):
        d = resolve(self.scope, name)
        if d is None:
            return self.gvar(name)
        return None if in_namespace(d, self.scope, name) else self.var(d, name)

    def mg(self, n):
        return mangle(n, self.cls)

    # ---- expressions ----
    def operands(self, nodes):
        """Evaluate left to right; copy variables a later operand could rebind."""
        out = []
        for i, n in enumerate(nodes):
            a = self.expr(n)
            if isinstance(n, ast.Name):
                rest = nodes[i + 1:]
                if a.startswith("ck") and not all(isinstance(r, ast.Constant) for r in rest):
                    self.emit(f"(void){a};")            # an unbound name is an error before the rest is evaluated
                    a = a[a.index("(") + 1:a.rindex(", ")]
                d = resolve(self.scope, self.mg(n.id))
                local = d is not None and d.kind != "class" and self.mg(n.id) not in d.cells
                if local:
                    risky = any(isinstance(x, ast.NamedExpr) for r in rest for x in walk(r))
                else:
                    risky = any(not isinstance(r, (ast.Name, ast.Constant)) for r in rest) and not (self.small() and self.set_once(d, self.mg(n.id)))
                if risky:
                    a = self.tmp(a)
            out.append(a)
        return out

    def set_once(self, d, name):
        """Whether the module gives this variable a value in one place only: then it is the same before and after the other operands."""
        if d is None:
            return self.mod.scope.bound.get(name, 1) == 1
        return d.kind != "class" and d.bound.get(name) == 1 and (name in d.params or name == "__class__")

    @staticmethod
    def simple(n):
        """Whether evaluating n runs no other code."""
        return isinstance(n, (ast.Name, ast.Constant))

    def expr(self, n):
        m = getattr(self, "x_" + type(n).__name__, None)
        if m is None:
            self.err(self.mod, n, f"{type(n).__name__} is not supported")
        if isinstance(n, (ast.Tuple, ast.List, ast.Set, ast.Dict)):
            v = self.big_literal(n)
            if v:
                return v
        return m(n)

    def x_Constant(self, n):
        return self.const(n.value)

    def x_Name(self, n):
        return self.load_name(self.mg(n.id))

    def x_BinOp(self, n):
        v = constant_of(n)
        if v is not None:
            return self.const(v)
        a, b = self.operands([n.left, n.right])
        op = type(n.op)
        return self.tmp(f"{FAST[op]}({a}, {b})" if op in FAST else f"binop({OPS[op]}, {a}, {b})")

    def x_UnaryOp(self, n):
        if isinstance(n.op, ast.Not):
            return self.tmp(f"V::Bool(!{self.cond(n.operand)})")
        if isinstance(n.op, ast.USub) and isinstance(n.operand, ast.Constant) and type(n.operand.value) in (int, float) and n.operand.value:
            return self.const(-n.operand.value)
        v = constant_of(n)
        if v is not None:
            return self.const(v)
        f = {ast.USub: "neg", ast.UAdd: "pos", ast.Invert: "invert"}[type(n.op)]
        return self.tmp(f"{f}({self.expr(n.operand)})")

    def x_BoolOp(self, n):
        t = self.tmp(self.expr(n.values[0]))
        opened = 0
        for v in n.values[1:]:
            self.emit(f"if ({'' if isinstance(n.op, ast.And) else '!'}truth({t})) {{")
            self.f.ind += 1
            opened += 1
            sure = set(self.f.sure)
            self.emit(f"{t} = {self.expr(v)};")
            self.f.sure = sure
        for _ in range(opened):
            self.f.ind -= 1
            self.emit("}")
        return t

    def cmp1(self, op, a, b):
        """C++ bool expression for one comparison."""
        t = type(op)
        if t in CMP:
            return f"{CMP[t][1]}({a}, {b})"
        if t in (ast.Is, ast.IsNot):
            if b == "Nil_":
                return f"{'!' if t is ast.IsNot else ''}({a}).none()"
            return f"{'!' if t is ast.IsNot else ''}is_({a}, {b})"
        return f"{'!' if t is ast.NotIn else ''}contains({b}, {a})"

    def in_dict(self, n):
        """k in x.__dict__, as a C++ bool, or None if n is something else."""
        if len(n.ops) == 1 and isinstance(n.ops[0], (ast.In, ast.NotIn)) and (x := self.of_dict(n.comparators[0])) is not None:
            k, x = self.operands([n.left, x])
            return f"{'!' * isinstance(n.ops[0], ast.NotIn)}own_has({x}, {k})"

    def x_Compare(self, n):
        if b := self.in_dict(n):
            return self.tmp(f"V::Bool({b})")
        if len(n.ops) == 1:
            a, b = self.operands([n.left, n.comparators[0]])
            if type(n.ops[0]) in CMP:
                return self.tmp(f"compare({CMP[type(n.ops[0])][0]}, {a}, {b})")
            return self.tmp(f"V::Bool({self.cmp1(n.ops[0], a, b)})")
        return self.chain(n, True)

    def chain(self, n, value=False):
        """A C++ bool, or with `value` the object: the first false comparison, or the last one."""
        r = f"t{self.uid()}"
        self.emit(f"V {r};" if value else f"bool {r} = false;")
        with self.block():
            a = self.tmp(self.expr(n.left))
            opened = 0
            for i, (op, c) in enumerate(zip(n.ops, n.comparators)):
                b = self.expr(c)
                if not i:
                    sure = set(self.f.sure)         # the operands after the second may not be evaluated
                if i + 1 < len(n.ops):
                    b = self.tmp(b)
                if value:
                    x = f"compare({CMP[type(op)][0]}, {a}, {b})" if type(op) in CMP else f"V::Bool({self.cmp1(op, a, b)})"
                    self.emit(f"{r} = {x};")
                    if i + 1 < len(n.ops):
                        self.emit(f"if (truth({r})) {{")
                        self.f.ind += 1
                        opened += 1
                elif i + 1 < len(n.ops):
                    self.emit(f"if ({self.cmp1(op, a, b)}) {{")
                    self.f.ind += 1
                    opened += 1
                else:
                    self.emit(f"{r} = {self.cmp1(op, a, b)};")
                a = b
            self.f.sure = sure
            for _ in range(opened):
                self.f.ind -= 1
                self.emit("}")
        return r

    def cond(self, n):
        """Emit code for `n` and return a C++ bool expression, to be used immediately."""
        if isinstance(n, ast.Compare):
            if len(n.ops) > 1:
                return self.chain(n)
            if b := self.in_dict(n):
                return b
            a, b = self.operands([n.left, n.comparators[0]])
            return self.cmp1(n.ops[0], a, b)
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
            return f"!{self.cond(n.operand)}"
        if isinstance(n, ast.BoolOp):
            r = self.tmp(self.cond(n.values[0]), "bool")
            opened = 0
            for v in n.values[1:]:
                self.emit(f"if ({'' if isinstance(n.op, ast.And) else '!'}{r}) {{")
                self.f.ind += 1
                opened += 1
                sure = set(self.f.sure)
                self.emit(f"{r} = {self.cond(v)};")
                self.f.sure = sure
            for _ in range(opened):
                self.f.ind -= 1
                self.emit("}")
            return r
        if isinstance(n, ast.Constant):
            return "true" if n.value else "false"
        v = self.expr(n)
        if self.f.lines and (m := re.fullmatch(rf"\s*V {re.escape(v)} = V::Bool\((.*)\);", self.f.lines[-1])):
            self.f.lines.pop()
            return f"({m[1]})"
        return f"truth({v})"

    def x_IfExp(self, n):
        t = f"t{self.uid()}"
        self.emit(f"V {t};")
        c = self.cond(n.test)
        sure = set(self.f.sure)
        with self.block(f"if ({c})"):
            self.emit(f"{t} = {self.expr(n.body)};")
        self.f.sure = set(sure)
        with self.block("else"):
            self.emit(f"{t} = {self.expr(n.orelse)};")
        self.f.sure = sure
        return t

    def x_NamedExpr(self, n):
        v = self.tmp(self.expr(n.value))
        old = self.scope
        while self.scope.kind in ("comp", "genexp"):
            self.scope = self.scope.parent
        self.store_name(self.mg(n.target.id), v)
        self.scope = old
        return v

    def seq(self, elts):
        """C++ expression for a std::vector<V> of the evaluated elements."""
        if any(isinstance(e, ast.Starred) for e in elts):
            v = f"t{self.uid()}"
            self.emit(f"std::vector<V> {v};")
            for e in elts:
                if isinstance(e, ast.Starred):
                    x = f"x{self.uid()}"
                    self.emit(f"{{ auto {x} = star_vec({self.expr(e.value)}); {v}.insert({v}.end(), {x}.begin(), {x}.end()); }}")
                else:
                    self.emit(f"{v}.push_back({self.expr(e)});")
            return v
        return "std::vector<V>{" + ", ".join(self.operands(elts)) + "}"

    def x_List(self, n):
        if not any(isinstance(e, ast.Starred) for e in n.elts):
            return self.tmp(f"list_of({', '.join(self.operands(n.elts))})")
        return self.tmp(f"list({self.seq(n.elts)})")

    def x_Tuple(self, n):
        if not any(isinstance(e, ast.Starred) for e in n.elts):
            return self.tmp(f"tuple_of({', '.join(self.operands(n.elts))})")
        return self.tmp(f"tuple({self.seq(n.elts)})")

    def x_Set(self, n):
        if all(isinstance(e, ast.Constant) for e in n.elts):
            return self.tmp(f"set_const({self.seq(n.elts)})")
        v = self.tmp(self.seq(n.elts), "std::vector<V>")
        t = self.tmp("set_()")
        self.emit(f"for (auto& e : {v}) {t}.as<SetObj>()->add(e);")
        return t

    def x_Dict(self, n):
        if 0 < len(n.keys) <= 15 and all(n.keys):       # with more CPython makes it bit by bit
            return self.tmp(f"dict_of({', '.join(self.operands([x for kv in zip(n.keys, n.values) for x in kv]))})")
        t = self.tmp("dict()")
        for k, v in zip(n.keys, n.values):
            if k is None:
                self.emit(f"merge_dict({t}, {self.expr(v)});")
            else:
                a, b = self.operands([k, v])
                self.emit(f"{t}.as<DictObj>()->put({a}, {b});")
        return t

    def x_JoinedStr(self, n):
        if len(n.values) == 1 and not isinstance(n.values[0], ast.Constant):
            return self.tmp(self.fmt(n.values[0]).replace("format(", "format_v(", 1))
        parts = []
        for i, p in enumerate(n.values):
            if isinstance(p, ast.Constant):
                parts.append(self.const(p.value))
            elif p.conversion == -1 and p.format_spec is None and all(isinstance(q, ast.Constant) or self.simple(q.value) and not q.format_spec for q in n.values[i + 1:]):
                parts.append(self.operands([p.value])[0])          # nothing else runs before all the texts are made
            else:
                parts.append(self.tmp(self.fmt(p).replace("format(", "format_v(", 1)))
        return self.tmp(f"fstring_of({', '.join(parts)})")

    def fmt(self, p):
        v = self.expr(p.value)
        if p.conversion == 114:
            v = self.tmp(f"repr_v({v})")
        elif p.conversion == 115:
            v = self.tmp(f"str_v({v})")
        elif p.conversion == 97:
            self.builtins_used.add("ascii")
            v = self.tmp(f"callv(b_ascii, {v})")
        if p.format_spec is None:
            return f"format({v})"
        v = self.tmp(v)
        return f"format({v}, to_str({self.expr(p.format_spec)}))"

    def x_FormattedValue(self, n):
        return self.tmp(self.fmt(n).replace("format(", "format_v(", 1))

    def x_Attribute(self, n):
        return self.tmp(f"getattr({self.expr(n.value)}, {self.nid(self.mg(n.attr))}, {self.site()})")

    @staticmethod
    def of_dict(n):
        """x if n is x.__dict__: the runtime answers most questions about it without making a dict."""
        return n.value if isinstance(n, ast.Attribute) and n.attr == "__dict__" else None

    def x_Subscript(self, n):
        if (x := self.of_dict(n.value)) is not None and not isinstance(n.slice, ast.Slice):
            a, b = self.operands([x, n.slice])
            t, d = f"t{self.uid()}", f"t{self.uid()}"
            self.emit(f"V {t}, {d}; if (!own_find({a}, {b}, {t}, {d})) {{")
            self.f.ind += 1
            self.emit(f"{t} = {self.item(d, b)};")
            self.f.ind -= 1
            self.emit("}")
            return t
        return self.item(*self.operands([n.value, n.slice]))

    def item(self, a, b):
        if self.f.near:                                 # a key that is not there goes straight to the handlers
            t = f"t{self.uid()}"
            self.emit(f"V {t}; if (!item_near({a}, {b}, {t}, {self.near_place()};")
            return t
        if self.in_soft("__getitem__"):
            t = f"t{self.uid()}"
            self.emit(f"V {t}; if (!item_tail({a}, {b}, {t})) return V();")
            return t
        return self.tmp(f"getitem({a}, {b})")

    def x_Slice(self, n):
        none = ast.Constant(None)
        a = self.operands([n.lower or none, n.upper or none, n.step or none])
        return self.tmp(f"slice({', '.join(a)})")

    def x_Starred(self, n):
        self.err(self.mod, n, "starred expression not allowed here")

    def x_Yield(self, n):
        v = self.apart(lambda: self.own_value(self.expr(n.value) if n.value else "Nil_"), lambda v: f"pr_.cur = {v};")
        return self.tmp(f"co_yield {v or 'Ready{}'}")

    def apart(self, make, use):
        """Evaluate something in a block of its own, so that nothing of it is left while the generator waits. None if use(it) is there; else the value."""
        mark = len(self.f.lines)
        self.emit("{")
        self.f.ind += 1
        v = make()
        self.f.ind -= 1
        if len(self.f.lines) == mark + 1:
            self.f.lines.pop()
            return v
        self.f.ind += 1
        self.emit(use(v))
        self.f.ind -= 1
        self.emit("}")
        return None

    def show_gc(self, values, cells=()):
        """Show the collector these C++ variables of a generator."""
        if self.f.scope.is_gen and (values or cells):
            self.emit(f"GenVars<{len(values) + len(cells)}> k{self.uid()}(pr_.keep, {len(values)}, {', '.join('&' + x for x in [*values, *cells])});")

    def own_value(self, v):
        return f"agen_value({v})" if self.f.scope.kind_of_gen == 3 else v

    def x_YieldFrom(self, n):
        node = getattr(self.scope, "node", None)
        coro = any(ast.unparse(d).rpartition(".")[2] == "coroutine" for d in getattr(node, "decorator_list", ()))      # types.coroutine
        return self.suspend_in(lambda: f"yield_iter({self.expr(n.value)}, {str(coro).lower()})")

    def x_Await(self, n):
        return self.suspend_in(lambda: f"await_iter({self.expr(n.value)})")

    def suspend_in(self, make):
        it = f"t{self.uid()}"
        self.emit(f"V {it};")
        v = self.apart(make, lambda v: f"{it} = {v};")
        if v:
            self.f.lines.pop()
        return self.delegate(v or it, not v)

    def awaited(self, v):
        return self.delegate(f"await_iter({v})")

    def delegate(self, it, ready=False):
        it = it if ready else self.tmp(it)
        s, o, r, e = self.tmp("V::Nil()"), f"t{self.uid()}", f"t{self.uid()}", f"e{self.uid()}"
        self.emit(f"V {o}, {r}, {e};")
        self.show_gc([it, o])
        self.emit(f"while (gen_step({it}, {s}, {e}, {o}, {r})) {s} = co_yield Inner{{{o}, &{e}}};")
        return r

    def async_loop(self, it, body):
        """The loop of `async for`: body(x) emits the code for one item."""
        x, end = f"x{self.uid()}", f"end{self.uid()}"
        with self.block("for (;;)"):
            self.emit(f"V {x}; bool {end} = false;")
            with self.block("try"):
                self.emit(f"{x} = {self.delegate(f'async_next({it})')};")
            self.emit(f"catch (PyExc& e) {{ if (!exc_match(e.v, E_StopAsyncIteration)) throw; {end} = true; }}")
            self.emit(f"if ({end}) break;")
            body(x)

    def s_AsyncFor(self, n):
        it = self.tmp(f"async_iter({self.expr(n.iter)})")

        def body(x):
            sure = set(self.f.sure)
            self.assign(n.target, x)
            self.nested(n.body)
            self.f.sure = sure
        self.loop(n, lambda: self.async_loop(it, body))

    # calls
    def tells_locals(self, s):
        """Does somebody ask for the local names of this function?"""
        return s.kind == "function" and (self.asks_locals and not self.external_module(self.mod) or self.hands_eval(s.node) or self.names_types(s.node))

    def names_types(self, node):
        """pydantic looks for the names in annotations among the local ones of the function that makes a model."""
        if "pydantic._internal._typing_extra" not in self.modules or self.mod.name.split(".")[0] in ("pydantic", "pydantic_core"):
            return False
        return any(isinstance(x, ast.ClassDef) or (x.id if isinstance(x, ast.Name) else x.attr if isinstance(x, ast.Attribute) else "") in MAKE_MODELS for x in walk(node))

    def hands_eval(self, node):
        """May what this function calls be eval or exec used as a value, as in map(eval, words)? All the functions if the value is kept somewhere."""
        if self.mod.hands_eval is None:
            tree, inside, modes, kept = self.mod.tree, set(), set(), False
            called, given = {id(x.func) for x in walk(tree) if isinstance(x, ast.Call)}, {id(a) for x in walk(tree) if isinstance(x, ast.Call) for a in [*x.args, *[k.value for k in x.keywords]]}
            for x in walk(tree):                  # compile(text, file, "exec"), ast.parse(text, mode="eval"): only a word
                name = x.func.attr if isinstance(x, ast.Call) and isinstance(x.func, ast.Attribute) else x.func.id if isinstance(x, ast.Call) and isinstance(x.func, ast.Name) else ""
                if name in ("compile", "parse"):
                    modes.update(id(a) for a in [*x.args[2:3], *[k.value for k in x.keywords if k.arg == "mode"]])
                if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    params = [*x.args.posonlyargs, *x.args.args]
                    modes.update(id(d) for a, d in zip(reversed(params), reversed(x.args.defaults)) if a.arg == "mode")

            def look(n, around):
                nonlocal kept
                if id(n) in modes:
                    return
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                    around = [*around, id(n)]
                if (isinstance(n, ast.Name) and n.id in ("eval", "exec") and id(n) not in called or isinstance(n, ast.Constant) and n.value in ("eval", "exec")
                        or isinstance(n, ast.Attribute) and n.attr in ("eval", "exec") and isinstance(n.value, ast.Name) and n.value.id in ("builtins", "__builtins__")):
                    inside.update(around)
                    kept |= id(n) not in given and id(n) not in called or isinstance(n, ast.Constant)
                for x in children(n):
                    look(x, around)
            if self.mod.name not in ("_pyexec", "_pyparse", "ast", "importlib._bootstrap_external"):      # these give both dictionaries, or only name them
                look(tree, [])
            self.mod.hands_eval = True if kept else inside
        return self.mod.hands_eval is True or id(node) in self.mod.hands_eval

    def local_names(self):
        s = self.scope
        while s.kind == "comp":
            s = s.parent
        if s.kind == "module":
            return f"module_dict({self.imp(self.mod)}())"
        if s.kind == "class":
            return f"ns_dict(ns_{s.uid})"
        d = self.tmp("dict()")
        for owner, name in [(s, x) for x in s.bound] + list(s.free):
            v = self.var(owner, name)
            self.emit(f"if ({v}.set()) {d}.as<DictObj>()->put({self.const(name)}, {v});")
        return d

    def x_Ready(self, n): return n.var

    def x_Call(self, n):
        fn, args = n.func, n.args
        if args and isinstance(args[0], ast.GeneratorExp) and self.mod.scopes[args[0]].eaten:
            if isinstance(fn, ast.Name) and fn.id != "sorted":
                return self.eat(args[0], fn.id)
            args = [Ready(self.eat(args[0], "list"))]
        plain = not n.keywords and not any(isinstance(a, ast.Starred) for a in args)
        if plain and isinstance(fn, ast.Attribute) and (x := self.of_dict(fn.value)) is not None and all(map(self.simple, args)) and len(args) in {"get": (1, 2), "pop": (1, 2), "update": (1,), "copy": (0,), "clear": (0,)}.get(fn.attr, ()) \
                and not (fn.attr == "pop" and len(args) == 1 and n is self.f.near_call and self.f.near):
            a = self.operands([x] + args)
            return self.tmp(f"own_{fn.attr}({', '.join(a + ['V()'] * (fn.attr in ('get', 'pop') and len(args) == 1))})")
        if n is self.f.near_call and plain and self.f.near and (t := self.call_near(fn, args)):
            return t
        if isinstance(fn, ast.Name):
            name = self.mg(fn.id)
            d = resolve(self.scope, name)
            is_bi = d is None and name not in self.mod.scope.bound
            if is_bi and name == "super" and not args:
                s = self.scope
                while s.kind != "function":
                    s = s.parent
                    if s is None:
                        self.err(self.mod, n, "super(): no arguments")
                if not s.params or isinstance(s.node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)) and not (s.node.args.posonlyargs or s.node.args.args):
                    return self.tmp('raise_expr(E_RuntimeError, "super(): no arguments")')
                d = resolve(self.scope, "__class__")
                return self.tmp(f"super_here({self.var(d, '__class__') if d else 'V()'}, {self.var(resolve(self.scope, s.params[0]), s.params[0])}, {str(d is not None).lower()})")
            if is_bi and not args and not n.keywords and name in ("globals", "locals", "vars", "dir"):
                d = f"module_dict({self.imp(self.mod)}())" if name == "globals" else self.local_names()
                return self.tmp(f"names_of({d})" if name == "dir" else d)
            if is_bi and name in ("eval", "exec") and self.mod.name != "_pyexec":
                return self.evaluate(name, args, n.keywords)
            if is_bi and plain and name not in self.attr_stores and name not in self.mod.spelled:
                if name == "len" and len(args) == 1:
                    return self.tmp(f"V::Int(len({self.expr(args[0])}))")
                if name == "isinstance" and len(args) == 2:
                    a, b = self.operands(args)
                    return self.tmp(f"V::Bool(isinstance({a}, {b}))")
            t = self.mod.direct.get(name) if d is None else None
            if t and plain and len(args) == len(t.args.args):
                g = self.gvar(name)
                if not all(map(self.simple, args)):
                    self.emit(f"(void)ckg({g}, {cstr(name)});")
                a = self.operands(args)
                call = f"direct({', '.join([f'f{self.mod.scopes[t].uid}_{cname(name)}', f'nf_{cname(name)}'] + a)})"
                return self.tmp(f"__builtin_expect({g}.t == OBJ && {g}.o == d_{cname(name)}, 1) ? {call} : callv({', '.join([f'ckg({g}, {cstr(name)})'] + a)})")
        if isinstance(fn, ast.Attribute):
            if fn.attr in ("eval", "exec") and isinstance(fn.value, ast.Name) and fn.value.id == "builtins":
                return self.evaluate(fn.attr, args, n.keywords)
            if not all(map(self.simple, args)) or not all(self.simple(k.value) for k in n.keywords):
                o = self.expr(fn.value)                 # the method is looked up before its arguments are evaluated
                if not (isinstance(fn.value, ast.Name) and o[0] == "v"):
                    o = self.tmp(o)
                m = self.tmp(f"method_of({o}, {self.nid(self.mg(fn.attr))})", "Meth")
                if plain:
                    if any(isinstance(x, ast.NamedExpr) for a in args for x in walk(a)):
                        o = self.tmp(o)
                    return self.tmp(f"callmm({', '.join([f'std::move({m})', o] + self.operands(args))})")
                if self.only_names(args, n.keywords):
                    return self.tmp(f"callkmm({', '.join([f'std::move({m})', self.keys(n.keywords), o] + self.operands(args + [k.value for k in n.keywords]))})")
                b = self.callbuf(args, n.keywords, o, self.nid(self.mg(fn.attr)))
                return self.tmp(f"{b}.gom({m})")
            if plain:
                a = self.operands([fn.value] + args)
                if len(args) == 1 and isinstance(fn.value, ast.Call) and isinstance(fn.value.func, ast.Name) and fn.value.func.id == "super":
                    t = f"t{self.uid()}"
                    if fn.attr == "__getitem__" and self.f.near:
                        self.emit(f"V {t}; if (!super_item({a[0]}, {a[1]}, {t}, {self.near_place()};")
                        return t
                    if fn.attr == "__getattribute__" and self.in_soft("__getattribute__"):
                        self.emit(f"V {t} = super_get({a[0]}, {a[1]}); if (!{t}.set()) return V();")
                        return t
                return self.tmp(f"callm({a[0]}, {self.nid(self.mg(fn.attr))}{''.join(', ' + x for x in a[1:])})")
            if self.only_names(args, n.keywords):
                a = self.operands([fn.value] + args + [k.value for k in n.keywords])
                return self.tmp(f"callkm({self.nid(self.mg(fn.attr))}, {self.keys(n.keywords)}, {', '.join(a)})")
            o = self.tmp(self.expr(fn.value))
            b = self.callbuf(args, n.keywords, o, self.nid(self.mg(fn.attr)))
            return self.tmp(f"{b}.gom({self.nid(self.mg(fn.attr))})")
        if plain:
            a = self.operands([fn] + args)
            return self.tmp(f"callv({', '.join(a)})")
        if self.only_names(args, n.keywords):
            a = self.operands([fn] + args + [k.value for k in n.keywords])
            return self.tmp(f"callk({a[0]}, {self.keys(n.keywords)}, {', '.join(a[1:])})")
        f = self.tmp(self.expr(fn))
        return self.tmp(f"{self.callbuf(args, n.keywords, called='&' + f)}.go({f})")

    def call_near(self, fn, args):
        """A call that is all of a try: what it raises goes to the handlers, without a C++ exception when the function was at its end."""
        t = f"t{self.uid()}"
        if isinstance(fn, ast.Name):
            name = self.mg(fn.id)
            if resolve(self.scope, name) is None and name not in self.mod.scope.bound:
                if name != "next" or len(args) != 1 or name in self.attr_stores or name in self.mod.spelled:
                    return None
                a = self.operands([fn] + args)
                self.emit(f"V {t}; if (!next_near({a[0]}, {a[1]}, {t}, {self.near_place()};")
                return t
            a = self.operands([fn] + args)
            f = a.pop(0)
        elif isinstance(fn, ast.Attribute) and fn.attr not in ("eval", "exec") and all(map(self.simple, args)) and not (isinstance(fn.value, ast.Call) and isinstance(fn.value.func, ast.Name) and fn.value.func.id == "super"):
            a, f = self.operands([fn.value] + args), None
        else:
            return None
        q = f"q{self.uid()}"
        self.emit(f"V {t}; {{ " + (f"V {q}[] = {{{', '.join(a)}}}; " if a else ""))
        call = f"call_near({f}, " if f else "callm_near("
        self.emit(f"if (!{call}{q if a else 'nullptr'}, {len(a)}, {'' if f else self.nid(self.mg(fn.attr)) + ', '}{t}, {self.near_place()}; }}")
        return t

    @staticmethod
    def only_names(args, keywords):
        """Whether the call has only plain arguments and names."""
        return all(k.arg for k in keywords) and not any(isinstance(a, ast.Starred) for a in args)

    def keys(self, keywords):
        """The names of the last arguments of a call, in C++."""
        ids = ", ".join(self.nid(k.arg) for k in keywords)
        if ids not in self.key_lists:
            self.key_lists[ids] = f"ks_{len(self.key_lists)}"
            self.infos.append(f"static const int {self.key_lists[ids]}[] = {{{len(keywords)}, {ids}}};")
        return self.key_lists[ids]

    def evaluate(self, name, args, keywords):
        """eval() or exec(), which get the namespaces of the place they are called from."""
        f = self.tmp(f"getattr({self.modref('_pyexec')}, {self.nid('_here')})")
        g, l = self.tmp(f"module_dict({self.imp(self.mod)}())"), self.tmp(self.local_names())
        f = self.tmp(f"callv({f}, {self.const(name)}, {g}, {l}{', V::Bool(true)' if name == 'exec' and self.future_annotations() else ''})")
        return self.tmp(f"{self.callbuf(args, keywords)}.go({f})")

    def future_annotations(self):
        return any(isinstance(s, ast.ImportFrom) and s.module == "__future__" and any(a.name == "annotations" for a in s.names) for s in self.mod.tree.body)

    def callbuf(self, args, kws, first=None, called=None):
        """called: the function, or the name of the method, for the text of errors."""
        b = f"cb{self.uid()}"
        self.emit(f"CallBuf {b};")
        if called and (any(isinstance(a, ast.Starred) for a in args) or any(not k.arg for k in kws) or len(kws) > 1):
            self.emit(f"{b}.called = {called};")
        if first:
            self.emit(f"{b}.add({first});")
        for a in args:
            if isinstance(a, ast.Starred):
                self.emit(f"{b}.star({self.expr(a.value)});")
            else:
                self.emit(f"{b}.add({self.expr(a)});")
        for k in kws:
            v = self.expr(k.value)
            self.emit(f"{b}.kw({self.nid(k.arg)}, {v});" if k.arg else f"{b}.dstar({v});")
        return b

    # comprehensions
    def first_iter(self, n):
        g = n.generators[0]
        return f"async_iter({self.expr(g.iter)})" if g.is_async else self.expr(g.iter)

    def eat(self, n, what):
        """any, all, tuple or list of a generator expression, which has its own place in tracebacks."""
        k = self.uid()
        if what in ("any", "all"):
            self.emit(f"bool b{k} = {str(what == 'all').lower()};")

            def add(t):
                c = self.cond(n.elt)
                self.emit(f"if ({'!(' + c + ')' if what == 'all' else c}) {{ b{k} = {str(what == 'any').lower()}; goto e{k}; }}")
        else:
            self.emit(f"std::vector<V> vs{k};")

            def add(t):
                self.emit(f"vs{k}.push_back({self.expr(n.elt)});")
        fn, line = self.fn_id(self.qualname("<genexpr>"), n.lineno), self.f.line

        def around(loop):
            with self.block("try"):
                self.emit(f"Frame fr{k}({fn}); cur_line = file_ | {n.lineno};")
                loop()
            self.emit("catch (PyExc& e) { genexpr_out(e); }")
        self.comp(n, None, add, around)
        self.f.line = line
        if what in ("any", "all"):
            self.emit(f"e{k}:;")
            return self.tmp(f"V::Bool(b{k})")
        return self.tmp(f"{what}(std::move(vs{k}))")

    def comp(self, n, init, add, around=None):
        s = self.mod.scopes[n]
        t = init and self.tmp(init)
        first = self.tmp(self.first_iter(n))
        old = self.scope
        with self.block():
            self.declare(s)
            self.scope = s
            sure = set(self.f.sure)
            self.comp_loops(n.generators, 0, first, lambda: add(t), around)
            self.f.sure = sure
            self.scope = old
        return t

    def comp_loops(self, gens, i, it, body, around=None):
        if i == len(gens):
            body()
            return
        g = gens[i]

        def one(x):
            self.assign(g.target, x)
            for c in g.ifs:
                self.emit(f"if (!{self.cond(c)}) continue;")
            self.comp_loops(gens, i + 1, None, body)
        if g.is_async:
            self.async_loop(it or self.tmp(f"async_iter({self.expr(g.iter)})"), one)
            return
        f = f"it{self.uid()}"
        self.for_iter(f, lambda: it or self.expr(g.iter))
        x = f"x{self.uid()}"

        def loop():
            self.emit(f"V {x};")
            with self.block(f"while ({f}.next({x}))"):
                one(x)
        around(loop) if around else loop()

    def x_ListComp(self, n):
        return self.comp(n, "list({})", lambda t: self.emit(f"{t}.as<ListObj>()->v.push_back({self.expr(n.elt)});"))

    def x_SetComp(self, n):
        return self.comp(n, "set_()", lambda t: self.emit(f"{t}.as<SetObj>()->add({self.expr(n.elt)});"))

    def x_DictComp(self, n):
        def add(t):
            k, v = self.operands([n.key, n.value])
            self.emit(f"{t}.as<DictObj>()->put({k}, {v});")
        return self.comp(n, "dict()", add)

    def x_GeneratorExp(self, n):
        first = self.tmp(self.first_iter(n) if n.generators[0].is_async else f"iter({self.first_iter(n)})")
        s = self.mod.scopes[n]

        def body():
            self.comp_loops(n.generators, 0, "p_iter", lambda: self.emit(f"co_yield {self.own_value(self.expr(n.elt))};"))
        self.function(s, "genexpr", ["p_iter"], body)
        free = [self.cell_ref(d, x) for d, x in s.free]
        return self.tmp(f"mkgen(f{s.uid}_genexpr({self.cell_array(free)}, &{first}), \"<genexpr>\", {s.kind_of_gen | (8 if s.kind_of_gen == 1 else 0)}, fn_ + {self.last_fn}, file_ | {n.lineno})")

    def cell_array(self, cells):
        if not cells:
            return "nullptr"
        c = f"cs{self.uid()}"
        self.emit(f"const Cell {c}[] = {{{', '.join(cells)}}};")
        return c

    def x_Lambda(self, n):
        return self.make_function(n, "<lambda>", lambda: self.emit(f"{self.ret_kw()} {self.expr(n.body)};"))

    # ---- functions ----
    def cell_ref(self, d, name):
        return self.var(d, name)[2:-1]

    def ret_kw(self):
        return "co_return" if self.f.scope.is_gen else "return"

    def small(self):
        """Is this module compiled for size?"""
        return self.external_module(self.mod) and not self.full_opt

    def declare(self, s):
        """Declare the C++ variables of a function or comprehension scope."""
        plain = [self.var(s, x) for x in s.bound if x not in s.nonlocals and x not in s.globals and x not in s.cells and not (x in s.params and s.kind == "function")]
        copied, self.f.copied = self.f.copied, []
        plain = [p for p, _ in copied] + plain
        if together := (len(plain) > 1 or bool(copied)) and self.small() and not self.f.scope.is_gen:
            k = f"l{self.uid()}_"
            self.emit(f"Locals<{len(plain)}> {k}; V {', '.join(f'&{v} = {k}.v[{i}]' for i, v in enumerate(plain))};")
            for p, i in copied:
                self.emit(f"new (&{p}) V(a_[{i}]);")
        for name in s.bound:
            if name in s.nonlocals or name in s.globals:
                continue
            v = self.var(s, name)
            if name in s.params and s.kind == "function":
                if name in s.cells:
                    self.emit(f"Cell {v[2:-1]}(p_{cname(name)});")
                if not self.can_go(s, name):
                    self.f.sure.add((s, name))
            elif name in s.cells:
                self.emit(f"Cell {v[2:-1]};")
            elif not together:
                self.emit(f"V {v};")

    def annotation(self, e):
        if self.mod.ann == 1:
            return self.const(annotation_text(e))
        if isinstance(e, ast.Starred):
            return self.tmp(f"unpack({self.expr(e.value)}, 1)[0]")
        return self.expr(e)

    def qualname(self, name):
        """The __qualname__ of something called `name` defined here."""
        s = self.scope
        while s.kind in ("comp", "genexp"):
            s = s.parent
        if s.kind == "module" or name in s.globals:
            return name
        return s.qual + (".<locals>." if s.kind == "function" else ".") + name

    def fn_id(self, name, line=1):
        """The number of a function in tracebacks, as a C++ expression."""
        self.functions.append((name, line))
        return f"fn_ + {len(self.functions) - 1}"

    def function(self, s, name, params, body):
        """Emit the C++ function for scope s."""
        old, old_scope = self.f, self.scope
        s.qual = self.qualname({"lambda": "<lambda>", "genexpr": "<genexpr>"}.get(name, name))
        self.f, self.scope = Fn(s), s
        self.f.fn = self.fn_id(s.qual, min([s.node.lineno] + [d.lineno for d in getattr(s.node, "decorator_list", ())]))
        cells = [self.cell_ref(d, x) for d, x in s.free]
        if s.is_gen:
            for i, c in enumerate(cells):
                self.emit(f"Cell {c} = c_[{i}];")
            for i, p in enumerate(params):
                self.emit(f"V {p} = a_[{i}];")
            self.emit("[[maybe_unused]] auto& pr_ = co_await GenHere{};")
            self.show_gc(params, cells)
            if self.tells_locals(s):
                d, given = "V d = dict(); ", list(zip(s.params, params)) + [(x, self.var(d_, x)) for d_, x in s.free]
                self.emit("GenLocals l0_(pr_.locals, [&]() -> V { " + d + " ".join(f"if ({v}.set()) d.as<DictObj>()->put({self.const(n)}, {v});" for n, v in given) + " return d; });")
            self.emit("co_await std::suspend_always{};")
        else:                       # called with the arguments in an array that nobody changes meanwhile, by code that has made the Frame
            for i, c in enumerate(cells):
                self.emit(f"const Cell& {c} = c_[{i}];")
            for i, p in enumerate(params):
                x = s.params[i]
                changes = s.bound[x] > 1 and x not in s.cells
                if changes and self.small():
                    self.f.copied.append((p, i))
                else:
                    self.emit(f"{'V' if changes else 'const V&'} {p} = a_[{i}];")
        self.declare(s)
        if s.is_gen:
            mine = [x for x in s.bound if x not in s.nonlocals and x not in s.globals and x not in s.params]
            self.show_gc([self.var(s, x) for x in mine if x not in s.cells], [self.var(s, x)[2:-1] for x in [*mine, *s.params] if x in s.cells])
        if self.tells_locals(s):
            self.emit("GenLocals lo_(pr_.locals, [&]() -> V {" if s.is_gen else "LocalsBy lo_([&]() -> V {")
            self.emit(f"return {self.local_names()}; }});")
        if name == "lambda":
            self.f.line = s.node.lineno
            self.emit(f"cur_line = file_ | {s.node.lineno};")
        body()
        self.emit(f"{self.ret_kw()} V::Nil();")
        head = f"static {'GenCo' if s.is_gen else 'V'} f{s.uid}_{cname(name)}(const Cell* c_, const V* a_)"
        self.protos.append(head + ";")
        self.bodies.append(head + " {\n" + "\n".join(used_up(self.f.lines) if s.is_gen or not self.small() else dense(used_up(self.f.lines))) + "\n}\n")
        self.last_fn = int(self.f.fn.split()[-1])
        self.f, self.scope = old, old_scope

    def stub(self, n):
        """A library function that nothing names: only its signature is there."""
        a, s = n.args, self.mod.scopes[n]
        pos, b = a.posonlyargs + a.args, lambda x: "true" if x else "false"
        names = [self.mg(p.arg) for p in pos + a.kwonlyargs] + [p.arg for p in (a.vararg, a.kwarg) if p]
        self.infos.append(f"static const int fn_{s.uid}[] = {{{', '.join([self.nid(x) for x in names] + ['0'])}}};")
        self.infos.append(f"static const FuncInfo fi_{s.uid}{{{cstr(n.name)}, fn_{s.uid}, {len(pos)}, {len(a.posonlyargs)}, {len(a.kwonlyargs)}, {b(a.vararg)}, {b(a.kwarg)}, "
                          f"0, {cstr(self.qualname(n.name))}, {'main_name' if self.mod is self.main else cstr(self.shown_name(self.mod))}, file_ | {n.lineno}}};")
        value = lambda d: "V()" if d is None else self.const(d.value) if isinstance(d, ast.Constant) else "V::Nil()"
        return self.tmp(f"mkfunc(&fi_{s.uid}, [](const V*) -> V {{ return left_out({cstr(n.name)}); }}, {{{', '.join(map(value, a.defaults))}}}, {{{', '.join(map(value, a.kw_defaults))}}})")

    def make_function(self, n, name, body):
        a, s = n.args, self.mod.scopes[n]
        defs = self.operands(a.defaults)
        kwd = [self.tmp(self.expr(d)) if d else "V()" for d in a.kw_defaults]
        params = [("p_" if p in s.cells else "v_") + cname(p) for p in s.params]
        cpp = "lambda" if name == "<lambda>" else name
        self.function(s, cpp, params, body)
        fn = f"fn_ + {self.last_fn}"
        pos = a.posonlyargs + a.args
        names = [self.mg(p.arg) for p in pos + a.kwonlyargs]
        info = f"fi_{s.uid}"
        b = lambda x: "true" if x else "false"
        # A plain array: GCC 15 miscompiles static std::vector members here
        self.infos.append(f"static const int fn_{s.uid}[] = {{{', '.join([self.nid(x) for x in names + [p.arg for p in (a.vararg, a.kwarg) if p]] + ['0'])}}};")
        self.infos.append(f"static const FuncInfo {info}{{{cstr(name)}, fn_{s.uid}, {len(pos)}, "
                          f"{len(a.posonlyargs)}, {len(a.kwonlyargs)}, {b(a.vararg)}, {b(a.kwarg)}, {s.kind_of_gen if s.is_gen else 0}, "
                          f"{cstr(s.qual)}, {'main_name' if self.mod is self.main else cstr(self.shown_name(self.mod))}, file_ | {min([n.lineno] + [d.lineno for d in getattr(n, 'decorator_list', [])])}}};")
        # s.params order: positional, keyword-only, *args, **kwargs = runtime slot order
        cells, code = [self.cell_ref(d, x) for d, x in s.free], f"f{s.uid}_{cname(cpp)}"
        if s.is_gen:
            kind = s.kind_of_gen | (8 if s.kind_of_gen == 1 and plain_generator(n) else 0)
            code = f"[](const Cell* c, const V* a) -> V {{ return mkgen(f{s.uid}_{cname(cpp)}(c, a), {cstr(name)}, {kind}, {fn}, file_ | {s.node.lineno}); }}"
        if self.tells_locals(s):
            self.emit(f"code_info({fn}, &{info});")
        f = self.tmp(f"mkfunc(&{info}, {fn}, {code}" + (f", {{{', '.join(cells)}}}, {{{', '.join(defs)}}}, {{{', '.join(kwd)}}})" if cells or defs or kwd else ")"))
        if s.free and not self.mentioned.isdisjoint(("__closure__", "co_freevars")):
            by_name = sorted(zip([x for _, x in s.free], cells))
            self.infos.append(f"static const int free_{s.uid}[] = {{{len(by_name)}{''.join(f', {self.nid(x)}, {cells.index(c)}' for x, c in by_name)}}};")
            self.emit(f"set_closure({f}, free_{s.uid});")
        return f

    def s_FunctionDef(self, n):
        if n in self.dead:
            f = self.stub(n)
            self.store_name(self.mg(n.name), f)
            return
        ann = next((a.annotation for a in n.args.posonlyargs + n.args.args if a.annotation), None)
        for i, d in enumerate(n.decorator_list):     # singledispatch: @f.register reads the first annotation
            if ann and not self.mod.ann and isinstance(d, ast.Attribute) and d.attr == "register":
                n.decorator_list[i] = ast.copy_location(ast.Call(d, [ann], []), d)
        decs = [self.tmp(self.expr(d)) for d in n.decorator_list]
        f = self.make_function(n, n.name, lambda: self.stmts(n.body))
        doc = docstring(n)
        if doc is not None and self.uses_doc:
            self.emit(f"setattr({f}, {self.nid('__doc__')}, {self.const(doc)});")
        if self.mod.ann and annotations(n):
            t = self.tmp("dict()")
            for name, e in annotations(n):
                self.emit(f"{t}.as<DictObj>()->put({self.const(self.mg(name))}, {self.annotation(e)});")
            self.emit(f"setattr({f}, {self.nid('__annotations__')}, {t});")
        if self.mod.ann and hasattr(n, "type_param_names"):
            self.emit(f"setattr({f}, {self.nid('__type_params__')}, {self.expr(n.type_param_names)});")
        for d in reversed(decs):
            f = self.tmp(f"callv({d}, {f})")
        if self.scope.kind == "module" and self.mod.direct.get(n.name) is n:
            self.emit(f"d_{cname(n.name)} = {f}.o; nf_{cname(n.name)} = {f}.as<FuncObj>()->fn;")
        self.store_name(self.mg(n.name), f)

    def s_ClassDef(self, n):
        s = self.mod.scopes[n]
        decs = [self.tmp(self.expr(d)) for d in n.decorator_list]
        bases = self.tmp(self.seq(n.bases), "std::vector<V>")
        kw = self.callbuf([], n.keywords) + ".k"
        ns = f"ns_{s.uid}"
        self.emit(f"AttrMap {ns};")
        if n.bases or n.keywords:
            self.emit(f"prepare_class({cstr(n.name)}, {bases}, {ns}, {kw});")
        cell = None
        if s.class_cell:
            s.cells.add("__class__")
            cell = self.cell_ref(s, "__class__")
            self.emit(f"Cell {cell};")
        self.emit(f"{ns}.put({self.nid('__module__')}, {'str(main_name)' if self.mod is self.main else self.const(self.shown_name(self.mod))});")
        s.qual = self.qualname(n.name)
        self.emit(f"{ns}.put({self.nid('__qualname__')}, {self.const(s.qual)});")
        own = getattr(self.mod, "whole_classes", None)
        if own is None:                                 # set(dir(Empty)): what every class has
            own = self.mod.whole_classes = not self.external_module(self.mod) or any(isinstance(x, ast.Call) and isinstance(x.func, ast.Name) and x.func.id == "dir" for x in walk(self.mod.tree))
        if own:
            self.emit(f"{ns}.put({self.nid('__firstlineno__')}, V::Int({min([n.lineno] + [d.lineno for d in n.decorator_list])}));")
        anns = [st for st in n.body if isinstance(st, ast.AnnAssign) and isinstance(st.target, ast.Name)]
        if anns or self.mod.ann and annotated_inside(n.body):
            d = self.tmp("dict()")
            for st in anns if not self.mod.ann else ():
                self.emit(f"{d}.as<DictObj>()->put({self.const(st.target.id)}, {self.const(annotation_text(st.annotation))});")
            self.emit(f"{ns}.put({self.nid('__annotations__')}, {d});")
        doc = docstring(n)
        if doc is not None and self.uses_doc:
            self.emit(f"{ns}.put({self.nid('__doc__')}, {self.const(doc)});")
        if self.field_docs and (docs := field_docs(n)):
            self.emit(f"keep_field_docs({ns}, {{{', '.join(f'{self.const(k)}, {self.const(v)}' for k, v in docs.items())}}});")
        old_scope, old_cls, old_ctx = self.scope, self.cls, self.f.ctx
        self.scope, self.cls, self.f.ctx = s, n.name, []
        self.stmts(n.body)
        self.scope, self.cls, self.f.ctx = old_scope, old_cls, old_ctx
        if own:
            self.emit(f"{ns}.put({self.nid('__static_attributes__')}, tuple({{{', '.join(self.const(x) for x in s.static)}}}));")
        c = self.tmp(f"make_class({cstr(n.name)}, {bases}, {ns}, {'&' + cell if cell else 'nullptr'}, {kw})")
        for d in reversed(decs):
            c = self.tmp(f"callv({d}, {c})")
        self.store_name(self.mg(n.name), c)

    # ---- statements ----
    def stmts(self, body):
        if len(body) > 40 and self.scope is self.mod.scope and not self.f.ctx and sum(1 for n in body if not isinstance(n, FUNCS + (ast.ClassDef,)) for _ in walk(n)) > 15000:
            return self.long_stmts(body)
        for n in body:
            self.stmt(n)

    def long_stmts(self, body):
        """Thousands of lines of a module, as those written by a program: C++ compilers need far too long for them in one function."""
        while body:
            self.emit("[&]() __attribute__((noinline)) {")
            self.f.ind += 1
            start = len(self.f.lines)
            while body and len(self.f.lines) - start < 400:
                self.stmt(body[0])
                body = body[1:]
            self.f.ind -= 1
            self.emit("}();")

    def stmt(self, n):
        if isinstance(n, (ast.Pass, ast.Global, ast.Nonlocal)):
            return
        m = getattr(self, "s_" + type(n).__name__, None)
        if m is None:
            self.err(self.mod, n, f"{type(n).__name__} is not supported")
        if n.lineno != self.f.line or not isinstance(n, (ast.Return, ast.Expr)):
            self.f.line = n.lineno
            self.emit(f"cur_line = file_ | {n.lineno};")
        # Each statement gets its own block so temporaries die as early as in Python
        with self.block():
            m(n)

    def nested(self, body):
        """Statements that may not execute: names they bind are not certainly bound afterwards."""
        sure = set(self.f.sure)
        self.stmts(body)
        after, self.f.sure = self.f.sure, sure
        return after

    def s_Expr(self, n):
        if isinstance(n.value, ast.Constant):
            return
        v = self.expr(n.value)
        if isinstance(n.value, ast.Name):    # may still raise NameError
            self.emit(f"(void){v};")

    def s_Assign(self, n):
        t = n.targets[0]
        if len(n.targets) == 1 and isinstance(t, (ast.Tuple, ast.List)) and isinstance(n.value, (ast.Tuple, ast.List)) \
                and len(t.elts) == len(n.value.elts) and not any(isinstance(e, ast.Starred) for e in t.elts + n.value.elts):
            vals = [self.tmp(self.expr(e)) for e in n.value.elts]
            for e, v in zip(t.elts, vals):
                self.assign(e, v)
            return
        if len(n.targets) == 1 and (a := self.of_dict(t)) is not None and isinstance(n.value, ast.Call) and not n.value.args and not n.value.keywords and isinstance(n.value.func, ast.Attribute) \
                and n.value.func.attr == "copy" and (b := self.of_dict(n.value.func.value)) is not None and self.simple(a) and self.simple(b):
            b, a = self.operands([b, a])
            self.emit(f"own_same({a}, {b});")
            return
        v = self.expr(n.value)
        if len(n.targets) > 1 or not isinstance(t, ast.Name):
            v = self.tmp(v)
        for t in n.targets:
            self.assign(t, v)

    def assign(self, t, v):
        if isinstance(t, ast.Name):
            self.store_name(self.mg(t.id), v)
        elif isinstance(t, ast.Attribute):
            self.emit(f"setattr({self.expr(t.value)}, {self.nid(self.mg(t.attr))}, {v}, {self.site()});")
        elif isinstance(t, ast.Subscript):
            x = self.of_dict(t.value)
            a, b = self.operands([x or t.value, t.slice])
            self.emit(f"{'own_set' if x else 'setitem'}({a}, {b}, {v});")
        elif isinstance(t, (ast.Tuple, ast.List)):
            star = [i for i, e in enumerate(t.elts) if isinstance(e, ast.Starred)]
            if t.elts and all(isinstance(e, ast.Name) and self.lvalue(self.mg(e.id)) for e in t.elts):
                self.emit(f"unpack_into({v}, {', '.join(self.lvalue(self.mg(e.id)) for e in t.elts)});")
                for e in t.elts:
                    d = resolve(self.scope, self.mg(e.id))
                    if d is not None and not self.can_go(d, self.mg(e.id)):
                        self.f.sure.add((d, self.mg(e.id)))
                return
            if star:
                u = self.tmp(f"unpack_star({v}, {star[0]}, {len(t.elts) - star[0] - 1})", "auto")
            else:
                u = self.tmp(f"Unpack<{len(t.elts)}>({v})", "auto")
            for i, e in enumerate(t.elts):
                self.assign(e.value if isinstance(e, ast.Starred) else e, f"{u}[{i}]")
        else:
            self.err(self.mod, t, "unsupported assignment target")

    def s_AnnAssign(self, n):
        if n.value:
            self.assign(n.target, self.tmp(self.expr(n.value)))
        kind = self.scope.kind
        if self.mod.ann and kind in ("module", "class"):
            e = self.annotation(n.annotation)
            if isinstance(n.target, ast.Name):
                d = self.gvar("__annotations__") if kind == "module" else f"(*ns_{self.scope.uid}.get({self.nid('__annotations__')}))"
                self.emit(f"{d}.as<DictObj>()->put({self.const(self.mg(n.target.id))}, {e});")

    def s_AugAssign(self, n):
        t, op = n.target, type(n.op)

        def apply(lv, v):
            self.emit(f"iadd({lv}, {v});" if op is ast.Add else f"iop({OPS[op]}, {lv}, {v});")
        if isinstance(t, ast.Name):
            name = self.mg(t.id)
            lv = self.lvalue(name)
            cur = self.load_name(name)
            if lv is None:
                tv = self.tmp(cur)
                apply(tv, self.expr(n.value))
                self.store_name(name, tv)
            else:
                if cur != lv:
                    self.emit(f"(void){cur};")
                d = resolve(self.scope, name)
                hidden = d is not None and name not in d.cells        # only this function can change it
                if self.simple(n.value) or (hidden and not any(isinstance(x, ast.NamedExpr) for x in walk(n.value))):
                    apply(lv, self.expr(n.value))
                else:
                    old = self.tmp(lv)
                    v = self.tmp(self.expr(n.value))
                    self.emit(f"iop_at({OPS[op]}, {lv}, {old}, {v});")
        elif isinstance(t, ast.Attribute):
            o, i = self.tmp(self.expr(t.value)), self.nid(self.mg(t.attr))
            tv = self.tmp(f"getattr({o}, {i}, {self.site()})")
            apply(tv, self.expr(n.value))
            self.emit(f"setattr({o}, {i}, {tv}, {self.site()});")
        else:
            o, k = self.tmp(self.expr(t.value)), self.tmp(self.expr(t.slice))
            if self.f.near:
                tv = f"t{self.uid()}"
                self.emit(f"V {tv}; if (!item_near({o}, {k}, {tv}, {self.near_place()};")
            else:
                tv = self.tmp(f"getitem({o}, {k})")
            apply(tv, self.expr(n.value))
            self.emit(f"setitem({o}, {k}, {tv});")

    def s_Delete(self, n):
        for t in n.targets:
            if isinstance(t, ast.Name):
                name = self.mg(t.id)
                cur, lv = self.load_name(name), self.lvalue(name)
                self.emit(f"{cur};")
                self.emit(f"{lv} = V();" if lv else f"ns_{self.scope.uid}.erase({self.nid(name)});")
            elif isinstance(t, ast.Attribute):
                self.emit(f"delattr({self.expr(t.value)}, {self.nid(self.mg(t.attr))});")
            elif isinstance(t, ast.Subscript):
                x = self.of_dict(t.value)
                a, b = self.operands([x or t.value, t.slice])
                self.emit(f"{'own_del' if x else 'delitem'}({a}, {b});")
            else:
                for e in t.elts:
                    self.s_Delete(ast.Delete([e]))

    def s_If(self, n):
        if is_type_checking(n.test):
            self.stmts(n.orelse)
            return
        c = self.cond(n.test)
        with self.block(f"if ({c})"):
            a = self.nested(n.body)
        if n.orelse:
            with self.block("else"):
                b = self.nested(n.orelse)
            self.f.sure |= a & b

    # Control flow context: ("loop", break flag or None) or ("fin", id, set of exit codes used)
    def jump(self, kind, val=None):
        """Emit return/break/continue, routing through enclosing finally/with blocks."""
        for c in reversed(self.f.ctx):
            if c[0] == "fin":
                code = {"return": 1, "break": 2, "continue": 3}[kind]
                c[2].add(code)
                if val:
                    self.emit(f"r_{c[1]} = {val};")
                self.emit(f"fl_{c[1]} = {code};")
                self.emit(f"goto fin_{c[1]};")
                return
            if kind != "return":
                if kind == "break" and c[1]:
                    self.emit(f"{c[1]} = true;")
                self.emit(kind + ";")
                return
        self.emit(f"{self.ret_kw()} {val};")

    def plain_getattr(self, c):
        """getattr(object, name), the builtin."""
        return isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == "getattr" and len(c.args) == 2 and not c.keywords and not any(isinstance(a, ast.Starred) for a in c.args) \
            and "getattr" not in self.attr_stores and resolve(self.scope, "getattr") is None and "getattr" not in self.mod.scope.bound and "getattr" not in self.mod.spelled

    def s_Return(self, n):
        c = n.value
        if self.plain_getattr(c) and (self.f.near or self.f.near is False and self.f.ctx and self.f.ctx[-1][0] == "fin" or self.in_getattr()):
            a, b = self.operands(c.args)
            if self.f.near is None:
                self.emit(f"return getattr_tail({a}, name_id({b}));")
                return
            t = f"t{self.uid()}"
            if self.f.near:
                self.emit(f"V {t}; if (!getattr_near({a}, name_id({b}), {t}, {self.near_place()};")
            else:
                k = self.f.ctx[-1][1]
                self.f.ctx[-1][2].add(0)                # its label is needed
                self.emit(f"V {t}; if (!getattr_near({a}, name_id({b}), {t}, ex_{k}, ln_{k}, {self.f.fn})) goto fin_{k};")
            self.jump("return", t)
            return
        self.jump("return", self.expr(n.value) if n.value else "V::Nil()")

    def s_Break(self, n):
        self.jump("break")

    def s_Continue(self, n):
        self.jump("continue")

    def loop(self, n, run):
        flag = None
        if n.orelse:
            flag = f"brk{self.uid()}"
            self.emit(f"bool {flag} = false;")
        self.f.ctx.append(("loop", flag))
        run()
        self.f.ctx.pop()
        if n.orelse:
            with self.block(f"if (!{flag})"):
                self.nested(n.orelse)

    def tick(self):
        """In a program with threads, every loop lets the others run now and then."""
        if "_thread" in self.modules:
            self.emit("tick();")

    def s_While(self, n):
        def run():
            with self.block("for (;;)"):
                self.tick()
                c = self.cond(n.test)
                if c != "true":
                    self.emit(f"if (!({c})) break;")
                self.nested(n.body)
        self.loop(n, run)

    def loop_range(self, n):
        """Arguments of ForIter for a call of the builtin range()."""
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "range" and 1 <= len(n.args) <= 3 \
                and not n.keywords and not any(isinstance(a, ast.Starred) for a in n.args) \
                and resolve(self.scope, "range") is None and "range" not in self.mod.scope.bound | self.mod.spelled.keys() and "range" not in self.attr_stores:
            f = self.expr(n.func)
            return f"{f}, {{{', '.join(self.operands(n.args))}}}"
        return None

    def for_iter(self, name, make):
        if self.f.scope.is_gen:
            self.emit(f"ForIter {name};")
            v = self.apart(make, lambda v: f"{name}.start({v});")
            if v:
                self.f.lines[-1] = self.f.lines[-1][:-1] + f"({v});"
            self.show_gc([name + ".src"])
        else:
            self.emit(f"ForIter {name}({make()});")

    def s_For(self, n):
        it = f"it{self.uid()}"
        self.for_iter(it, lambda: self.loop_range(n.iter) or self.expr(n.iter))
        lv = self.lvalue(self.mg(n.target.id)) if isinstance(n.target, ast.Name) else None

        def run():
            x = lv
            if x is None:
                x = f"x{self.uid()}"
                self.emit(f"V {x};")
            with self.block(f"while ({it}.next({x}))"):
                self.tick()
                sure = set(self.f.sure)
                if lv is None:
                    self.assign(n.target, x)
                else:
                    d = resolve(self.scope, self.mg(n.target.id))
                    if d is not None and not self.can_go(d, self.mg(n.target.id)):
                        self.f.sure.add((d, self.mg(n.target.id)))
                self.stmts(n.body)
                self.f.sure = sure
        self.loop(n, run)

    def s_Assert(self, n):
        with self.block(f"if (!{self.cond(n.test)})"):
            m = self.expr(n.msg) if n.msg else None
            self.emit(f"raise_stmt(callv(E_AssertionError{', ' + m if m else ''}));")

    def near_place(self):
        k = self.f.near
        self.f.near_used.add(k)
        return f"ex_{k}, ln_{k}, {self.f.fn})) goto near_{k}"

    @contextlib.contextmanager
    def near(self, k):
        old, self.f.near = self.f.near, k
        try:
            yield
        finally:
            self.f.near = old

    def in_soft(self, *names):
        """In a method of these, where nothing is left to do before the function ends: see Soft in the runtime."""
        return self.at_end() and self.scope.node.name in names

    def at_end(self):
        s = self.scope
        return self.f.near is None and s.kind == "function" and isinstance(s.node, ast.FunctionDef) and not s.is_gen and not any(c[0] == "fin" for c in self.f.ctx)

    def in_getattr(self):
        return self.in_soft("__getattr__", "__getitem__", "__getattribute__")

    def s_Raise(self, n):
        if n.exc is None:
            self.emit("reraise();")
        elif not n.cause and self.f.near:
            self.emit(f"if (!raise_near({self.expr(n.exc)}, {self.near_place()};")
        elif not n.cause and self.at_end():
            t = self.expr(n.exc)
            if not re.fullmatch(r"t\d+", t):            # raise_soft wants the only reference
                t = self.tmp(t)
            self.emit(f"return raise_soft(std::move({t}));")
        elif n.cause:
            a, b = self.operands([n.exc, n.cause])
            self.emit(f"raise_from({a}, {b});")
        else:
            self.emit(f"raise_stmt({self.expr(n.exc)});")

    def protected(self, body, cleanup):
        """Run body; then cleanup(k) on every exit path; then resume the pending exit."""
        k = self.uid()
        self.emit(f"int fl_{k} = 0; V r_{k}, ex_{k}; int ln_{k} = 0;")
        ctx = ("fin", k, set())
        self.f.ctx.append(ctx)
        with self.block("try"), self.near(False):
            body()
        self.emit(f"catch (PyExc& e) {{ ex_{k} = caught(e, {self.f.fn}); ln_{k} = e.line; }}")
        self.f.ctx.pop()
        self.emit(f"fin_{k}:;" if ctx[2] else ";")
        with self.block():
            cleanup(k)
        for code, kind in ((1, "return"), (2, "break"), (3, "continue")):
            if code in ctx[2]:
                with self.block(f"if (fl_{k} == {code})"):
                    self.jump(kind, f"r_{k}" if code == 1 else None)

    def s_Try(self, n):
        if not n.finalbody:
            self.handlers(n)
            return

        def cleanup(k):
            self.emit(f"ExcScope fs_{k}(ex_{k}.set() ? ex_{k} : current_exc());")
            self.stmts(n.finalbody)
            self.emit(f"if (ex_{k}.set()) {{ {f'if (soft_again(ex_{k}, ln_{k})) return V(); ' if self.in_getattr() else ''}throw PyExc(ex_{k}, ln_{k}); }}")
        self.protected(lambda: self.handlers(n) if n.handlers else self.nested(n.body), cleanup)

    s_TryStar = s_Try

    def try_star(self, n):
        """except*: class _Star of pylib/_exceptiongroup.py splits the group and puts together what is left."""
        k = self.uid()
        self.emit(f"V ex_{k}; int ln_{k} = 0;")
        with self.block("try"), self.near(False):
            self.nested(n.body)
        self.emit(f"catch (PyExc& e) {{ ex_{k} = caught(e, {self.f.fn}); ln_{k} = e.line; }}")
        with self.block(f"if (ex_{k}.set())"):
            self.emit(f"ExcScope sc_{k}(ex_{k});")
            star = self.tmp(f"callv(getattr({self.modref('_exceptiongroup')}, {self.nid('_Star')}), ex_{k})")
            for h in n.handlers:
                with self.block():
                    t = self.expr(h.type)
                    m = self.tmp(f"callm({star}, {self.nid('_match_')}, {t})")
                    x = self.uid()
                    with self.block(f"if (!{m}.none())"):
                        self.emit(f"V ex_{x};")
                        with self.block("try"), self.near(False):
                            self.emit(f"ExcScope sc_{x}({m});")
                            sure = set(self.f.sure)
                            if h.name:
                                self.store_name(self.mg(h.name), m)
                                self.forget(self.mg(h.name))
                            self.stmts(h.body)
                            self.f.sure = sure
                        self.emit(f"catch (PyExc& e) {{ ex_{x} = caught(e, {self.f.fn}); }}")
                        self.emit(f"if (ex_{x}.set()) callm({star}, {self.nid('_raised_')}, ex_{x}, V::Bool(bare_raise(ex_{x})));")
            left = self.tmp(f"callm({star}, {self.nid('_finish_')})")
            self.emit(f"if (!{left}.none()) throw PyExc({left}, ln_{k});")
        if n.orelse:
            with self.block("else"):
                self.nested(n.orelse)

    def forget(self, name):
        """`except ... as name`: the name goes away however the block is left."""
        lv, k = self.lvalue(name), self.uid()
        self.emit(f"Forget fg_{k}{{{lv}}};" if lv else f"ForgetAttr fg_{k}{{ns_{self.scope.uid}, {self.nid(name)}}};")

    def handlers(self, n):
        if isinstance(n, getattr(ast, "TryStar", ())):
            self.try_star(n)
        else:
            self.try_except(n)

    def asks_attribute(self, n):
        """The call in `try: ... getattr(object, name)` / `except AttributeError:` with a handler that cannot tell whether an exception was made."""
        st, h = n.body[0], n.handlers[0]
        if len(n.body) > 1 or n.orelse or h.name or not isinstance(st, (ast.Return, ast.Assign, ast.Expr)) or not isinstance(h.type, ast.Name) or h.type.id != "AttributeError":
            return None
        for name in ("getattr", "AttributeError"):
            if resolve(self.scope, name) is not None or name in self.mod.scope.bound or name in self.mod.spelled:
                return None
        c = st.value
        if not isinstance(c, ast.Call) or not isinstance(c.func, ast.Name) or c.func.id != "getattr" or "getattr" in self.attr_stores or len(c.args) != 2 or c.keywords or any(isinstance(a, ast.Starred) for a in c.args):
            return None
        b = h.body[0]
        if len(h.body) == 1 and (isinstance(b, (ast.Pass, ast.Continue, ast.Break)) or isinstance(b, (ast.Return, ast.Assign)) and isinstance(b.value, (ast.Constant, ast.Name, type(None)))
                                 and (isinstance(b, ast.Return) or all(isinstance(t, ast.Name) for t in b.targets))):
            return c
        return None

    def try_except(self, n):
        k = self.uid()
        ask = self.asks_attribute(n)
        self.emit(f"V ex_{k}; int ln_{k} = 0;" + (f" bool no_{k} = false;" if ask else ""))
        with self.block("try"), self.near(k):
            if ask:
                o, name = self.operands(ask.args)
                t = f"t{self.uid()}"
                self.emit(f"V {t}; if (!find_attr({o}, name_id({name}), {t})) no_{k} = true;")
                with self.block("else"):
                    st = copy.copy(n.body[0])
                    st.value = ast.copy_location(Ready(t), ask)
                    self.nested([st])
            else:
                old, self.f.near_call = self.f.near_call, n.body[0].value if len(n.body) == 1 and isinstance(n.body[0], (ast.Expr, ast.Assign, ast.Return)) and isinstance(n.body[0].value, ast.Call) else None
                self.nested(n.body)
                self.f.near_call = old
        self.emit(f"catch (PyExc& e) {{ ex_{k} = caught(e, {self.f.fn}); ln_{k} = e.line; }}")
        if k in self.f.near_used:
            self.emit(f"near_{k}:;")
        if ask:
            with self.block(f"if (no_{k})"):
                self.nested(n.handlers[0].body)
        with self.block(f"if (ex_{k}.set())"):
            self.emit(f"ExcScope sc_{k}(ex_{k}); bool hd_{k} = false;")
            for h in n.handlers:
                self.emit(f"if (!hd_{k}) {{")
                self.f.ind += 1
                c = f"exc_match(ex_{k}, {self.expr(h.type)})" if h.type else "true"
                with self.block(f"if ({c})"):
                    self.emit(f"hd_{k} = true;")
                    sure = set(self.f.sure)
                    if h.name:
                        self.store_name(self.mg(h.name), f"ex_{k}")
                        self.forget(self.mg(h.name))
                    self.stmts(h.body)
                    self.f.sure = sure
                self.f.ind -= 1
                self.emit("}")
            self.emit(f"if (!hd_{k}) throw PyExc(ex_{k}, ln_{k});")
        if n.orelse:
            with self.block("else"):
                self.nested(n.orelse)

    def s_AsyncWith(self, n):
        self.s_With(n, 0, True)

    def s_With(self, n, i=0, is_async=False):
        item = n.items[i]
        cm = self.tmp(self.expr(item.context_expr))
        if is_async:
            en = self.delegate(f"async_enter({cm})")
            self.show_gc([cm, en])
        else:
            xm = self.tmp(f"exit_of({cm})", "Meth")
            en = self.tmp(f"callm({cm}, {self.nid('__enter__')})")
            self.show_gc([cm, f"{xm}.f", en])

        def leave(t, v):
            return self.delegate(f"async_exit({cm}, {t}, {v}, {'Nil_' if v == 'Nil_' else f'traceback_of({v})'})") if is_async else f"callmm({xm}, {cm}, {t}, {v}, {'Nil_' if v == 'Nil_' else f'traceback_of({v})'})"

        def body():
            sure = set(self.f.sure)
            if item.optional_vars:
                self.assign(item.optional_vars, en)
            if i + 1 < len(n.items):
                with self.block():
                    self.s_With(n, i + 1, is_async)
            else:
                self.stmts(n.body)
            self.f.sure = sure

        def cleanup(k):
            with self.block(f"if (ex_{k}.set())"):
                self.emit(f"ExcScope sc(ex_{k});")
                self.emit(f"if (!truth({leave(f'type_of(ex_{k})', f'ex_{k}')})) throw PyExc(ex_{k}, ln_{k});")
            with self.block("else"):
                v = leave("Nil_", "Nil_")
                self.emit(f"{v};" if not is_async else "")
        self.protected(body, cleanup)

    # ---- imports ----
    def shown_name(self, m):
        """What __module__ says: _pydatetime, for one, sets its __name__ to 'datetime'."""
        for st in m.tree.body[:12]:
            if isinstance(st, ast.Assign) and isinstance(st.value, ast.Constant) and ast.unparse(st.targets[0]) == "__name__":
                return st.value.value
        return self.modname(m)

    def modname(self, m):
        return "__main__" if m is self.main else m.name

    def modref(self, name):
        return f"native_module({cstr(name)})" if self.native(name) and name not in self.modules \
            else f"{self.imp(self.modules[name])}()"

    def import_module(self, name):
        parts = name.split(".")
        if not self.is_stdlib(self.mod) and name in self.modules:
            self.emit(f"halt({self.nid(name)});")
        top = self.tmp(self.modref(parts[0]))
        cur = top
        for i in range(1, len(parts)):
            sub = self.tmp(self.modref(".".join(parts[:i + 1])))
            cur = sub
        return top, cur

    def missing(self, n):
        name = getattr(n, "viper_missing", None)
        if name:
            why, parts = "", name.split(".")
            for i in range(1, len(parts) + 1):          # the first part that is not there
                part = ".".join(parts[:i])
                if i == 1 and self.closed(part) or not (self.installed(part) if i == 1 else self.find(part)):
                    above = ".".join(parts[:i - 1])
                    if above in self.modules and not self.modules[above].is_pkg or above in NATIVE_MODULES or above in sys.stdlib_module_names and importlib.util.find_spec(above).submodule_search_locations is None:
                        why = f"; '{above}' is not a package"
                    name = part
                    break
            self.emit(f"no_module({cstr(name)}{', ' + cstr(why) if why else ''});")
        return name

    def s_Import(self, n):
        if self.missing(n):
            return
        for a in n.names:
            if a.name in getattr(n, "viper_absent", ()):
                top = a.name.split(".")[0]
                t = self.tmp(f"absent({cstr(a.name if a.asname else top)})") if a.asname or top not in self.modules else self.tmp(self.modref(top))
                self.store_name(self.mg(a.asname or top), t)
                continue
            top, leaf = self.import_module(a.name)
            self.store_name(self.mg(a.asname or a.name.split(".")[0]), self.tmp(f"imported({leaf if a.asname else top})"))

    def s_ImportFrom(self, n):
        if self.missing(n):
            return
        name = self.absname(self.mod, n)
        if name in getattr(n, "viper_absent", ()):
            for a in n.names:
                if a.name != "*":
                    self.store_name(self.mg(a.asname or a.name), self.tmp(f"absent({cstr(f'{name}.{a.name}')})"))
            return
        if name == "__future__":
            for a in n.names:
                self.store_name(a.asname or a.name, "Nil_")
            return
        _, m = self.import_module(name)
        names = [(a.name, a.asname or a.name) for a in n.names]
        if names[0][0] == "*":
            sure_names = self.star_names(self.mod, n)
            for x in sure_names:
                sub, before = f"{name}.{x}", set(self.f.sure)
                if sub in self.modules:
                    self.emit(f"{{ V o; if (!try_getattr({m}, {self.nid(x)}, o)) {self.modref(sub)}; }}")
                t = f"t{self.uid()}"
                self.emit(f"V {t};")
                test = "" if getattr(n, "viper_sure", True) else f"star_has({m}, {self.nid(x)}) && "
                with self.block(f"if ({test}(try_getattr({m}, {self.nid(x)}, {t}) || from_replaced({m}, {self.nid(x)}, {t})))"):
                    self.store_name(x, t)
                self.f.sure = before                # a name can be missing
            if not getattr(n, "viper_sure", True):
                self.emit(f"star_rest({m}, {self.modref(self.mod.name)});")
            return
        for src, dst in names:
            sub = f"{name}.{src}"
            if self.there(sub):
                halt = f"halt({self.nid(sub)}), " if not self.is_stdlib(self.mod) and sub in self.modules else ""
                self.emit(f"{{ V o; if (!try_getattr({m}, {self.nid(src)}, o)) {halt}{self.modref(sub)}; }}")
            t = f"t{self.uid()}"
            self.emit(f"V {t};")
            fail = f"no_name({m}, {self.nid(src)});"
            if self.there(sub):                         # being imported right now: not an attribute yet
                fail = f"{t} = {self.modref(sub)};"
            self.emit(f"if (!try_getattr({m}, {self.nid(src)}, {t}) && !from_replaced({m}, {self.nid(src)}, {t})) {fail}")
            self.store_name(self.mg(dst), t)

    # ---- match ----
    def s_Match(self, n):
        subj = self.tmp(self.expr(n.subject))
        done = self.tmp("false", "bool")
        for c in n.cases:
            with self.block(f"if (!{done})"):
                sure = set(self.f.sure)
                ok = self.tmp("true", "bool")
                self.captures, at = {}, len(self.f.lines)        # names are bound only once the whole pattern matches
                self.pattern(c.pattern, subj, ok)
                if self.captures:
                    self.f.lines.insert(at, "    " * self.f.ind + f"V {', '.join(self.captures.values())};")
                if c.guard or self.captures:
                    with self.block(f"if ({ok})"):
                        for name, x in self.captures.items():
                            self.store_name(name, x)
                        if c.guard:
                            self.emit(f"{ok} = {self.cond(c.guard)};")
                with self.block(f"if ({ok})"):
                    self.emit(f"{done} = true;")
                    self.stmts(c.body)
                self.f.sure = sure

    def captured(self, name, v, ok):
        x = self.captures.setdefault(self.mg(name), f"t{self.uid()}")
        self.emit(f"if ({ok}) {x} = {v};")

    def test(self, ok, code):
        self.emit(f"if ({ok}) {ok} = {code};")

    def pattern(self, p, v, ok):
        """Clear `ok` if the pattern does not match; bind captures as it goes."""
        if isinstance(p, ast.MatchValue):
            with self.block(f"if ({ok})"):
                self.emit(f"{ok} = eq({v}, {self.expr(p.value)});")
        elif isinstance(p, ast.MatchSingleton):
            self.test(ok, f"is_({v}, {self.const(p.value)})")
        elif isinstance(p, ast.MatchAs):
            if p.pattern:
                self.pattern(p.pattern, v, ok)
            if p.name:
                self.captured(p.name, v, ok)
        elif isinstance(p, ast.MatchOr):
            r = self.tmp("false", "bool")
            for q in p.patterns:
                with self.block(f"if ({ok} && !{r})"):
                    o = self.tmp("true", "bool")
                    self.pattern(q, v, o)
                    self.emit(f"{r} = {o};")
            self.test(ok, r)
        elif isinstance(p, ast.MatchSequence):
            star = [i for i, q in enumerate(p.patterns) if isinstance(q, ast.MatchStar)]
            k = len(p.patterns)
            count = "" if star and k == 1 else f" && len({v}) {'>=' if star else '=='} {k - len(star)}"
            self.test(ok, f"is_seq({v}){count}")
            wild = [isinstance(q, ast.MatchStar if i in star else ast.MatchAs) and q.name is None and getattr(q, "pattern", None) is None for i, q in enumerate(p.patterns)]
            if all(wild):
                return
            with self.block(f"if ({ok})"):
                if star and wild[star[0]]:          # nothing is unpacked: the others are asked for by index
                    for i, q in enumerate(p.patterns):
                        if not wild[i]:
                            x = f"t{self.uid()}"
                            self.emit(f"V {x}; if ({ok}) {x} = getitem({v}, V::Int({i if i < star[0] else f'len({v}) - {k - i}'}));")
                            self.pattern(q, x, ok)
                    return
                u = self.tmp(f"unpack_star({v}, {star[0]}, {k - star[0] - 1})" if star else f"to_vec({v})", "auto")
                for i, q in enumerate(p.patterns):
                    if isinstance(q, ast.MatchStar):
                        if q.name:
                            self.captured(q.name, f"{u}[{i}]", ok)
                    else:
                        self.pattern(q, f"{u}[{i}]", ok)
        elif isinstance(p, ast.MatchMapping):
            self.test(ok, f"is_map({v})" + (f" && len({v}) >= {len(p.keys)}" if p.keys else ""))
            with self.block(f"if ({ok})"):
                keys, found = [self.tmp(self.expr(k)) for k in p.keys], []
                for i, k in enumerate(keys):
                    found.append(x := f"t{self.uid()}")
                    self.emit(f"V {x};")
                    if i and not all(isinstance(q, ast.Constant) for q in p.keys):
                        self.emit(f"if ({ok}) match_same_key({k}, {{{', '.join(keys[:i])}}});")
                    self.test(ok, f"map_get({v}, {k}, {x})")
                for x, q in zip(found, p.patterns):
                    self.pattern(q, x, ok)
                if p.rest:
                    self.captured(p.rest, f"map_rest({v}, {{{', '.join(keys)}}})", ok)
        elif isinstance(p, ast.MatchClass):
            with self.block(f"if ({ok})"):
                c = self.tmp(self.expr(p.cls))
                self.emit(f"{ok} = match_class({v}, {c});")
                a, found = "Nil_", []
                if p.patterns:
                    a = f"t{self.uid()}"
                    self.emit(f"V {a}; if ({ok}) {a} = match_args({c}, {len(p.patterns)});")
                for i in range(len(p.patterns)):
                    found.append(x := f"t{self.uid()}")
                    self.emit(f"V {x};")
                    self.test(ok, f"match_arg({v}, {c}, {a}, {i}, {x})")
                for name in p.kwd_attrs:
                    found.append(x := f"t{self.uid()}")
                    self.emit(f"V {x};")
                    self.test(ok, f"match_attr({v}, {c}, {a}, {len(p.patterns)}, {self.nid(name)}, {x})")
                for x, q in zip(found, p.patterns + p.kwd_patterns):
                    self.pattern(q, x, ok)
        else:
            self.err(self.mod, p, f"{type(p).__name__} is not supported")

    # ---- driver ----
    def compile_module(self, m):
        """Generate the C++ translation unit of one module. It depends on nothing outside it, so builds can cache it."""
        self.mod, self.cls, self.n = m, None, m.uids
        self.consts, self.const_lines, self.name_ids, self.key_lists = {}, [], {}, {}
        self.protos, self.bodies, self.infos, self.builtins_used = [], [], [], set()
        m.direct = {st.name: st for st in m.tree.body
                    if isinstance(st, ast.FunctionDef) and not st.decorator_list and m.scope.bound.get(st.name) == 1
                    and not (st.args.posonlyargs or st.args.kwonlyargs or st.args.vararg or st.args.kwarg)
                    and not m.scopes[st].is_gen}
        self.f, self.scope = Fn(m.scope), m.scope
        self.functions = []
        self.f.fn = self.fn_id("<module>")
        self.emit(f"{self.gvar('__name__')} = {'str(main_name)' if m is self.main else self.const(self.modname(m))};")
        if m is self.main:
            self.emit(f"{self.gvar('__spec__')} = V::Nil();")
        elif m in self.with_spec:
            self.emit(f"{self.gvar('__spec__')} = callv(getattr({self.imp(self.modules['importlib.util'])}(), intern(\"find_spec\")), {self.const(m.name)});")
        self.emit(f"{self.gvar('__package__')} = {self.const(None if m is self.main else m.package)};")
        where = m.name.replace(".", "/") + ("/__init__.py" if m.is_pkg else ".py") if m is not self.main else m.path.name
        if not (m.path.is_relative_to(PYLIB) and m.name in sys.builtin_module_names):
            self.emit(f"{self.gvar('__file__')} = {'V::Nil()' if m.is_pkg and not m.path.is_file() else f'virtual_path({cstr(where)})'};")
        if m.is_pkg and not (m.path.is_relative_to(PYLIB) and m.name.split(".")[0] in sys.stdlib_module_names and (s := importlib.util.find_spec(m.name)) and s.submodule_search_locations is None):      # os is one file in CPython
            self.emit(f"{self.gvar('__path__')} = list({{virtual_path({cstr(where.rpartition('/')[0])})}});")
        shown = self.uses_doc or any(isinstance(x, ast.Name) and x.id == "__doc__" for x in walk(m.tree))
        self.emit(f"{self.gvar('__doc__')} = {self.const(docstring(m.tree) if shown else None)};")
        if "__annotations__" in m.scope.bound:
            self.emit(f"{self.gvar('__annotations__')} = dict();")
        self.stmts(m.tree.body)
        if m.path.is_relative_to(PYLIB):
            c = self.written_in_c(m.name)
            for st in m.tree.body:
                if isinstance(st, ast.FunctionDef) and st.name in m.scope.bound and not st.decorator_list and (c is None or st.name in c):
                    self.emit(f"c_function({self.gvar(st.name)});")
        for name in m.scope.bound:
            self.protos.append(f"static V {self.gvar(name)};" + (f" static const void* d_{cname(name)}; static int nf_{cname(name)};" if name in m.direct else ""))
        pairs = ", ".join(f"{{{cstr(x)}, &{self.gvar(x)}}}" for x in m.scope.bound)
        body = "\n".join(self.infos + [""] + self.bodies + ["static void run() {", *used_up(self.f.lines), "}"])
        me = self.imp(m)
        others = sorted(set(re.findall(r"\bimp_\w+(?=\(\))", body)) | {me})
        out = ["namespace vpu { " + " ".join(f"const vp::V& {x}();" for x in others) + " }", f"namespace m_{me[4:]} {{",
               "using namespace vp; using namespace vpu;",
               "static const V Nil_ = V::Nil(), True_ = V::Bool(true), False_ = V::Bool(false), Undef_;",
               f"static const int file_ = add_file({cstr(m.path.name)}) << LINE_BITS;"]
        out.append(f"static const int fn_ = add_functions({{{', '.join(cstr(x) for x, _ in self.functions)}}}, {{{', '.join(str(x) for _, x in self.functions)}}});")
        out += [f"static const int {v} = intern({cstr(k)});" for k, v in self.name_ids.items()]
        out += [f"static V {v};" for v in self.consts.values()]
        out += [f"static V b_{b};" for b in sorted(self.builtins_used)]
        out += self.protos + [body, "static void init() {", *self.const_lines]
        out += [f"    b_{b} = bi(\"{b}\", &b_{b});" for b in sorted(self.builtins_used)]
        out += ["}", "static const V& imp() {", "    static V m;", "    if (__builtin_expect(importing, 0) && m.set()) import_wait(m);", "    if (!m.set()) {",
                f"        init(); m = new_module({cstr(self.modname(m))}, {{{pairs}}}); add_module(m, file_, {str(m.path.is_relative_to(PYLIB) and self.written_in_c(m.name) is None).lower()});", "        Frame fr(fn_);" + ("" if m is self.main else " Importing im(m);") + (" run();" if m is self.main else " try { run(); } catch (...) { forget_module(m); m = V(); throw; }") + ("" if m is self.main or "." not in m.name else " bind_submodule(m);") + ("" if m is self.main else " runs_again(m, [] { Frame fr(fn_); run(); });"), "    }", "    return m;", "}", "}",
                f"const vp::V& vpu::{me}() {{ return m_{me[4:]}::imp(); }}", ""]
        return Unit(m.name, "\n".join(out), self.external_module(m) and not self.full_opt)

    @staticmethod
    def written_in_c(name):
        """The functions of a standard module that are written in C, None if all are."""
        if name in ("_viper_pickle", "_asyncgen"):      # _pickle, part of genobject.c
            return None
        if name.split(".")[0] not in sys.stdlib_module_names:
            return ()
        try:
            m = importlib.import_module(name)
        except ImportError:
            return ()
        if not str(getattr(m, "__file__", "")).endswith(".py"):
            return None
        return {k for k, v in vars(m).items() if isinstance(v, (types.BuiltinFunctionType, type))}

    def imp(self, m):
        return "imp_" + cname(self.modname(m))

    EATS = {"any", "all", "tuple", "list", "sorted"}

    def eat_generators(self, m):
        """any(x > 1 for x in xs) and the like become loops, without a generator: its variables are then those of the function around it."""
        found = False
        for n in walk(m.tree) if not self.asks_locals or self.external_module(m) else ():
            if not isinstance(n, ast.Call) or not n.args or not isinstance(g := n.args[0], ast.GeneratorExp) or g not in m.scopes or len(n.args) > 1:
                continue
            f, s = n.func, m.scopes[g]
            if isinstance(f, ast.Name):
                if f.id not in self.EATS or n.keywords and (f.id != "sorted" or not all(k.arg for k in n.keywords)) or f.id in self.attr_stores or f.id in m.spelled or f.id in m.scope.bound or resolve(s.parent, f.id):
                    continue
            elif not isinstance(f, ast.Attribute) or f.attr != "join" or not isinstance(f.value, ast.Constant) or not isinstance(f.value.value, (str, bytes)) or n.keywords:
                continue
            around = s.parent
            while around.kind in ("comp", "genexp"):
                around = around.parent
            if around.kind != "function" or s.kind_of_gen != 1 or any(isinstance(x, (ast.Await, ast.Yield, ast.YieldFrom)) or isinstance(x, ast.comprehension) and x.is_async
                                                                      or isinstance(x, ast.Name) and x.id in ("locals", "vars", "dir", "eval", "exec", "super", "__class__") for x in walk(g)):
                continue
            s.kind, s.is_gen, s.eaten, found = "comp", False, True, True
        if found:                                      # who captures what is no longer the same
            for s in m.scopes.values():
                s.free, s.cells = {}, set()
            m.scope.free, m.scope.cells = {}, set()
            for scope, name in m.uses:
                Analyzer.capture(None, scope, name)

    def compile(self):
        """Return the translation units of the program; the last one holds main()."""
        self.main = self.load(self.main_path.stem, self.main_path)
        self.load_reachable()
        self.jinja_templates()
        if self.absent:
            here = {cmodules.PACKAGES[t][0]: t for t in cmodules.PACKAGES}
            for d, v in self.sourceless:
                if (top := here[d]) in self.absent:
                    self.absent[top] = f"'{top}' is written in C, and its sources are not here ({d} {v})"
            raise MissingPackage(self.absent, self.sourceless)
        if self.lacking:
            self.warnings.append("these modules cannot be translated, and using them raises ImportError: " + ", ".join(sorted(self.lacking)))
        # Docstrings are part of the program only if something may show them. The standard library copies them around, but works without (python -OO).
        self.uses_doc = not {"unittest", "doctest", "cmd", "pydoc", "xmlrpc.server"}.isdisjoint(self.modules) or any(
            isinstance(x, ast.Attribute) and x.attr in ("__doc__", "getdoc") and isinstance(x.ctx, ast.Load) or isinstance(x, ast.alias) and x.name == "getdoc"
            or isinstance(x, ast.Constant) and x.value == "__doc__" or isinstance(x, ast.Name) and x.id == "help"
            for m in self.order if not self.is_stdlib(m) for x in walk(m.tree))
        if self.uses_doc and not self.eval_ann and "dataclasses" in self.modules:      # their docstring shows the types of the fields
            raise NeedAnnotations
        replaced = dict.fromkeys(sorted({x for m in self.order if not self.external_module(m) for x in replaced_builtins(m.tree, self.modules)}))
        for m in self.order:
            m.spelled.update(replaced)
            self.eat_generators(m)
        units = [self.compile_module(m) for m in self.order]
        exts = [x for x in sorted(EXTENSIONS) if any(f'native_module("{x}")' in u.code for u in units)]
        in_c = [m for d in self.in_c.values() for m in d.values() if m.name in self.c_named or any(f'native_module("{m.name}")' in u.code for u in units)]
        if in_c:
            exts.append("_capi")
        dynamic = any(x == "importlib" or x.startswith("encodings.") for x in self.modules) or "__import__" in self.mentioned
        used = sorted({self.imp(m) for m in self.order}) if dynamic else [self.imp(self.modules[x]) for x in self.preload]
        used = sorted({*used, self.imp(self.main)})
        out = ["namespace vpu { " + " ".join(f"const vp::V& {x}();" for x in used) + " }",
               "namespace vp { " + " ".join(f"V mod{x}();" for x in exts) + " }" if exts else "",
               *(f'extern "C" struct _object* {m.start}();' for m in in_c), "namespace vp::capi { V load(const char* name, struct _object* (*init)()); }" if in_c else "",
               "static void program() {", f"    using namespace vp; using namespace vpu; python_version({', '.join(map(str, sys.version_info[:3]))}); shows_docs = {str(self.uses_doc).lower()};"]
        out += [f'    add_native("{x}", mod{x});' for x in exts]
        out += [f'    add_native("{m.name}", [] {{ V m = capi::load("{m.name}", {m.start}); setattr(m, intern("__file__"), virtual_path("{m.name.replace(".", "/")}{sysconfig.get_config_var("EXT_SUFFIX")}")); bind_submodule(m); return m; }});' for m in in_c]
        if dynamic:
            out += [f"    add_compiled({cstr(m.name)}, {self.imp(m)}, {0 if not m.is_pkg else 1 if m.path.is_file() else 2});" for m in self.order]
        if "importlib.metadata" in self.modules:
            self.package_metadata()
        homes = [Path(x).resolve() for x in [*self.search, *self.external, self.main_path.parent]]
        homes += [Path(importlib.util.find_spec("tzdata").origin).resolve().parent] if any(x.startswith("tzdata/") for x in self.resources) else []
        for name, path in self.resources.items():
            if not isinstance(path, bytes) and not any(path.resolve().is_relative_to(h) for h in homes):      # whatever the rules above say, no other file of this machine goes into a program
                raise CompileError(f"{path} belongs neither to the program nor to a package")
            data = path if isinstance(path, bytes) else path.read_bytes()
            out.append(f"    add_resource({cstr(name)}, std::string({tables.lit(data)}, {len(data)}));")
        out += [f"    {self.imp(self.modules[x])}();" for x in self.preload]
        if "_viper_mp" in self.preload:             # the processes it starts are this same program
            out.append(f"    main_entry = {self.imp(self.main)}; if (mp_child()) {{ callm({self.imp(self.modules['_viper_mp'])}(), intern(\"start\")); return; }}")
        out += [f"    {self.imp(self.main)}();", "}", "",
                "int main(int argc, char** argv) { return vp::run_main(argc, argv, program); }", ""]
        units.append(Unit("main", "\n".join(out), False))
        units[-1].packages = [folder for _, folder, _ in self.distributions()]
        units[-1].in_c, units[-1].sourceless = in_c, self.sourceless
        self.warnings += [f"{d} is in part written in C, and its sources are not here: use --fetch to download them ({d} {v})" for d, v in sorted(self.sourceless)]
        return units


def translate(path, search=None, packages=None):
    """Return (translation units without the runtime include, list of warnings)."""
    old = sys.getrecursionlimit()
    sys.setrecursionlimit(max(old, 20000))
    collecting = gc.isenabled()
    gc.disable()                                        # millions of nodes and nearly no cycles: a third of the time went there
    try:
        c = Compiler(path, search, packages)
        try:
            while True:
                try:
                    return c.compile(), c.warnings
                except (NeedAnnotations, NeedNames) as e:
                    old_c, c = c, Compiler(path, search, packages)
                    c.eval_ann, c.char_names = old_c.eval_ann or isinstance(e, NeedAnnotations), old_c.char_names or isinstance(e, NeedNames)
        except SyntaxError as e:
            raise CompileError(f"{e.filename}:{e.lineno}: {e.msg}") from e
    finally:
        sys.setrecursionlimit(old)
        if collecting:
            gc.enable()

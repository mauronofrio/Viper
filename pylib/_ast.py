"""The classes of the abstract syntax tree. `ast` builds on them, as in CPython."""

PyCF_ALLOW_TOP_LEVEL_AWAIT, PyCF_ONLY_AST, PyCF_OPTIMIZED_AST, PyCF_TYPE_COMMENTS = 8192, 1024, 33792, 4096


class AST:
    _fields = __match_args__ = ()
    _attributes = ()
    _kinds = ""             # one letter per field: "1" required, "?" optional, "*" list, "c" context

    def __init__(self, *args, **kwargs):
        cls = type(self)
        fields = self._fields
        n = len(args)
        if n > len(fields):
            raise TypeError(f"{cls.__name__} constructor takes at most {len(fields)} positional argument{'s' if len(fields) != 1 else ''}")
        i = 0
        for v in args:
            setattr(self, fields[i], v)
            i += 1
        for k, v in kwargs.items():
            if k in fields and fields.index(k) < n:
                raise TypeError(f"{cls.__name__} got multiple values for argument {k!r}")
            if k not in fields and k not in self._attributes:
                import warnings
                warnings.warn(f"{cls.__name__}.__init__ got an unexpected keyword argument {k!r}. Support for arbitrary keyword arguments is deprecated and will be removed in Python 3.15.", DeprecationWarning, 2)
            setattr(self, k, v)
        kinds = self._kinds
        while i < len(fields):
            k = fields[i]
            if k not in kwargs and i < len(kinds):
                kind = kinds[i]
                if kind == "*":
                    setattr(self, k, [])
                elif kind == "c":
                    setattr(self, k, _load)
                elif kind == "1":
                    import warnings
                    warnings.warn(f"{cls.__name__}.__init__ missing 1 required positional argument: {k!r}. This will become an error in Python 3.15.", DeprecationWarning, 2)
            i += 1

    def __reduce__(self): return _new, (type(self), dict(self.__dict__))


def _new(cls, state):
    o = cls.__new__(cls)
    for k, v in state.items():
        setattr(o, k, v)
    return o



class operator(AST):
    'operator = Add | Sub | Mult | MatMult | Div | Mod | Pow | LShift | RShift | BitOr | BitXor | BitAnd | FloorDiv'


class Add(operator):
    'Add'


class boolop(AST):
    'boolop = And | Or'


class And(boolop):
    'And'


class stmt(AST):
    'stmt = FunctionDef(identifier name, arguments args, stmt* body, expr* decorator_list, expr? returns, string? type_comment, type_param* type_params)\n     | AsyncFunctionDef(identifier name, arguments args, stmt* body, expr* decorator_list, expr? returns, string? type_comment, type_param* type_params)\n     | ClassDef(identifier name, expr* bases, keyword* keywords, stmt* body, expr* decorator_list, type_param* type_params)\n     | Return(expr? value)\n     | Delete(expr* targets)\n     | Assign(expr* targets, expr value, string? type_comment)\n     | TypeAlias(expr name, type_param* type_params, expr value)\n     | AugAssign(expr target, operator op, expr value)\n     | AnnAssign(expr target, expr annotation, expr? value, int simple)\n     | For(expr target, expr iter, stmt* body, stmt* orelse, string? type_comment)\n     | AsyncFor(expr target, expr iter, stmt* body, stmt* orelse, string? type_comment)\n     | While(expr test, stmt* body, stmt* orelse)\n     | If(expr test, stmt* body, stmt* orelse)\n     | With(withitem* items, stmt* body, string? type_comment)\n     | AsyncWith(withitem* items, stmt* body, string? type_comment)\n     | Match(expr subject, match_case* cases)\n     | Raise(expr? exc, expr? cause)\n     | Try(stmt* body, excepthandler* handlers, stmt* orelse, stmt* finalbody)\n     | TryStar(stmt* body, excepthandler* handlers, stmt* orelse, stmt* finalbody)\n     | Assert(expr test, expr? msg)\n     | Import(alias* names)\n     | ImportFrom(identifier? module, alias* names, int? level)\n     | Global(identifier* names)\n     | Nonlocal(identifier* names)\n     | Expr(expr value)\n     | Pass\n     | Break\n     | Continue'
    _attributes = ("lineno", "col_offset", "end_lineno", "end_col_offset")
    end_lineno = None
    end_col_offset = None


class AnnAssign(stmt):
    'AnnAssign(expr target, expr annotation, expr? value, int simple)'
    _fields = __match_args__ = ("target", "annotation", "value", "simple")
    _kinds = "11?1"
    value = None


class Assert(stmt):
    'Assert(expr test, expr? msg)'
    _fields = __match_args__ = ("test", "msg")
    _kinds = "1?"
    msg = None


class Assign(stmt):
    'Assign(expr* targets, expr value, string? type_comment)'
    _fields = __match_args__ = ("targets", "value", "type_comment")
    _kinds = "*1?"
    type_comment = None


class AsyncFor(stmt):
    'AsyncFor(expr target, expr iter, stmt* body, stmt* orelse, string? type_comment)'
    _fields = __match_args__ = ("target", "iter", "body", "orelse", "type_comment")
    _kinds = "11**?"
    type_comment = None


class AsyncFunctionDef(stmt):
    'AsyncFunctionDef(identifier name, arguments args, stmt* body, expr* decorator_list, expr? returns, string? type_comment, type_param* type_params)'
    _fields = __match_args__ = ("name", "args", "body", "decorator_list", "returns", "type_comment", "type_params")
    _kinds = "11**??*"
    returns = None
    type_comment = None


class AsyncWith(stmt):
    'AsyncWith(withitem* items, stmt* body, string? type_comment)'
    _fields = __match_args__ = ("items", "body", "type_comment")
    _kinds = "**?"
    type_comment = None


class expr(AST):
    'expr = BoolOp(boolop op, expr* values)\n     | NamedExpr(expr target, expr value)\n     | BinOp(expr left, operator op, expr right)\n     | UnaryOp(unaryop op, expr operand)\n     | Lambda(arguments args, expr body)\n     | IfExp(expr test, expr body, expr orelse)\n     | Dict(expr* keys, expr* values)\n     | Set(expr* elts)\n     | ListComp(expr elt, comprehension* generators)\n     | SetComp(expr elt, comprehension* generators)\n     | DictComp(expr key, expr value, comprehension* generators)\n     | GeneratorExp(expr elt, comprehension* generators)\n     | Await(expr value)\n     | Yield(expr? value)\n     | YieldFrom(expr value)\n     | Compare(expr left, cmpop* ops, expr* comparators)\n     | Call(expr func, expr* args, keyword* keywords)\n     | FormattedValue(expr value, int conversion, expr? format_spec)\n     | JoinedStr(expr* values)\n     | Constant(constant value, string? kind)\n     | Attribute(expr value, identifier attr, expr_context ctx)\n     | Subscript(expr value, expr slice, expr_context ctx)\n     | Starred(expr value, expr_context ctx)\n     | Name(identifier id, expr_context ctx)\n     | List(expr* elts, expr_context ctx)\n     | Tuple(expr* elts, expr_context ctx)\n     | Slice(expr? lower, expr? upper, expr? step)'
    _attributes = ("lineno", "col_offset", "end_lineno", "end_col_offset")
    end_lineno = None
    end_col_offset = None


class Attribute(expr):
    'Attribute(expr value, identifier attr, expr_context ctx)'
    _fields = __match_args__ = ("value", "attr", "ctx")
    _kinds = "11c"


class AugAssign(stmt):
    'AugAssign(expr target, operator op, expr value)'
    _fields = __match_args__ = ("target", "op", "value")
    _kinds = "111"


class Await(expr):
    'Await(expr value)'
    _fields = __match_args__ = ("value",)
    _kinds = "1"


class BinOp(expr):
    'BinOp(expr left, operator op, expr right)'
    _fields = __match_args__ = ("left", "op", "right")
    _kinds = "111"


class BitAnd(operator):
    'BitAnd'


class BitOr(operator):
    'BitOr'


class BitXor(operator):
    'BitXor'


class BoolOp(expr):
    'BoolOp(boolop op, expr* values)'
    _fields = __match_args__ = ("op", "values")
    _kinds = "1*"


class Break(stmt):
    'Break'


class Call(expr):
    'Call(expr func, expr* args, keyword* keywords)'
    _fields = __match_args__ = ("func", "args", "keywords")
    _kinds = "1**"


class ClassDef(stmt):
    'ClassDef(identifier name, expr* bases, keyword* keywords, stmt* body, expr* decorator_list, type_param* type_params)'
    _fields = __match_args__ = ("name", "bases", "keywords", "body", "decorator_list", "type_params")
    _kinds = "1*****"


class Compare(expr):
    'Compare(expr left, cmpop* ops, expr* comparators)'
    _fields = __match_args__ = ("left", "ops", "comparators")
    _kinds = "1**"


class Constant(expr):
    'Constant(constant value, string? kind)'
    _fields = __match_args__ = ("value", "kind")
    _kinds = "1?"
    kind = None


class Continue(stmt):
    'Continue'


class expr_context(AST):
    'expr_context = Load | Store | Del'


class Del(expr_context):
    'Del'


class Delete(stmt):
    'Delete(expr* targets)'
    _fields = __match_args__ = ("targets",)
    _kinds = "*"


class Dict(expr):
    'Dict(expr* keys, expr* values)'
    _fields = __match_args__ = ("keys", "values")
    _kinds = "**"


class DictComp(expr):
    'DictComp(expr key, expr value, comprehension* generators)'
    _fields = __match_args__ = ("key", "value", "generators")
    _kinds = "11*"


class Div(operator):
    'Div'


class cmpop(AST):
    'cmpop = Eq | NotEq | Lt | LtE | Gt | GtE | Is | IsNot | In | NotIn'


class Eq(cmpop):
    'Eq'


class excepthandler(AST):
    'excepthandler = ExceptHandler(expr? type, identifier? name, stmt* body)'
    _attributes = ("lineno", "col_offset", "end_lineno", "end_col_offset")
    end_lineno = None
    end_col_offset = None


class ExceptHandler(excepthandler):
    'ExceptHandler(expr? type, identifier? name, stmt* body)'
    _fields = __match_args__ = ("type", "name", "body")
    _kinds = "??*"
    type = None
    name = None


class Expr(stmt):
    'Expr(expr value)'
    _fields = __match_args__ = ("value",)
    _kinds = "1"


class mod(AST):
    'mod = Module(stmt* body, type_ignore* type_ignores)\n    | Interactive(stmt* body)\n    | Expression(expr body)\n    | FunctionType(expr* argtypes, expr returns)'


class Expression(mod):
    'Expression(expr body)'
    _fields = __match_args__ = ("body",)
    _kinds = "1"


class FloorDiv(operator):
    'FloorDiv'


class For(stmt):
    'For(expr target, expr iter, stmt* body, stmt* orelse, string? type_comment)'
    _fields = __match_args__ = ("target", "iter", "body", "orelse", "type_comment")
    _kinds = "11**?"
    type_comment = None


class FormattedValue(expr):
    'FormattedValue(expr value, int conversion, expr? format_spec)'
    _fields = __match_args__ = ("value", "conversion", "format_spec")
    _kinds = "11?"
    format_spec = None


class FunctionDef(stmt):
    'FunctionDef(identifier name, arguments args, stmt* body, expr* decorator_list, expr? returns, string? type_comment, type_param* type_params)'
    _fields = __match_args__ = ("name", "args", "body", "decorator_list", "returns", "type_comment", "type_params")
    _kinds = "11**??*"
    returns = None
    type_comment = None


class FunctionType(mod):
    'FunctionType(expr* argtypes, expr returns)'
    _fields = __match_args__ = ("argtypes", "returns")
    _kinds = "*1"


class GeneratorExp(expr):
    'GeneratorExp(expr elt, comprehension* generators)'
    _fields = __match_args__ = ("elt", "generators")
    _kinds = "1*"


class Global(stmt):
    'Global(identifier* names)'
    _fields = __match_args__ = ("names",)
    _kinds = "*"


class Gt(cmpop):
    'Gt'


class GtE(cmpop):
    'GtE'


class If(stmt):
    'If(expr test, stmt* body, stmt* orelse)'
    _fields = __match_args__ = ("test", "body", "orelse")
    _kinds = "1**"


class IfExp(expr):
    'IfExp(expr test, expr body, expr orelse)'
    _fields = __match_args__ = ("test", "body", "orelse")
    _kinds = "111"


class Import(stmt):
    'Import(alias* names)'
    _fields = __match_args__ = ("names",)
    _kinds = "*"


class ImportFrom(stmt):
    'ImportFrom(identifier? module, alias* names, int? level)'
    _fields = __match_args__ = ("module", "names", "level")
    _kinds = "?*?"
    module = None
    level = None


class In(cmpop):
    'In'


class Interactive(mod):
    'Interactive(stmt* body)'
    _fields = __match_args__ = ("body",)
    _kinds = "*"


class unaryop(AST):
    'unaryop = Invert | Not | UAdd | USub'


class Invert(unaryop):
    'Invert'


class Is(cmpop):
    'Is'


class IsNot(cmpop):
    'IsNot'


class JoinedStr(expr):
    'JoinedStr(expr* values)'
    _fields = __match_args__ = ("values",)
    _kinds = "*"


class LShift(operator):
    'LShift'


class Lambda(expr):
    'Lambda(arguments args, expr body)'
    _fields = __match_args__ = ("args", "body")
    _kinds = "11"


class List(expr):
    'List(expr* elts, expr_context ctx)'
    _fields = __match_args__ = ("elts", "ctx")
    _kinds = "*c"


class ListComp(expr):
    'ListComp(expr elt, comprehension* generators)'
    _fields = __match_args__ = ("elt", "generators")
    _kinds = "1*"


class Load(expr_context):
    'Load'


class Lt(cmpop):
    'Lt'


class LtE(cmpop):
    'LtE'


class MatMult(operator):
    'MatMult'


class Match(stmt):
    'Match(expr subject, match_case* cases)'
    _fields = __match_args__ = ("subject", "cases")
    _kinds = "1*"


class pattern(AST):
    'pattern = MatchValue(expr value)\n        | MatchSingleton(constant value)\n        | MatchSequence(pattern* patterns)\n        | MatchMapping(expr* keys, pattern* patterns, identifier? rest)\n        | MatchClass(expr cls, pattern* patterns, identifier* kwd_attrs, pattern* kwd_patterns)\n        | MatchStar(identifier? name)\n        | MatchAs(pattern? pattern, identifier? name)\n        | MatchOr(pattern* patterns)'
    _attributes = ("lineno", "col_offset", "end_lineno", "end_col_offset")
    end_lineno = None
    end_col_offset = None


class MatchAs(pattern):
    'MatchAs(pattern? pattern, identifier? name)'
    _fields = __match_args__ = ("pattern", "name")
    _kinds = "??"
    pattern = None
    name = None


class MatchClass(pattern):
    'MatchClass(expr cls, pattern* patterns, identifier* kwd_attrs, pattern* kwd_patterns)'
    _fields = __match_args__ = ("cls", "patterns", "kwd_attrs", "kwd_patterns")
    _kinds = "1***"


class MatchMapping(pattern):
    'MatchMapping(expr* keys, pattern* patterns, identifier? rest)'
    _fields = __match_args__ = ("keys", "patterns", "rest")
    _kinds = "**?"
    rest = None


class MatchOr(pattern):
    'MatchOr(pattern* patterns)'
    _fields = __match_args__ = ("patterns",)
    _kinds = "*"


class MatchSequence(pattern):
    'MatchSequence(pattern* patterns)'
    _fields = __match_args__ = ("patterns",)
    _kinds = "*"


class MatchSingleton(pattern):
    'MatchSingleton(constant value)'
    _fields = __match_args__ = ("value",)
    _kinds = "1"


class MatchStar(pattern):
    'MatchStar(identifier? name)'
    _fields = __match_args__ = ("name",)
    _kinds = "?"
    name = None


class MatchValue(pattern):
    'MatchValue(expr value)'
    _fields = __match_args__ = ("value",)
    _kinds = "1"


class Mod(operator):
    'Mod'


class Module(mod):
    'Module(stmt* body, type_ignore* type_ignores)'
    _fields = __match_args__ = ("body", "type_ignores")
    _kinds = "**"


class Mult(operator):
    'Mult'


class Name(expr):
    'Name(identifier id, expr_context ctx)'
    _fields = __match_args__ = ("id", "ctx")
    _kinds = "1c"


class NamedExpr(expr):
    'NamedExpr(expr target, expr value)'
    _fields = __match_args__ = ("target", "value")
    _kinds = "11"


class Nonlocal(stmt):
    'Nonlocal(identifier* names)'
    _fields = __match_args__ = ("names",)
    _kinds = "*"


class Not(unaryop):
    'Not'


class NotEq(cmpop):
    'NotEq'


class NotIn(cmpop):
    'NotIn'


class Or(boolop):
    'Or'


class type_param(AST):
    'type_param = TypeVar(identifier name, expr? bound, expr? default_value)\n           | ParamSpec(identifier name, expr? default_value)\n           | TypeVarTuple(identifier name, expr? default_value)'
    _attributes = ("lineno", "col_offset", "end_lineno", "end_col_offset")
    end_lineno = None
    end_col_offset = None


class ParamSpec(type_param):
    'ParamSpec(identifier name, expr? default_value)'
    _fields = __match_args__ = ("name", "default_value")
    _kinds = "1?"
    default_value = None


class Pass(stmt):
    'Pass'


class Pow(operator):
    'Pow'


class RShift(operator):
    'RShift'


class Raise(stmt):
    'Raise(expr? exc, expr? cause)'
    _fields = __match_args__ = ("exc", "cause")
    _kinds = "??"
    exc = None
    cause = None


class Return(stmt):
    'Return(expr? value)'
    _fields = __match_args__ = ("value",)
    _kinds = "?"
    value = None


class Set(expr):
    'Set(expr* elts)'
    _fields = __match_args__ = ("elts",)
    _kinds = "*"


class SetComp(expr):
    'SetComp(expr elt, comprehension* generators)'
    _fields = __match_args__ = ("elt", "generators")
    _kinds = "1*"


class Slice(expr):
    'Slice(expr? lower, expr? upper, expr? step)'
    _fields = __match_args__ = ("lower", "upper", "step")
    _kinds = "???"
    lower = None
    upper = None
    step = None


class Starred(expr):
    'Starred(expr value, expr_context ctx)'
    _fields = __match_args__ = ("value", "ctx")
    _kinds = "1c"


class Store(expr_context):
    'Store'


class Sub(operator):
    'Sub'


class Subscript(expr):
    'Subscript(expr value, expr slice, expr_context ctx)'
    _fields = __match_args__ = ("value", "slice", "ctx")
    _kinds = "11c"


class Try(stmt):
    'Try(stmt* body, excepthandler* handlers, stmt* orelse, stmt* finalbody)'
    _fields = __match_args__ = ("body", "handlers", "orelse", "finalbody")
    _kinds = "****"


class TryStar(stmt):
    'TryStar(stmt* body, excepthandler* handlers, stmt* orelse, stmt* finalbody)'
    _fields = __match_args__ = ("body", "handlers", "orelse", "finalbody")
    _kinds = "****"


class Tuple(expr):
    'Tuple(expr* elts, expr_context ctx)'
    _fields = __match_args__ = ("elts", "ctx")
    _kinds = "*c"


class TypeAlias(stmt):
    'TypeAlias(expr name, type_param* type_params, expr value)'
    _fields = __match_args__ = ("name", "type_params", "value")
    _kinds = "1*1"


class type_ignore(AST):
    'type_ignore = TypeIgnore(int lineno, string tag)'


class TypeIgnore(type_ignore):
    'TypeIgnore(int lineno, string tag)'
    _fields = __match_args__ = ("lineno", "tag")
    _kinds = "11"


class TypeVar(type_param):
    'TypeVar(identifier name, expr? bound, expr? default_value)'
    _fields = __match_args__ = ("name", "bound", "default_value")
    _kinds = "1??"
    bound = None
    default_value = None


class TypeVarTuple(type_param):
    'TypeVarTuple(identifier name, expr? default_value)'
    _fields = __match_args__ = ("name", "default_value")
    _kinds = "1?"
    default_value = None


class UAdd(unaryop):
    'UAdd'


class USub(unaryop):
    'USub'


class UnaryOp(expr):
    'UnaryOp(unaryop op, expr operand)'
    _fields = __match_args__ = ("op", "operand")
    _kinds = "11"


class While(stmt):
    'While(expr test, stmt* body, stmt* orelse)'
    _fields = __match_args__ = ("test", "body", "orelse")
    _kinds = "1**"


class With(stmt):
    'With(withitem* items, stmt* body, string? type_comment)'
    _fields = __match_args__ = ("items", "body", "type_comment")
    _kinds = "**?"
    type_comment = None


class Yield(expr):
    'Yield(expr? value)'
    _fields = __match_args__ = ("value",)
    _kinds = "?"
    value = None


class YieldFrom(expr):
    'YieldFrom(expr value)'
    _fields = __match_args__ = ("value",)
    _kinds = "1"


class alias(AST):
    'alias(identifier name, identifier? asname)'
    _fields = __match_args__ = ("name", "asname")
    _kinds = "1?"
    _attributes = ("lineno", "col_offset", "end_lineno", "end_col_offset")
    end_lineno = None
    end_col_offset = None
    asname = None


class arg(AST):
    'arg(identifier arg, expr? annotation, string? type_comment)'
    _fields = __match_args__ = ("arg", "annotation", "type_comment")
    _kinds = "1??"
    _attributes = ("lineno", "col_offset", "end_lineno", "end_col_offset")
    end_lineno = None
    end_col_offset = None
    annotation = None
    type_comment = None


class arguments(AST):
    'arguments(arg* posonlyargs, arg* args, arg? vararg, arg* kwonlyargs, expr* kw_defaults, arg? kwarg, expr* defaults)'
    _fields = __match_args__ = ("posonlyargs", "args", "vararg", "kwonlyargs", "kw_defaults", "kwarg", "defaults")
    _kinds = "**?**?*"
    vararg = None
    kwarg = None


class comprehension(AST):
    'comprehension(expr target, expr iter, expr* ifs, int is_async)'
    _fields = __match_args__ = ("target", "iter", "ifs", "is_async")
    _kinds = "11*1"


class keyword(AST):
    'keyword(identifier? arg, expr value)'
    _fields = __match_args__ = ("arg", "value")
    _kinds = "?1"
    _attributes = ("lineno", "col_offset", "end_lineno", "end_col_offset")
    end_lineno = None
    end_col_offset = None
    arg = None


class match_case(AST):
    'match_case(pattern pattern, expr? guard, stmt* body)'
    _fields = __match_args__ = ("pattern", "guard", "body")
    _kinds = "1?*"
    guard = None


class withitem(AST):
    'withitem(expr context_expr, expr? optional_vars)'
    _fields = __match_args__ = ("context_expr", "optional_vars")
    _kinds = "1?"
    optional_vars = None


_load = Load()

for _c, _t in {
    AnnAssign: {"target": expr, "annotation": expr, "value": expr | None, "simple": int},
    Assert: {"test": expr, "msg": expr | None},
    Assign: {"targets": list[expr], "value": expr, "type_comment": str | None},
    AsyncFor: {"target": expr, "iter": expr, "body": list[stmt], "orelse": list[stmt], "type_comment": str | None},
    AsyncFunctionDef: {"name": str, "args": arguments, "body": list[stmt], "decorator_list": list[expr], "returns": expr | None, "type_comment": str | None, "type_params": list[type_param]},
    AsyncWith: {"items": list[withitem], "body": list[stmt], "type_comment": str | None},
    Attribute: {"value": expr, "attr": str, "ctx": expr_context},
    AugAssign: {"target": expr, "op": operator, "value": expr},
    Await: {"value": expr},
    BinOp: {"left": expr, "op": operator, "right": expr},
    BoolOp: {"op": boolop, "values": list[expr]},
    Call: {"func": expr, "args": list[expr], "keywords": list[keyword]},
    ClassDef: {"name": str, "bases": list[expr], "keywords": list[keyword], "body": list[stmt], "decorator_list": list[expr], "type_params": list[type_param]},
    Compare: {"left": expr, "ops": list[cmpop], "comparators": list[expr]},
    Constant: {"value": object, "kind": str | None},
    Delete: {"targets": list[expr]},
    Dict: {"keys": list[expr], "values": list[expr]},
    DictComp: {"key": expr, "value": expr, "generators": list[comprehension]},
    ExceptHandler: {"type": expr | None, "name": str | None, "body": list[stmt]},
    Expr: {"value": expr},
    Expression: {"body": expr},
    For: {"target": expr, "iter": expr, "body": list[stmt], "orelse": list[stmt], "type_comment": str | None},
    FormattedValue: {"value": expr, "conversion": int, "format_spec": expr | None},
    FunctionDef: {"name": str, "args": arguments, "body": list[stmt], "decorator_list": list[expr], "returns": expr | None, "type_comment": str | None, "type_params": list[type_param]},
    FunctionType: {"argtypes": list[expr], "returns": expr},
    GeneratorExp: {"elt": expr, "generators": list[comprehension]},
    Global: {"names": list[str]},
    If: {"test": expr, "body": list[stmt], "orelse": list[stmt]},
    IfExp: {"test": expr, "body": expr, "orelse": expr},
    Import: {"names": list[alias]},
    ImportFrom: {"module": str | None, "names": list[alias], "level": int | None},
    Interactive: {"body": list[stmt]},
    JoinedStr: {"values": list[expr]},
    Lambda: {"args": arguments, "body": expr},
    List: {"elts": list[expr], "ctx": expr_context},
    ListComp: {"elt": expr, "generators": list[comprehension]},
    Match: {"subject": expr, "cases": list[match_case]},
    MatchAs: {"pattern": pattern | None, "name": str | None},
    MatchClass: {"cls": expr, "patterns": list[pattern], "kwd_attrs": list[str], "kwd_patterns": list[pattern]},
    MatchMapping: {"keys": list[expr], "patterns": list[pattern], "rest": str | None},
    MatchOr: {"patterns": list[pattern]},
    MatchSequence: {"patterns": list[pattern]},
    MatchSingleton: {"value": object},
    MatchStar: {"name": str | None},
    MatchValue: {"value": expr},
    Module: {"body": list[stmt], "type_ignores": list[type_ignore]},
    Name: {"id": str, "ctx": expr_context},
    NamedExpr: {"target": expr, "value": expr},
    Nonlocal: {"names": list[str]},
    ParamSpec: {"name": str, "default_value": expr | None},
    Raise: {"exc": expr | None, "cause": expr | None},
    Return: {"value": expr | None},
    Set: {"elts": list[expr]},
    SetComp: {"elt": expr, "generators": list[comprehension]},
    Slice: {"lower": expr | None, "upper": expr | None, "step": expr | None},
    Starred: {"value": expr, "ctx": expr_context},
    Subscript: {"value": expr, "slice": expr, "ctx": expr_context},
    Try: {"body": list[stmt], "handlers": list[excepthandler], "orelse": list[stmt], "finalbody": list[stmt]},
    TryStar: {"body": list[stmt], "handlers": list[excepthandler], "orelse": list[stmt], "finalbody": list[stmt]},
    Tuple: {"elts": list[expr], "ctx": expr_context},
    TypeAlias: {"name": expr, "type_params": list[type_param], "value": expr},
    TypeIgnore: {"lineno": int, "tag": str},
    TypeVar: {"name": str, "bound": expr | None, "default_value": expr | None},
    TypeVarTuple: {"name": str, "default_value": expr | None},
    UnaryOp: {"op": unaryop, "operand": expr},
    While: {"test": expr, "body": list[stmt], "orelse": list[stmt]},
    With: {"items": list[withitem], "body": list[stmt], "type_comment": str | None},
    Yield: {"value": expr | None},
    YieldFrom: {"value": expr},
    alias: {"name": str, "asname": str | None},
    arg: {"arg": str, "annotation": expr | None, "type_comment": str | None},
    arguments: {"posonlyargs": list[arg], "args": list[arg], "vararg": arg | None, "kwonlyargs": list[arg], "kw_defaults": list[expr], "kwarg": arg | None, "defaults": list[expr]},
    comprehension: {"target": expr, "iter": expr, "ifs": list[expr], "is_async": int},
    keyword: {"arg": str | None, "value": expr},
    match_case: {"pattern": pattern, "guard": expr | None, "body": list[stmt]},
    withitem: {"context_expr": expr, "optional_vars": expr | None},
}.items():
    _c._field_types = _c.__annotations__ = _t
del _c, _t

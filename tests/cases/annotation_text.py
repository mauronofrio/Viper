import typing, inspect
from typing import Annotated, ForwardRef, Literal, Callable
class F:
    def __init__(self, *a, **k): self.a, self.k = a, k
    def __repr__(self): return f'F{self.a}{ {k: v if not callable(v) else (str(inspect.signature(v)), v.__name__, v.__module__) for k, v in self.k.items()} }'
X = 3; D = {'q': 1}; L = [1, 2]
class C: y = [4, 5, 6]
def show(t):
    try: r = eval_(t)
    except Exception as e: r = f'{type(e).__name__}: {e}'
    print(t.strip()[:60], '=>', r)
def eval_(t):
    ns = {}
    def f(): ...
    f.__annotations__ = {'x': t}
    return typing.get_type_hints(f, include_extras=True)['x']
for t in ['Annotated[int, F(alias="bar", default=1)]', '''Annotated[
     int,   # comment
     F(1, *L, k=lambda n, _: n, **D),
  ]''', 'Annotated[int, 1 + 2 * 3 ** 2, -X, ~X, not X, 7 // 2, 7 % 4, 1 << 3 | 1, 5 & 4 ^ 1, 2 ** -1]', 'Annotated[int, X > 2, 1 < X < 3, X is None, X is not None, 1 in L, 1 not in L, X == 3 and "y" or "n"]',
 'Annotated[int, 1 if X else 2, {"a": 1, **D}, {1, 2}, {}, C.y[1:], C.y[::-1], C.y[0], (1,), [*L, 3]]', 'Annotated[str, "a" \'b\', r"\\d", b"\\x01", "\\u00e9\\n", 0x1F, 1_000, 1.5e3, 2j, """t\nu""", "\\101"]', 'Literal["a", -1]', 'Callable[[int, "str"], dict[str, "int"]]', 'list[int', 'int int', 'Annotated[int, F(a=1, a=2)]', 'Annotated[int, F(a=1, 2)]', 'Nope', 'int | None', 'Annotated[int, F(f=lambda a, /, b=2, *c, d, e=X, **g: (a, b))]',
 'Annotated[int, (lambda a, b=X, *c, d=1, **e: (a, b, c, d, e))(1, 2, 3, d=4, z=5)]', 'Annotated[int, (lambda a: lambda b: a + b + X)(1)(2)]', 'Annotated[int, (lambda: 0)(1)]', 'Annotated[int, 1 +]', 'Annotated[int, 0 if 0 else 1 or 2]', 'Annotated[int, 2 - 1 - 1, 2 ** 3 ** 0, -2 ** 2]', 'Annotated[int, L[0] if L else None, not 1 == 2]', '']:
    show(t)

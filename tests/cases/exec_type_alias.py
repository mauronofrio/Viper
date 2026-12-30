# `type X = ...` in text that is run
import ast
ns = {"int2": int}
exec("""
type A = list[int2]
type B[T, *Ts, **P] = dict[T, tuple[*Ts]]
type C[T: int = bool] = T | None
type Late = NotYet
type Rec = list[Rec]
class K:
    type In = dict[str, int]
def f():
    type L = set[str]
    return L
""", ns)
A, B, C = ns["A"], ns["B"], ns["C"]
print(A, type(A), A.__name__, A.__value__, A.__type_params__)
print(B, B.__value__, B.__type_params__, B[int, str, [int]])
print(C.__value__, C.__type_params__[0].__bound__, C.__type_params__[0].__default__)
try: print(ns["Late"].__value__)
except NameError as e: print(e)
ns["NotYet"] = 5; print(ns["Late"].__value__, ns["Rec"].__value__, ns["K"].In.__value__, ns["f"]().__value__)
t = ast.parse("type Q = int"); n2 = {}
for _ in range(2): exec(compile(t, "<x>", "exec"), n2); print(n2["Q"].__value__)
print(ast.dump(t))

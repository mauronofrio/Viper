# eval and exec that are passed around as functions, or called through another name: they use the names of the caller.
import functools, builtins

x = 10
print(list(map(eval, "1 2.5 'a' x+1 [1,2]".split())))
f = eval
print(f("x * 2"), builtins.eval("x + 5"), [e("x") for e in (eval, f)])
def inside():
    y = 3
    print(f("y + x"), f("sorted(locals())"))
    g = exec; g("z = y * 2; print(z)"); g("global made; made = 7")
    print(max("3 9 4".split(), key=eval), functools.partial(eval, "x + 1")())
    print({"e": eval}["e"]("len('abc') + y"), (lambda c: c("x"))(eval))
inside(); print(made)
class A:
    run = staticmethod(eval)
    def m(self, v): return A.run("v + x")
print(A().m(5))
def call(fn, *a): return fn(*a)
print(call(eval, "a[0]"), call(eval, "q", {"q": 1}), call(f, "q + w", {"q": 1}, {"w": 2}))
for fn, a in ((eval, ("nothing",)), (exec, ("raise KeyError(1)",)), (eval, ("1 +",)), (eval, ()), (eval, (5,))):
    try: call(fn, *a)
    except Exception as e: print(type(e).__name__, e)
exec_ = getattr(builtins, "exec"); exec_("w = x + 1"); print(w)

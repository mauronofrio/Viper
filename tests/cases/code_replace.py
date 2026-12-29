def f(a, b=2): return a + b
c = f.__code__; d = c.replace(co_name="other", co_firstlineno=40)
print(c.co_name, d.co_name, d.co_firstlineno, d.co_argcount, d.co_varnames, d.co_filename == c.co_filename, type(d) is type(c), c.replace().co_name, d is c)
for bad in (lambda: c.replace(1), lambda: c.replace(nope=1), lambda: c.replace(co_name=5)):
    try: bad()
    except TypeError as e: print("TypeError")
ns = {}; e = compile("x = 1\ndef g(): return x + 1", "<made>", "exec").replace(co_name="template"); exec(e, ns); print(e.co_name, e.co_filename, ns["g"]())
try: exec(compile("\n\nraise KeyError('k')", "page.html", "exec").replace(co_name="block 'b'"), {})
except KeyError as x: print(repr(x))

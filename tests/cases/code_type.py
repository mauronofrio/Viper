# types.CodeType called by hand, as the C modules of Cython do
import types

ARGS = (2, 1, 0, 3, 0, 3, b"", (), (), ("a", "b", "c"), "file.py", "name", "Class.name", 7, b"", b"")


def show(*args, **kw):
    try:
        c = types.CodeType(*args, **kw)
    except (TypeError, ValueError) as e:
        print(type(e).__name__, e)
    else:
        print(type(c).__name__, c.co_argcount, c.co_posonlyargcount, c.co_kwonlyargcount, c.co_flags, c.co_varnames, c.co_filename, c.co_name, c.co_qualname, c.co_firstlineno, c.co_freevars, c.co_cellvars, c.co_names, c.co_consts)


show(*ARGS)
show(*ARGS, (), ())
show("x", *ARGS[1:])
show(*ARGS[:10], 5, *ARGS[11:])
print(types.CodeType(*ARGS).replace(co_name="other").co_name)

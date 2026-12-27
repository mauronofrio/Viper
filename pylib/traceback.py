"""Compiled programs keep no frame objects, so only the exception itself is reported."""
import sys


def format_exception_only(exc, value=None, **kw):
    e = value if value is not None else exc
    s, n = str(e), type(e).__name__
    m = type(e).__module__
    if m not in ("builtins", "__main__"):
        n = m + "." + n
    return [f"{n}: {s}\n" if s else n + "\n"]


def format_exception(exc, value=None, tb=None, limit=None, chain=True, **kw):
    return ["Traceback (most recent call last):\n"] + format_exception_only(exc, value)


def print_exception(exc, value=None, tb=None, limit=None, file=None, chain=True, **kw):
    print("".join(format_exception(exc, value)), end="", file=file or sys.stderr)


def format_exc(limit=None, chain=True):
    e = sys.exc_info()[1]
    return "NoneType: None\n" if e is None else "".join(format_exception(e))


def print_exc(limit=None, file=None, chain=True): print(format_exc(), end="", file=file or sys.stderr)
def extract_tb(tb, limit=None): return []
def extract_stack(f=None, limit=None): return []
def format_tb(tb, limit=None): return []
def format_stack(f=None, limit=None): return []
def format_list(l): return []
def print_tb(tb, limit=None, file=None): pass
def print_stack(f=None, limit=None, file=None): pass
def walk_tb(tb): return iter(())

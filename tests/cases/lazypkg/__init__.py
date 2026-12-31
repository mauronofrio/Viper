from importlib import import_module

_dynamic_imports = {"Leaf": "leaf", "deep_name": "inner.deep", "other": "__module__", "Listed": "list", "Absent": "nowhere"}


def __getattr__(name):
    module = _dynamic_imports.get(name)
    if module is None or module == "__module__":
        try:
            return import_module("." + name, __spec__.parent)
        except ModuleNotFoundError:
            raise AttributeError(f"module {__name__!r} has no attribute {name!r}") from None
    return getattr(import_module(f".{module}", package=__spec__.parent), name)


def __dir__() -> list[str]:         # the built-in: nobody has imported the module of that name yet
    return list(_dynamic_imports)


first = list("ab")

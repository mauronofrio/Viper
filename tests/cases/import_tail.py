"""A module whose name varies in the middle: f"package.{name}.module"."""
import importlib

for name in ("sub", "none"):
    try:
        m = importlib.import_module(f"modpkg.{name}.leaf")
        print(m.__name__, m.value)
    except ModuleNotFoundError as e:
        print(e)

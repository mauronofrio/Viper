"""Loads the module of a version: a relative name made at run time, and the package that it starts from."""
import importlib

top = __package__.split(".")[0]


def wire(n):
    name = f".wire.v{n}"
    return getattr(importlib.import_module(name, f"{top}.plug"), f"Wire{n}")

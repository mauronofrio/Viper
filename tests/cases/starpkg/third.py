__all__ = []
for _name in ("a", "b"):
    globals()[_name] = _name
    __all__.append(_name)
two = "wrong"
a = "a"
b = "b"
c = "c"

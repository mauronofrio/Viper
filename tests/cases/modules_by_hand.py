import types


class Proxy(types.ModuleType):
    def __init__(self, module):
        super().__init__(name=module.__name__, doc="a proxy")
        self.module = module


class Plain(types.ModuleType):
    pass


p = Proxy(types)
print(p.__name__, p.__doc__, p.module is types, p)
for kind in types.ModuleType, Plain:
    for args, named in [((), {}), ((), {"name": "x"}), ((), {"doc": "d"}), (("a",), {"doc": "d"}), ((), {"doc": "d", "name": "n"}), ((1,), {}),
                        (("a", "b", "c"), {}), (("a",), {"name": "b"}), (("a",), {"z": 1})]:
        try:
            m = kind(*args, **named)
            print(m.__name__, m.__doc__, m)
        except TypeError as e:
            print("TypeError:", e)

m = Plain("y")
m.__file__ = "C:/a.py"
print(m)
m.__file__ = 3
print(m)
del m.__name__
print(m)
m = Plain("y")
m.__name__ = 5
print(m)

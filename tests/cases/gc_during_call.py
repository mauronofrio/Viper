# The collector starts while an instance is being called: what its class says about calls must survive the classes that go.
from functools import partial


def add(a, b):
    return a + b


def garbage():
    box = []
    box.append(partial(add, box))

    class C:                                       # after it, the first thing asked of partial is its __call__
        pass
    C.me = C


p, total, keep = partial(add, 1), 0, []
for i in range(300):
    garbage()
    for j in range(997 + i % 7):
        keep.append([[j]])
        total += p(j)
print(total)

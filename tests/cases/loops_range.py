def r(*a):
    out = []
    for i in range(*a): out.append(i)
    return out
print(r(3), r(2, 5), r(5, 2), r(5, 2, -1), r(0, 10, 3), r(-3))
n = 3
for i in range(n): n = 10; print(i, end=" ")
for i in range(1, n + 1, 4): i += 100; print(i, end=" ")
for i in range(True, 3): print(i, end=" ")
for i in range(2**70, 2**70 + 2) if False else range(2): print(i, end=" ")
class I:
    def __index__(self): return 2
for i in range(I()): print(i, end=" ")
for i in range(2**63 - 3, 2**63 - 1): print(i, end=" ")
for i in range(-2**63, 2**63 - 1, 2**62): print(i, end=" ")
for i in range(2**63 - 2, 2**63 - 1, 5): print(i)
for bad in (lambda: [0 for i in range(1.5)], lambda: r(0, 1, 0)):
    try: bad()
    except (TypeError, ValueError) as e: print(type(e).__name__, e)
try:
    for i in range(1, "2"): pass
except TypeError as e: print(e)
try:
    for i in range(1, 2, 0): pass
except ValueError as e: print(e)
for c in "aè日😀": print(c, end="|")
for c in "": print("never")
def f():
    range = lambda n: "xy"
    for i in range(3): print(i)
f()
print("%d %5d %-4d| %05d %s %i %x %d" % (3, 4, 5, -6, 7, True, 255, 2**70), "%d" % 3.9, f"{5:d} {5} {-3:04d} {'a'}", "%s" % "è")

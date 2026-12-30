src = """
mine = locals
def f(a, b=2):
    c = a + b
    d = mine()
    return sorted(d.items())
class K:
    x = 1
    y = sorted(k for k in mine() if k[0] != '_')
"""
ns = {}
exec(src, ns)
print(ns["f"](1), ns["K"].y)

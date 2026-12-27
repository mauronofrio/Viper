# deleting and inserting again and again must not fill the table with dead slots
for size in range(1, 20):
    d = {i: i for i in range(size)}
    for r in range(200):
        k = r % size
        v = d[k]
        del d[k]
        d[k] = v
        if "missing" in d: print("?")
    print(size, len(d), list(d)[:3], d.get("no"))
s = set()
for r in range(500):
    s.add(r); s.discard(r - 1)
    if -1 in s: print("?")
print(s)
d = {}
for r in range(500):
    d[str(r)] = r
    d.pop(str(r - 2), None)
    if r > 5: d.popitem(); d["z"] = 1
print(len(d), d.get("q"))
class H:
    def __init__(self, n): self.n = n
    def __hash__(self): return self.n
    def __eq__(self, o): return self.n == o.n
d = {}
for r in range(300):
    d[H(r)] = r; del d[H(r)]
    assert H(-5) not in d
print(len(d))

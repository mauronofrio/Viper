# heapq: which comparisons are made, in which order, and what is left when one fails
import heapq
import random


class N:
    log = []
    def __init__(self, x): self.x = x
    def __lt__(self, o):
        N.log.append((self.x, o.x))
        if self.x == N.bad: raise ZeroDivisionError(self.x)
        return self.x < o.x
    bad = None


r = random.Random(5)
for size in (1, 2, 3, 7, 20):
    h = []
    for i in range(size): heapq.heappush(h, N(r.randrange(10)))
    out = [heapq.heapreplace(h, N(3)).x, heapq.heappushpop(h, N(4)).x]
    while h: out.append(heapq.heappop(h).x)
    h = [N(r.randrange(10)) for i in range(size)]
    heapq.heapify(h)
    print(out, [n.x for n in h], N.log)
    N.log.clear()
    print([n.x for n in heapq.nsmallest(3, h)], [n.x for n in heapq.nlargest(3, h)], [n.x for n in heapq.merge(sorted(h, key=lambda n: n.x), h[:1], reverse=False)])
    N.log.clear()
h = [N(i) for i in (1, 3, 2, 7, 4, 5, 6)]
for N.bad in (3, 0, 6):
    for f, a in ((heapq.heappush, (N(0),)), (heapq.heappop, ()), (heapq.heapify, ()), (heapq.heapreplace, (N(6),))):
        try: f(h, *a); print("ok", end=" ")
        except ZeroDivisionError as e: print("failed", e, end=" ")
        print([n.x for n in h])


class Shrinks:
    def __init__(self, x): self.x = x
    def __lt__(self, o):
        del big[3:]
        return self.x < o.x
class Grows(Shrinks):
    def __lt__(self, o): big.append(0); return False
for c in (Shrinks, Grows):
    for f in (lambda: heapq.heappush(big, c(0)), lambda: heapq.heappop(big), lambda: heapq.heapify(big)):
        big = [c(i) for i in range(20)]
        try: f(); print("ok")
        except RuntimeError as e: print(e)
for v in ([], [1.5, 2, True, 3.0, -1, 2**70], ["b", "a", ""], [(1, "b"), (1, "a"), (0, "z")]):
    heapq.heapify(v); print(v, [heapq.heappop(v) for i in range(len(v))])
try: heapq.heappop([])
except IndexError as e: print(e)
try: heapq.heapify([1, "a"])
except TypeError as e: print(e)
class L(list): pass
l = L([3, 1, 2]); heapq.heapify(l); heapq.heappush(l, 0); print(l, type(l), heapq.heappop(l))
l = list(range(5000))
for i in range(12000): l.append(l.pop(0))
print(l[:3], l[-2:], sum(l)); del l[5:4000]; l.insert(2, "x"); print(l[:8], len(l), [l.pop(i % 7) for i in range(9)])

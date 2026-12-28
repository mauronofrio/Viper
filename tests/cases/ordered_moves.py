# OrderedDict: moving and removing at both ends, against a plain model.
import random, time
from collections import OrderedDict
r = random.Random(5)
for keys in (lambda: r.randrange(40), lambda: "k%d" % r.randrange(40), lambda: (r.randrange(6), "x"), lambda: float(r.randrange(30))):
    o, m = OrderedDict(), []
    for step in range(6000):
        op, k = r.randrange(9), keys()
        at = next((i for i, p in enumerate(m) if p[0] == k), -1)
        if op < 3:
            o[k] = step
            if at < 0: m.append((k, step))
            else: m[at] = (k, step)
        elif op < 5:
            last = op == 3
            try: o.move_to_end(k, last)
            except KeyError as e: assert at < 0 and e.args == (k if type(k) is tuple else (k,))
            else:
                p = m.pop(at)
                m.append(p) if last else m.insert(0, p)
        elif op < 7:
            if m: assert o.popitem(last=op == 5) == m.pop(-1 if op == 5 else 0)
        elif op == 7:
            if at >= 0: assert o.pop(k) == m.pop(at)[1]
        elif r.random() < .01: o.clear(); m.clear()
        if step % 50 == 0: assert list(o.items()) == m and list(reversed(o)) == [p[0] for p in m][::-1] and len(o) == len(m), (step, o, m)
        assert (k in o) == any(p[0] == k for p in m)
    print(len(o), list(o.items())[:3])
o = OrderedDict.fromkeys("abc", 1); o.move_to_end("c", last=False); print(o, list(o)); o.move_to_end("c"); print(o)
for f in (lambda: o.move_to_end("z"), lambda: OrderedDict().popitem(), lambda: OrderedDict().popitem(last=False), lambda: o.move_to_end([])):
    try: print(f())
    except Exception as e: print(type(e).__name__, e)
class Log(OrderedDict):
    def __delitem__(s, k): print("del", k); super().__delitem__(k)
    def __getitem__(s, k): print("get", k); return super().__getitem__(k)
    def __setitem__(s, k, v): print("set", k); super().__setitem__(k, v)
l = Log(a=1, b=2, c=3); l.move_to_end("a"); print(l.popitem(), l.popitem(last=False), list(l)); print(l.pop("c"), l.pop("q", 5), l)
l.update({'x': 1}, y=2); l.update([('z', 3)]); l |= {'w': 4}; print(len(l), list(l))
class Plain(OrderedDict): pass
p = Plain([(1, 2)], a=3); p.update({5: 6}); print(p, OrderedDict({1: 2}, b=1), p | {7: 8}, OrderedDict([[1, 2]]))
d = {i: i for i in range(10)}
for i in range(4): del d[i]
d2 = dict(d); d[1] = 5; print(d, d2, list(d), next(iter(d)), {**d}, d.copy(), sorted(d)); print(list(d.items())[0], repr(d), d == {**d2, 1: 5})
t = time.perf_counter(); o = OrderedDict((i, i) for i in range(60000))
for i in range(60000): o.move_to_end(i, last=i % 2)
while o: o.popitem(last=False)
q = {i: i for i in range(60000)}
while q: del q[next(iter(q))]
print("fast", time.perf_counter() - t < 6)

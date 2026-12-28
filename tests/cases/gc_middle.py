# Objects in use while the collector runs, and garbage soon after, must not pile up among the old ones.
import collections
alive = peak = 0
class Node:
    def __init__(self):
        global alive, peak
        self.me, self.next = self, None; alive += 1
        if alive > peak: peak = alive
    def __del__(self):
        global alive
        alive -= 1
old = [[i, []] for i in range(100000)]
window = collections.deque(maxlen=6000)
for i in range(600000):
    n = Node(); n.next = window[-1] if window and i % 50 else None; window.append(n)
import gc                                          # objects of every age go away in any order
gc.collect(); some = [[i] for i in range(50000)]; del some[::3], old[::2]; window.clear(); gc.collect(); more = [[i, some] for i in range(50000)]; del some[::2], more[1::2], old[::5]; gc.collect()
print(sum(x[0] for x in some), sum(x[0] for x in more), sum(x[0] for x in old), alive < 100)
print(len(old), peak < 120000 or peak)

from collections import deque
from decimal import Decimal
class D(deque): pass
class D2(deque):
    def __init__(self, *a, **k): super().__init__(*a, **k); self.q = 1
print(D(maxlen=3).maxlen, D([1, 2]).maxlen, D([1], 5).maxlen, D2([1], maxlen=2).maxlen, D2([1], maxlen=2))
print(hasattr(D(), 'maxlen'), getattr(D([1], 2), 'maxlen'), D([1, 2, 3], 2), D([1, 2, 3], 2).copy().maxlen, type(D([1], 2) + D([3])))
try: D([1]).maxlen = 3
except AttributeError as e: print(e)
for x in [(0, (1, 2), 'x'), (2, (1,), 0), (0, (10,), 0), (0, (1, 'a'), 0), (0, 'ab', 1), (0, (1,)), (0, (1, 2), None), ('0', (1,), 0), (0, (1,), '1'), (0, (True,), 0), (0, [1], 0), (0, (1.0,), 0), (True, (1,), 0), (0, (1,), 1.0), (0, (-1,), 0), (1.0, (1,), 0), (0, 1, 0), (0, (), 'F'), (0, (), 'n'), (0, (1, 2), 'N'), (0, (0, 0, 1), 'N'), 'x', (0, None, 0)]:
    try: print(x, repr(Decimal(x)))
    except Exception as e: print(x, type(e).__name__, e)
    try: print(x, repr(Decimal.from_float(x)))
    except Exception as e: pass

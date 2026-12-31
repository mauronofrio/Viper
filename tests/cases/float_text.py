# The text of floats with few decimals, and of the ones next to them.
import hashlib, json, math, random
print(8582.79, 77.71, 0.3, 1.1, 1e10, 9999999999.5, 0.001, 0.0010, -2.50, 1234567890.1234, 1e-3 / 3)
R = random.Random(5)
h, shown = hashlib.sha256(), 0
for i in range(60000):
    x = R.randint(1, 10 ** R.randint(1, 15)) / 10 ** R.randint(0, 6)
    for y in (x, -math.nextafter(x, 0), math.nextafter(x, 1e300)):
        s = repr(y)
        h.update(s.encode())
        assert float(s) == y and (s[-1] != "0" or s.endswith(".0") or "e" in s), s
print(h.hexdigest(), json.dumps([8582.79, 77.71]))

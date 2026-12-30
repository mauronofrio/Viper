# Numbers of every length around the places where the digits are read and written in groups, also with characters near the digits
from decimal import Decimal, InvalidOperation, getcontext
getcontext().prec = 60
for n in list(range(1, 45)):
    s = ("9081726354" * 5)[:n]; d = Decimal(s); print(n, d + 0, d + 1, d * 1, -d, d - Decimal("9" * n), int(d) == int(s), hash(d) == hash(int(s)), Decimal("1" + "0" * n) - 1, Decimal("0" * n + "7") + 3)
for prec in (1, 2, 8, 9, 16, 17, 19, 20, 28, 37, 38, 39):
    getcontext().prec = prec; print(prec, Decimal("12345678901234567890123456789012345678901") * 1, Decimal(2) / 3, Decimal("99999999999999999999.5") + 0, Decimal("1e-5") + 1)
for t in "/:;?@ ._x٣":
    for p in range(0, 17, 5):
        s = "1234567890123456"[:p] + t + "1234567890123456"[p:]
        try: print(repr(t), p, Decimal(s) + 1)
        except InvalidOperation: print(repr(t), p, "invalid")

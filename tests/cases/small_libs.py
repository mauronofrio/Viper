import bisect
import hashlib
import heapq
import hmac
import locale
import numbers
from fractions import Fraction

h = [5, 1, 4]
heapq.heapify(h)
heapq.heappush(h, 0)
print(heapq.heappop(h), heapq.heappushpop(h, 9), heapq.heapreplace(h, 7), h)
print(list(heapq.merge([1, 4], [2, 3], [0])), list(heapq.merge([4, 1], [3], reverse=True)), list(heapq.merge(["aa"], ["b"], key=len)))
print(heapq.nsmallest(2, [3, 1, 2]), heapq.nlargest(2, ["a", "ccc", "bb"], key=len), heapq.nlargest(1, []))
try:
    heapq.heappop([])
except IndexError as e:
    print(e)
a = [1, 3, 3, 5]
print(bisect.bisect(a, 3), bisect.bisect_left(a, 3), bisect.bisect_left([(1, "a"), (2, "b")], 2, key=lambda r: r[0]))
m = hmac.new(b"key", b"msg", "sha256")
print(m.hexdigest(), m.name, m.digest_size, m.block_size, hmac.digest(b"key", b"msg", hashlib.md5).hex())
c = m.copy()
c.update(b"x")
print(c.digest() != m.digest(), hmac.compare_digest("a", "a"), hmac.compare_digest(b"a", b"b"))
print(isinstance(1, numbers.Integral), isinstance(1.5, numbers.Rational), isinstance(1j, numbers.Complex), isinstance(Fraction(1), numbers.Rational))
try:
    numbers.Complex()
except TypeError as e:
    print(str(e)[:50])
print(locale.setlocale(locale.LC_ALL, "C"), locale.localeconv()["decimal_point"], locale.format_string("%.2f|%d", (1234.5, 7), grouping=True), locale.atof("1.5"), locale.str(2.5))
print(locale.normalize("en_us.utf8"), locale.setlocale(locale.LC_NUMERIC))
try:
    locale.setlocale(locale.LC_ALL, "nowhere_XX")
except locale.Error as e:
    print(e)
print(sorted(["b", "a", "C"], key=locale.strxfrm), locale.strcoll("a", "b") < 0)

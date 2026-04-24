# example.py — Batch 5: list/string methods, set ops, X|Y unions, min/max list

# --- 1. X | Y union syntax ---
def first_int(x: int | str) -> int:
    if isinstance(x, int):
        return x
    return 0

# --- 2. list.insert / index / count ---
def test_list_methods() -> int:
    nums: list[int] = [10, 20, 30]
    nums.insert(1, 15)             # [10, 15, 20, 30]
    idx: int = nums.index(20)
    cnt: int = nums.count(15)
    return idx + cnt               # 2 + 1 = 3

# --- 3. min/max on list ---
def test_min_max() -> int:
    vals: list[int] = [4, 1, 7, 2, 9, 3]
    lo: int = min(vals)
    hi: int = max(vals)
    return hi - lo                 # 9 - 1 = 8

# --- 4. set operators ---
def test_set_ops() -> int:
    a: set[int] = {1, 2, 3, 4}
    b: set[int] = {3, 4, 5, 6}
    u: set[int] = a | b            # {1..6}
    i: set[int] = a & b            # {3,4}
    d: set[int] = a - b            # {1,2}
    x: set[int] = a ^ b            # {1,2,5,6}
    return len(u) + len(i) + len(d) + len(x)  # 6+2+2+4=14

# --- 5. set |= / -= ---
def test_set_inplace() -> int:
    s: set[int] = {1, 2, 3}
    s |= {4, 5}
    s -= {2, 4}
    return len(s)                  # {1,3,5} → 3

# --- 6. string methods ---
def test_str_methods() -> bool:
    word: str = "hello"
    ok1: bool = word.isalpha()
    ok2: bool = "123".isdigit()
    ok3: bool = "   ".isspace()
    z: str = "42".zfill(5)        # "00042"
    lj: str = "hi".ljust(5)       # "hi   "
    rj: str = "hi".rjust(5)       # "   hi"
    c: str = "hi".center(6)       # "  hi  "
    cnt: int = "abcabc".count("bc")  # 2
    rp: str = "hello world".removeprefix("hello ")  # "world"
    rs: str = "hello world".removesuffix(" world")  # "hello"
    return ok1 and ok2 and ok3 and z == "00042" and cnt == 2 and rp == "world" and rs == "hello"

# --- 7. dict.setdefault ---
def test_setdefault() -> int:
    d: dict[str, int] = {}
    v1: int = d.setdefault("a", 10)
    v2: int = d.setdefault("a", 99)
    return v1 + v2                 # 10 + 10 = 20

if __name__ == "__main__":
    print("list methods:", test_list_methods())
    print("min/max:", test_min_max())
    print("set ops:", test_set_ops())
    print("set inplace:", test_set_inplace())
    print("str methods:", test_str_methods())
    print("setdefault:", test_setdefault())

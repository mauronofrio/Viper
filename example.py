# example.py — Batch 11

# --- 1. list + list (concatenation) ---
def test_list_concat() -> int:
    a: list[int] = [1, 2, 3]
    b: list[int] = [4, 5, 6]
    c: list[int] = a + b
    return len(c)  # 6

# --- 2. list * n ---
def test_list_repeat() -> int:
    a: list[int] = [1, 2]
    b: list[int] = a * 3
    return len(b)  # 6

# --- 3. str * n ---
def test_str_repeat() -> int:
    s: str = "ab" * 3
    return len(s)  # 6

# --- 4. str.encode() / bytes.decode() ---
def test_encode_decode() -> int:
    s: str = "hello"
    b: bytes = s.encode()
    t: str = b.decode()
    if t == s:
        return 1
    return 0

# --- 5. @dataclass ---
from dataclasses import dataclass

@dataclass
class Vec2:
    x: float
    y: float

def test_dataclass() -> int:
    v: Vec2 = Vec2(3.0, 4.0)
    if v.x == 3.0 and v.y == 4.0:
        return 1
    return 0

if __name__ == "__main__":
    print("list_concat:", test_list_concat())
    print("list_repeat:", test_list_repeat())
    print("str_repeat:", test_str_repeat())
    print("encode_decode:", test_encode_decode())
    print("dataclass:", test_dataclass())

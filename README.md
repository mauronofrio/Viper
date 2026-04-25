# Viper 🐍➡️⚡

**Viper** is a source-to-source transpiler that converts typed Python into C++17.  
Write Python with full type annotations, get clean, idiomatic C++ output — no runtime, no GC, no interpreter.

---

## Usage

```bash
python viper.py source.py -o output.cpp
g++ -std=c++17 -O2 output.cpp -o output
```

Multiple source files are supported (they are merged into a single translation unit):

```bash
python viper.py main.py utils.py -o output.cpp
```

---

## Requirements

- Python 3.10+ (to run the transpiler)
- A C++17-capable compiler (`g++`, `clang++`, MSVC)

---

## Features

Legend: ✅ supported · ⚠️ partial · ❌ not supported / permanently skipped

### Primitive types

| Python | C++ | Status |
|--------|-----|--------|
| `int` | `int` | ✅ |
| `float` | `double` | ✅ |
| `bool` | `bool` | ✅ |
| `str` | `std::string` | ✅ |
| `bytes` / `bytearray` | `std::vector<uint8_t>` | ✅ |
| `None` (return) | `void` | ✅ |

---

### Collection types

| Python | C++ | Status |
|--------|-----|--------|
| `list[T]` | `std::vector<T>` | ✅ |
| `dict[K, V]` | `std::unordered_map<K, V>` | ✅ |
| `set[T]` | `std::unordered_set<T>` | ✅ |
| `frozenset[T]` | `std::unordered_set<T>` (read-only) | ✅ |
| `tuple[A, B, ...]` | `std::tuple<A, B, ...>` | ✅ |
| `tuple[T, ...]` (homogeneous) | `std::vector<T>` | ✅ |
| `deque[T]` | `std::deque<T>` | ✅ |
| `defaultdict[K, V]` | `std::unordered_map<K, V>` | ✅ |
| `Counter[T]` | `std::unordered_map<T, int>` | ✅ |

---

### Indexing & slicing

| Feature | C++ | Status |
|---------|-----|--------|
| `lst[i]` (positive index) | `operator[]` | ✅ |
| `lst[-1]` / `lst[-N]` | negative index | ✅ |
| `lst[a:b]` / `lst[a:]` / `lst[:b]` | `std::vector` subrange | ✅ |
| `lst[::-1]` / `lst[a:b:step]` | step slice | ✅ |
| `s[i]` (string char) | `std::string(1, s[i])` | ✅ |
| `s[-1]` / `s[-N]` | negative char index | ✅ |
| `s[a:b]` / `s[a:]` / `s[:b]` | `.substr()` | ✅ |
| `s[::-1]` (reverse string) | `std::string(rbegin, rend)` | ✅ |
| `dq[i]` (deque index) | `operator[]` | ✅ |

---

### Type system — advanced

| Feature | C++ | Status |
|---------|-----|--------|
| `Optional[T]` / `T \| None` / `None \| T` | `std::optional<T>` | ✅ |
| `Union[X, Y]` / `X \| Y` | `std::variant<X, Y>` | ✅ |
| `Callable[[A, B], R]` | `std::function<R(A, B)>` | ✅ |
| `TypeVar` + template functions | `template<typename T>` | ✅ |
| `Generic[T]` classes | `template<typename T> class` | ✅ |
| `type alias` (`MyList = list[int]`) | resolved at transpile-time | ✅ |
| `isinstance(x, T)` on `Union` | `std::holds_alternative<T>` | ✅ |
| `isinstance(x, T)` on ordinary classes | compile-time walk | ✅ |
| `isinstance(x, T)` runtime dispatch | — | ❌ needs vtable |
| `Any` | — | ❌ needs type erasure |

---

### Functions

| Feature | C++ | Status |
|---------|-----|--------|
| Typed functions | direct translation | ✅ |
| Default parameters | direct translation | ✅ |
| `*args: T` | `std::vector<T>` param | ✅ |
| `**kwargs` | — | ❌ too dynamic |
| Keyword-only params (`def f(*, x: int)`) | treated as regular C++ params with defaults | ✅ |
| Keyword args in calls (`f(x=1, y=2)`) | reordered to positional | ✅ |
| Nested functions (`def` inside `def`) | `auto f = [&](...) -> T { }` | ✅ |
| Functions as values (`Callable`) | `std::function<...>` | ✅ |
| Generator / `yield` → `Iterator[T]` | collects into `std::vector<T>` | ✅ |
| `@staticmethod` | `static` | ✅ |
| `@classmethod` | `static` (drops `cls`) | ✅ |
| `@property` getter | method `x()` | ✅ |
| `@x.setter` | method `set_x(val)` | ✅ |
| `@abstractmethod` | `virtual ... = 0` | ✅ |
| `@dataclass` | auto `__init__`, `operator==`, `to_string()` | ✅ |
| `@overload` stubs | skipped; actual impl transpiled | ✅ |
| Lambda (annotated args) | `[&](...) -> T { return ...; }` | ✅ |
| Lambda (unannotated) | — | ❌ Python has no type annotations in lambdas |

---

### Control flow

| Feature | C++ | Status |
|---------|-----|--------|
| `if` / `elif` / `else` | `if` / `else if` / `else` | ✅ |
| `while` | `while` | ✅ |
| `for x in range(...)` | `for (int x = ...)` | ✅ |
| `for x in list` | range-for | ✅ |
| `for x in dict` | structured binding loop | ✅ |
| `for x in set` / `frozenset` | range-for | ✅ |
| `for x in deque` | range-for | ✅ |
| `for x in bytes` | `for (uint8_t x : ...)` | ✅ |
| `for k, v in dict.items()` | structured binding | ✅ |
| `for i, v in enumerate(lst)` | index + element | ✅ |
| `for a, b in zip(l1, l2)` | index-based | ✅ |
| `for x in reversed(lst)` | reverse iterators | ✅ |
| `for` / `while` with `else` | block after loop | ✅ |
| `break` / `continue` | direct | ✅ |
| `match` / `case` (Python 3.10+) | `if` / `else if` chain | ✅ |
| `with` statement (RAII) | scoped block | ✅ |
| `with` on user-defined context managers | `__enter__`/`__exit__` + try/catch | ✅ |
| `with A() as a, B() as b:` (multiple items) | nested single-item `with` | ✅ |
| `try` / `except` / `else` | `try` / `catch` / else block | ✅ |
| `for c in str` | iterate chars | ✅ |
| `for x in tuple` | iterate tuple | ❌ heterogeneous tuples only |
| `zip(a, b, c, ...)` (3+ args) | index-based min-size loop | ✅ |
| Ternary `x if c else y` | `c ? x : y` | ✅ |
| Walrus `:=` | side-effect + return | ✅ |
| Chained comparisons `1 < x < 10` | `(1<x && x<10)` | ✅ |
| List/dict/set comprehension (multi-`for`) | nested loops | ✅ |

---

### Classes & OOP

| Feature | C++ | Status |
|---------|-----|--------|
| Class with fields and methods | `class` with public members | ✅ |
| Single inheritance | `: public Parent` | ✅ |
| Multiple inheritance | `: public A, public B`; method/field lookup traverses all bases | ✅ |
| `super().__init__(...)` | `Parent::Parent(...)` in init list | ✅ |
| `super().method(...)` | `Parent::method(...)` | ✅ |
| Virtual methods | `virtual` | ✅ |
| `__init__` | constructor | ✅ |
| `__del__` | destructor `~ClassName()` | ✅ |
| `__str__` / `__repr__` | `to_string()` | ✅ |
| `__eq__`, `__lt__`, `__le__`, etc. | `operator==`, `operator<`, etc. | ✅ |
| `__add__`, `__sub__`, `__mul__`, etc. | `operator+`, `-`, `*`, etc. | ✅ |
| `__iadd__`, `__isub__`, etc. | `operator+=`, `-=`, etc. | ✅ |
| `__neg__`, `__pos__` | unary `operator-`, `+` | ✅ |
| `__len__` | `size()` | ✅ |
| `obj.attr = val` (public field) | direct assignment | ✅ |
| Default constructor (for derived classes) | auto-emitted | ✅ |
| `Enum` / `IntEnum` | `enum class` | ✅ |
| `NamedTuple` | struct with positional fields | ✅ |
| `Protocol` | transparent base | ⚠️ |
| Class variables (`typing.ClassVar[T]`) | `static` member + out-of-class def | ✅ |
| `__bool__` | `explicit operator bool() const` | ✅ |
| `__int__` / `__float__` | `explicit operator int/double() const` | ✅ |
| `__getitem__` | `T operator[](K key) const` | ✅ |
| `__setitem__` | `void set_item(K key, V val)` | ✅ |
| `__contains__` | `bool contains(T val) const` | ✅ |
| `__hash__` | `_hash_()` + `std::hash<T>` specialization | ✅ |
| `__slots__` | — | ❌ |

---

### Exception handling

| Feature | C++ | Status |
|---------|-----|--------|
| `try` / `except` / `finally` | `try` / `catch` | ✅ |
| `raise ExcType(msg)` | `throw cpp_type(msg)` | ✅ |
| `raise` (re-raise) | `throw` | ✅ |
| `except (A, B)` | multiple `catch` blocks (body duplicated) | ✅ |
| `assert cond` / `assert cond, msg` | `if (!cond) throw std::runtime_error(...)` | ✅ |
| Custom exception classes | inherits from `std::exception` | ✅ |

---

### Operators

| Python | C++ | Status |
|--------|-----|--------|
| `+`, `-`, `*`, `/`, `//`, `%`, `**` | direct / `std::pow` | ✅ |
| `&`, `\|`, `^`, `~`, `<<`, `>>` (int) | direct | ✅ |
| `s1 \| s2`, `s1 & s2`, `s1 - s2`, `s1 ^ s2` (set) | lambda inline | ✅ |
| `s \|=`, `s &=`, `s -=`, `s ^=` (set) | loop inline | ✅ |
| `not`, `and`, `or` | `!`, `&&`, `\|\|` | ✅ |
| `is None` / `is not None` | `.has_value()` check | ✅ |
| `in` / `not in` list | `std::find` | ✅ |
| `in` / `not in` dict | `.count()` | ✅ |
| `in` / `not in` set / frozenset | `.count()` | ✅ |
| `in` / `not in` deque | `std::find` | ✅ |
| `in` / `not in` string | `.find() != npos` | ✅ |
| `str * int` | repeat string | ✅ |
| `list * int` | repeat list | ✅ |
| Augmented assign (`+=`, `-=`, …) on numerics | direct | ✅ |
| Augmented assign on `str` (`+=`) | direct | ✅ |
| Augmented assign on subscript (`d[k] +=`) | direct | ✅ |
| Augmented assign on user class (dunder) | via `operator+=` etc. | ✅ |

---

### Built-in functions

| Python | C++ | Status |
|--------|-----|--------|
| `print(...)` | `std::cout << ... << std::endl` | ✅ |
| `print(..., sep=s, end=e)` | sep/end args | ✅ |
| `len(x)` | `(int)x.size()` | ✅ |
| `range(n)` / `range(a,b)` / `range(a,b,s)` | `for` loop or `std::vector<int>` | ✅ |
| `abs(x)` | `std::abs(x)` | ✅ |
| `min(a, b)` / `max(a, b)` | `std::min` / `std::max` | ✅ |
| `min(lst)` / `max(lst)` | `*std::min_element` / `*std::max_element` | ✅ |
| `min(lst, key=...)` / `max(lst, key=...)` | custom comparator lambda | ✅ |
| `sum(lst)` | accumulate lambda | ✅ |
| `sum(lst, start)` | start arg | ✅ |
| `any(lst)` / `all(lst)` | short-circuit lambda | ✅ |
| `sorted(lst)` | copy + `std::sort` | ✅ |
| `sorted(lst, key=..., reverse=...)` | key/reverse args | ✅ |
| `reversed(lst)` | reverse iterators | ✅ |
| `enumerate(lst)` | index + element loop | ✅ |
| `enumerate(lst, start=N)` | custom start | ✅ |
| `zip(l1, l2)` | index-based loop | ✅ |
| `zip(l1, l2, l3, ...)` (3+ args) | index-based min-size loop | ✅ |
| `map(f, lst)` | transform lambda | ✅ |
| `filter(f, lst)` | filter lambda | ✅ |
| `input(prompt?)` | `std::getline` lambda | ✅ |
| `int(x)` / `float(x)` / `str(x)` | cast / `std::stoi` / `std::to_string` | ✅ |
| `int(s, base)` | `std::stoi(s, nullptr, base)` | ✅ |
| `round(x)` / `round(x, n)` | `std::round` | ✅ |
| `pow(x, y)` | `std::pow` | ✅ |
| `chr(n)` | `std::string(1, (char)n)` | ✅ |
| `ord(c)` | `(int)(c[0])` | ✅ |
| `isinstance(x, T)` | compile-time / `holds_alternative` | ✅ |
| `assert` | `if (!cond) throw` | ✅ |
| `del d[k]` | `.erase(k)` | ✅ |
| `del x` (Optional) | `x = std::nullopt` | ✅ |
| `global` / `nonlocal` | no-op (scope access works) | ✅ |
| `type(x)` | — | ❌ |
| `hasattr` / `getattr` / `setattr` | — | ❌ |
| `vars()` / `dir()` | — | ❌ |

---

### String methods

| Method | C++ | Status |
|--------|-----|--------|
| `.upper()` / `.lower()` | `std::transform` | ✅ |
| `.strip()` / `.lstrip()` / `.rstrip()` | find first/last non-ws | ✅ |
| `.split(sep)` | manual find loop | ✅ |
| `.join(lst)` | manual loop | ✅ |
| `.replace(old, new)` | manual find+replace loop | ✅ |
| `.find(sub)` | `.find()` + npos check | ✅ |
| `.startswith(s)` / `.endswith(s)` | `.compare()` | ✅ |
| `.count(sub)` | find loop | ✅ |
| `.isdigit()` / `.isalpha()` / `.isspace()` | `std::all_of` + `::is*` | ✅ |
| `.isupper()` / `.islower()` / `.isalnum()` | `std::all_of` + `::is*` | ✅ |
| `.zfill(n)` | insert `'0'` | ✅ |
| `.ljust(n)` / `.rjust(n)` / `.center(n)` | pad with char | ✅ |
| `.removeprefix(s)` / `.removesuffix(s)` | compare + substr | ✅ |
| f-strings with `{x}`, `{x:.2f}`, `{x:>10}` | `std::ostringstream` | ✅ |
| `.format(...)` (literal receiver) | `+` chain via ostringstream | ✅ |
| `.split()` (no arg — split on whitespace) | `std::istringstream` lambda | ✅ |
| `.encode()` | `std::vector<uint8_t>` (ASCII/UTF-8) | ✅ |
| `.decode()` | `std::string` from bytes | ✅ |

---

### List methods

| Method | C++ | Status |
|--------|-----|--------|
| `.append(x)` | `.push_back(x)` | ✅ |
| `.pop()` | `.pop_back()` | ✅ |
| `.insert(i, x)` | `.insert(begin()+i, x)` | ✅ |
| `.extend(lst)` | `.insert(end, ...)` | ✅ |
| `.clear()` | `.clear()` | ✅ |
| `.reverse()` | `std::reverse` | ✅ |
| `.sort()` | `std::sort` | ✅ |
| `.index(x)` | `std::find` distance | ✅ |
| `.count(x)` | `std::count` | ✅ |
| `.pop(i)` (by index) | lambda + `.erase(begin()+i)` | ✅ |
| `.remove(x)` | `std::find` + `.erase()` | ✅ |
| `.copy()` | copy constructor | ✅ |
| `lst1 + lst2` | concatenation lambda | ✅ |
| `lst * n` / `n * lst` | repeat lambda | ✅ |

---

### Dict methods

| Method | C++ | Status |
|--------|-----|--------|
| `d[k]` (read/write) | `operator[]` | ✅ |
| `.get(k, default)` | ternary `.count()` | ✅ |
| `.get(k)` | `optional` | ✅ |
| `.setdefault(k, default)` | lambda + `.count()` | ✅ |
| `.update(other)` | loop merge | ✅ |
| `.pop(k)` | `.erase(k)` | ✅ |
| `.clear()` | `.clear()` | ✅ |
| `for k in d` | structured binding | ✅ |
| `for k in d.keys()` | structured binding | ✅ |
| `for v in d.values()` | structured binding | ✅ |
| `for k, v in d.items()` | structured binding | ✅ |
| `k in d` / `k not in d` | `.count()` | ✅ |
| `.keys()` / `.values()` as values | lambda → `std::vector` | ✅ |

---

### Set / frozenset methods

| Method | C++ | Status |
|--------|-----|--------|
| `.add(x)` | `.insert(x)` | ✅ |
| `.remove(x)` / `.discard(x)` | `.erase(x)` | ✅ |
| `.clear()` | `.clear()` | ✅ |
| `x in s` / `x not in s` | `.count()` | ✅ |
| `s1 \| s2`, `s1 & s2`, `s1 - s2`, `s1 ^ s2` | lambda inline | ✅ |
| `s \|=`, `s &=`, `s -=`, `s ^=` | loop inline | ✅ |
| `.union()`, `.intersection()`, `.difference()`, `.symmetric_difference()` | lambda inline | ✅ |
| `.issubset()` / `.issuperset()` / `.isdisjoint()` | lambda inline | ✅ |
| `.copy()` | copy constructor | ✅ |

---

### Deque methods

| Method | C++ | Status |
|--------|-----|--------|
| `.append(x)` | `.push_back(x)` | ✅ |
| `.appendleft(x)` | `.push_front(x)` | ✅ |
| `.pop()` | `.pop_back()` | ✅ |
| `.popleft()` | `.pop_front()` | ✅ |
| `.extend(lst)` | insert at end | ✅ |
| `.extendleft(lst)` | push_front loop (reversed) | ✅ |
| `.remove(x)` | `std::find` + `.erase()` | ✅ |
| `.clear()` | `.clear()` | ✅ |
| `.rotate(n)` | `std::rotate` | ✅ |
| `dq[i]` subscript read | `operator[]` | ✅ |
| `.maxlen` | — | ❌ |

---

### Import system

| Feature | Status |
|---------|--------|
| Multi-file transpilation | ✅ |
| Recursive import resolution | ✅ |
| Stubs: `math`, `random`, `time`, `sys`, `os` | ✅ |
| Stubs: `requests` (GET/POST/PUT, `Response`) | ✅ |
| Stubs: `typing`, `dataclasses`, `collections`, `enum`, `itertools` | ✅ |
| `from x import y as z` aliases | ✅ |
| Graceful degradation (skip untranslatable items) | ✅ |
| `itertools.chain(a, b)` | concat lists via lambda | ✅ |
| `itertools.product(a, b)` | nested loops → `list[tuple[A,B]]` | ✅ |
| Third-party packages (besides `requests`) | ❌ needs manual stub |

---

### Planned / not yet implemented

| Feature | Notes |
|---------|-------|
| `**kwargs` | ❌ permanently skipped — too dynamic |
| `Any` | ❌ permanently skipped — needs type erasure |
| `async` / `await` | ❌ permanently skipped — needs C++20 coroutines |
| `isinstance()` runtime on ordinary classes | ❌ permanently skipped — needs virtual dispatch |

---

## Example

**Input (`example.py`)**

```python
from typing import Generic, TypeVar

T = TypeVar('T')

class Stack(Generic[T]):
    items: list[T]

    def __init__(self) -> None:
        self.items = []

    def push(self, item: T) -> None:
        self.items.append(item)

    def pop(self) -> T:
        return self.items.pop()

    def is_empty(self) -> bool:
        return len(self.items) == 0

if __name__ == "__main__":
    s: Stack[int] = Stack[int]()
    s.push(1)
    s.push(2)
    s.push(3)
    while not s.is_empty():
        print(s.pop())
```

**Output (`example_out.cpp`)**

```cpp
#include <iostream>
#include <string>
#include <vector>
// ...

template<typename T>
class Stack {
public:
    std::vector<T> items;

    Stack() {}

    void push(T item) {
        this->items.push_back(item);
    }

    T pop() {
        return [&]() -> T { auto _t = this->items.back();
            this->items.pop_back(); return _t; }();
    }

    bool is_empty() {
        return (int)this->items.size() == 0;
    }
};

int main() {
    Stack<int> s = Stack<int>();
    s.push(1);
    s.push(2);
    s.push(3);
    while (!s.is_empty()) {
        std::cout << s.pop() << std::endl;
    }
    return 0;
}
```

---

## License

Dual-licensed: **AGPL v3** (open source) and a **commercial license** for proprietary use.  
See `LICENSE` for details.

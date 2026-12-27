def f(n: int) -> int:
    total = 0
    names = ["a", "b"]
    for i, s in enumerate(names):
        total += i + len(s)
    return total + n
if __name__ == "__main__":
    print(f(3))

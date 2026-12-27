def f(a: int, b: int) -> int:
    return a // b
def g(a: int, b: int) -> int:
    return a % b
def h(a: int, b: int) -> float:
    return a / b
if __name__ == "__main__":
    print(f(-7, 2), g(-7, 3), h(7, 2))

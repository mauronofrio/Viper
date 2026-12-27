def fact(n: int) -> int:
    r: int = 1
    for i in range(1, n + 1):
        r *= i
    return r
if __name__ == "__main__":
    print(fact(15))
    print(2 ** 40)

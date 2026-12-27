def add(l: list[int]) -> None:
    l.append(99)
if __name__ == "__main__":
    a: list[int] = [1, 2]
    b: list[int] = a
    b.append(3)
    add(a)
    print(a, b)

# example.py

def add(a: int, b: int) -> int:
    c = a + b
    return c

def abba() -> None:
    x = 5
    y = 7

    if x < y:
        print("x is smaller")
    else:
        print("x is not smaller")

    i = 0
    while i < 3:
        print("i =", i)
        i = i + 1

    for j in range(3):
        print("j =", j)

    z = add(x, y)
    print("z =", z)


if __name__ == "__main__":
    abba()

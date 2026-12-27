from typing import Iterator
def nat() -> Iterator[int]:
    n: int = 0
    while True:
        yield n
        n += 1
if __name__ == "__main__":
    for x in nat():
        if x > 3:
            break
        print(x)

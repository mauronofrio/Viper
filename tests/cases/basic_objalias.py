class P:
    x: int
    def __init__(self, x: int) -> None:
        self.x = x
def bump(p: P) -> None:
    p.x += 1
if __name__ == "__main__":
    a: P = P(1)
    b: P = a
    b.x = 10
    bump(a)
    print(a.x, b.x)

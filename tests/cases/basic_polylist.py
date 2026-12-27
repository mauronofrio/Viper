class A:
    def name(self) -> str:
        return "A"
class B(A):
    def name(self) -> str:
        return "B"
if __name__ == "__main__":
    xs: list[A] = [A(), B()]
    for x in xs:
        print(x.name())

if __name__ == "__main__":
    a: list[int] = [1, 2]
    i: int = 5
    try:
        print(a[i])
    except IndexError:
        print("index error")
    d: dict[str, int] = {"a": 1}
    try:
        print(d["zz"])
    except KeyError:
        print("key error")

def d(a: int, b: int) -> int:
    return a // b
if __name__ == "__main__":
    try:
        print(d(1, 0))
    except ZeroDivisionError as e:
        print("zero:", e)

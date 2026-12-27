def f(x: int) -> int:
    try:
        if x > 0:
            return 1
        raise ValueError("neg")
    except ValueError as e:
        print("caught", e)
        return 2
    finally:
        print("fin")
if __name__ == "__main__":
    print(f(1)); print(f(-1))

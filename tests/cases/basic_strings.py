if __name__ == "__main__":
    s: str = "a,b,,c"
    print(s.split(","))
    print("hello world".title(), "abc".capitalize())
    print("héllo"[1], len("héllo"))
    print("x=%d" % 5)
    print(f"{1234567:,} {255:x} {5:03d} {0.5:.1%}")

if __name__ == "__main__":
    d: dict[str, int] = {}
    for w in ["zeta", "alpha", "mid", "beta"]:
        d[w] = len(w)
    for k, v in d.items():
        print(k, v)
    print(d)

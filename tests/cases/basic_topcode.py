N: int = 4
xs: list[int] = [i * i for i in range(N)]
print(sum(xs))
for x in xs:
    print(x)

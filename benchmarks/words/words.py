count = {}
for r in range(500000):
    for w in ("the quick brown fox " + str(r % 1000)).split():
        count[w] = count.get(w, 0) + 1
print(len(count), count["the"], count["7"])

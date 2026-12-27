import os
p = "viper_test_tmp.txt"
with open(p, "w", encoding="utf-8") as f:
    f.write("riga 1\nperché\n"); print("x", 5, file=f)
with open(p, encoding="utf-8") as f: print(f.read())
with open(p, encoding="utf-8") as f:
    for i, line in enumerate(f): print(i, line.rstrip(), len(line))
with open(p, "a", encoding="utf-8") as f: f.writelines(["a\n", "b"])
f = open(p, encoding="utf-8"); print(f.readline(), f.readlines()); f.close()
try: f.read()
except ValueError as e: print(e)
print(os.path.exists(p), os.path.getsize(p) > 5); os.remove(p); print(os.path.exists(p))
try: os.remove(p)
except FileNotFoundError: print("gone")

# Threads reading and writing the same file: nothing is lost and nothing comes twice. (Lines torn by CPython's own buffer are not compared.)
import os, tempfile, threading
name = os.path.join(tempfile.mkdtemp(), "f.bin"); N = 40000
with open(name, "wb") as f: f.write(b"".join(b"%07d\n" % i for i in range(N)))
def run(k, work):
    ts = [threading.Thread(target=work) for _ in range(k)]; [t.start() for t in ts]; [t.join() for t in ts]
for buffering in (-1, 0):
    got = []; lock = threading.Lock()
    with open(name, "rb", buffering=buffering) as f:
        def read():
            mine = []
            while x := f.read(8): mine.append(x)
            with lock: got.extend(mine)
        run(6, read)
    print(len(got), sorted(got) == [b"%07d\n" % i for i in range(N)])
with open(name, "wb") as f:
    def write():
        for i in range(5000): f.write(b"x" * 9 + b"\n")
    run(6, write)
lines = open(name, "rb").read().split(b"\n"); print(len(lines), sorted(set(lines)))
with open(name, "w", newline="\n") as f:
    def text():
        for i in range(3000): f.write("è" * 5 + "\n")
    run(5, text)
print(len(open(name, encoding=f.encoding).read()), sorted(set(open(name, encoding=f.encoding).read().split("\n"))))

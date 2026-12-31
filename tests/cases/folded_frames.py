# A chain of coroutines goes on from its last one: what looks at the frames in the meantime must not spoil those of the others.
import sys


class Step:
    def __await__(self):
        yield 1


def names():
    f, out = sys._getframe(1), []
    while f:
        out.append(f.f_code.co_name)
        f = f.f_back
    return out


async def last(n):
    for i in range(2):
        await Step()
    return names()


async def middle(n, top):
    if n:
        r = await middle(n - 1, top)
    else:
        r = await last(n)
    junk = [bytearray(48 * k) for k in range(1, 9)]      # takes the memory that was given back
    c = top[0]
    return r, names(), c.cr_frame.f_lineno > 0, c.cr_running, len(junk)


def run(n):
    top = []
    top.append(middle(n, top))
    k = 0
    while True:
        try:
            k += top[0].send(None)
        except StopIteration as e:
            return k, e.value


for n in range(5):
    print(run(n))

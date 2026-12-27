import operator, functools
class G:
    cat = operator.add
    ln = len; srt = sorted; up = str.upper
    sf = staticmethod(lambda a, b: a + b)
    lam = lambda self, x: x
    def __init__(s): s.own = lambda x: x * 2
g = G(); print(G.cat(1, 2), g.sf(1, 2), g.lam(5), g.own(4))
print(g.cat(1, 2), G().ln([1]), g.srt([2, 1]))

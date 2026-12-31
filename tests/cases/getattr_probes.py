import sys, pickle
class M:
    def __init__(self): self.a = 1
    def __getattr__(self, item):
        private = object.__getattribute__(self, '__dict__')
        if item in private: return 1
        else:
            if hasattr(self.__class__, item):
                return super().__getattribute__(item)
            else:
                raise AttributeError(f'{type(self).__name__!r} object has no attribute {item!r}')
    def __iter__(self): yield from [(k, v) for k, v in self.__dict__.items()]
class Meta(type):
    def __getattr__(self, item):
        p = self.__dict__.get('__priv__')
        if p and item in p: return p[item]
        raise AttributeError(item)
class N(metaclass=Meta):
    def __init__(self): self.x = 1
print(dict(M())); print(dict(M(), z=3)); d = {}; d.update(M()); print(d)
print(pickle.loads(pickle.dumps(N())).x)
import copy; print(copy.copy(N()).x, copy.deepcopy(N()).x)
def ns(depth=1):
    f = sys._getframe(depth); return {k: v for k, v in f.f_locals.items()}
def outer():
    class Foo: pass
    class Bar: pass
    print(sorted(ns()))
    print(sorted(ns()))
def o2():
    class Foo: pass
    class Bar(Foo): x: 'Baz'
    def rebuild(): return sorted(ns(2))
    class Baz: pass
    print(rebuild())
outer(); o2()
class G:
    def __getattr__(self, n):
        if n == 'keys': return lambda: ['a', 'b']
        if n == 'b': return 5
        raise AttributeError(n)
    def __getitem__(self, k): return k * 2
print(dict(G()), dict(**G()))
class Raises:
    def __getattr__(self, n): raise ValueError(n)
for f in (lambda: dict(Raises()), lambda: dict(**Raises()), lambda: dict(**M())):
    try: print(f())
    except Exception as e: print(type(e).__name__, e)
class Pt:
    __match_args__ = 'a', 'q'
    a = 1
    def __getattr__(self, n): raise AttributeError(n)
match Pt():
    case Pt(1, 2): print('no')
    case Pt(q=3): print('no')
    case Pt(1): print('yes')
class GA:
    def __getattr__(self, n):
        if n == '__getnewargs_ex__': return lambda: ((1,), {})
        raise AttributeError(n)
    def __new__(cls, *a): print('new', a); return object.__new__(cls)
copy.copy(GA())
class NoP(type):
    pass
class D3(metaclass=Meta): pass
class D4(D3): y = 2
print(D4.y)

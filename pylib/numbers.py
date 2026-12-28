from abc import ABCMeta


class Number(metaclass=ABCMeta):
    __hash__ = None


class Complex(Number): pass


Complex.register(complex)


class Real(Complex):
    @property
    def real(self): return +self

    @property
    def imag(self): return 0

    def conjugate(self): return +self
    def __divmod__(self, o): return (self // o, self % o)
    def __rdivmod__(self, o): return (o // self, o % self)


class Rational(Real):
    def __float__(self): return int(self.numerator) / int(self.denominator)


class Integral(Rational):
    def __int__(self): raise NotImplementedError
    def __index__(self): return int(self)
    def __float__(self): return float(int(self))

    @property
    def numerator(self): return +self

    @property
    def denominator(self): return 1


Complex.register(complex)
Real.register(float)
Integral.register(int)

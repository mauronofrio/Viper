"""numpy.random: the same generators as numpy, so a seed gives the same numbers."""
import math
import operator
import os

import _nd
import numpy as np


def _words(x):
    if isinstance(x, (int, np.integer)):
        x = int(x)
        if x < 0:
            raise ValueError("expected non-negative integer")
        w = [x & 0xFFFFFFFF]
        while x > 0xFFFFFFFF:
            x >>= 32
            w.append(x & 0xFFFFFFFF)
        return w
    return [w for v in x for w in _words(v)]


class SeedSequence:
    def __init__(self, entropy=None, *, spawn_key=(), pool_size=4, n_children_spawned=0):
        self.entropy = int.from_bytes(os.urandom(16), "little") if entropy is None else entropy
        self.spawn_key, self.pool_size, self.n_children_spawned = tuple(spawn_key), pool_size, n_children_spawned
        self._entropy = _words(self.entropy)

    def _state(self, n): return _nd.seed_words(self._entropy, _words(self.spawn_key), n)

    def generate_state(self, n_words, dtype=np.uint32):
        if np.dtype(dtype) == np.uint64:
            w = self._state(2 * n_words)
            return np.array([a | b << 32 for a, b in zip(w[::2], w[1::2])], np.uint64)
        return np.array(self._state(n_words), np.uint32)

    def spawn(self, n_children):
        k = self.n_children_spawned
        self.n_children_spawned += n_children
        return [SeedSequence(self.entropy, spawn_key=self.spawn_key + (i,)) for i in range(k, k + n_children)]

    def __repr__(self): return f"SeedSequence(\n    entropy={self.entropy},\n)"


class BitGenerator: pass


class PCG64(BitGenerator):
    def __init__(self, seed=None):
        self.seed_seq = seed if isinstance(seed, SeedSequence) else SeedSequence(seed)
        self._s = _nd.pcg64(self.seed_seq._state(8))

    @property
    def state(self):
        s = self._s.tolist()
        return {"bit_generator": "PCG64", "state": {"state": s[1] << 64 | s[2], "inc": s[3] << 64 | s[4]}, "has_uint32": s[5], "uinteger": s[6]}

    @state.setter
    def state(self, v):
        m, a, i = 2 ** 64 - 1, v["state"]["state"], v["state"]["inc"]
        self._s[:] = np.array([0, a >> 64, a & m, i >> 64, i & m, v["has_uint32"], v["uinteger"]], np.uint64)


class MT19937(BitGenerator):
    def __init__(self, seed=None):
        q = seed if isinstance(seed, SeedSequence) else SeedSequence(seed)
        self._s = _nd.mt19937(0)
        self._s[4:] = q.generate_state(624, np.uint32).astype(np.uint64)
        self._s[4] = 0x80000000


def __getattr__(name): raise AttributeError(f"module 'numpy.random' has no attribute {name!r} in Viper")


def _size(size, *params):
    if size is None:
        return np.broadcast_shapes(*[p.shape for p in params]) if params else ()
    return tuple(int(x) for x in size) if hasattr(size, "__iter__") else (operator.index(size),)


def _need(ok, text):
    if not np.all(ok):
        raise ValueError(text)


class _Draws:
    """The distributions common to the two interfaces."""

    def _d(self, kind, a=0.0, b=0.0, size=None):
        a, b = np.asarray(a, np.float64), np.asarray(b, np.float64)
        r = _nd.rng_draw(self._s, kind, a, b, _size(size, a, b))
        if not r.ndim and size is None:
            return r.item()
        return r

    def normal(self, loc=0.0, scale=1.0, size=None):
        _need(~np.signbit(scale), "scale < 0")
        return self._d(1, loc, scale, size)

    def uniform(self, low=0.0, high=1.0, size=None):
        d = np.subtract(high, low, dtype=np.float64)
        if not np.all(np.isfinite(d)):
            raise OverflowError("high - low range exceeds valid bounds")
        if isinstance(self, Generator):
            _need(~np.signbit(d), "high - low < 0")
        return self._d(2, low, d, size)

    def exponential(self, scale=1.0, size=None):
        _need(~np.signbit(scale), "scale < 0")
        return self._d(3, scale, 0.0, size)

    def standard_exponential(self, size=None): return self._d(3, 1.0, 0.0, size)

    def gamma(self, shape, scale=1.0, size=None):
        _need(np.greater_equal(shape, 0), "shape < 0")
        _need(np.greater_equal(scale, 0), "scale < 0")
        return self._d(4, shape, scale, size)

    def standard_gamma(self, shape, size=None): return self.gamma(shape, 1.0, size)

    def beta(self, a, b, size=None):
        _need(np.greater(a, 0), "a <= 0")
        _need(np.greater(b, 0), "b <= 0")
        return self._d(5, a, b, size)

    def chisquare(self, df, size=None):
        _need(np.greater(df, 0), "df <= 0")
        return self._d(6, df, 0.0, size)

    def lognormal(self, mean=0.0, sigma=1.0, size=None):
        _need(~np.signbit(sigma), "sigma < 0")
        return self._d(7, mean, sigma, size)

    def laplace(self, loc=0.0, scale=1.0, size=None): return self._d(8, loc, scale, size)
    def weibull(self, a, size=None): return self._d(9, a, 0.0, size)
    def logistic(self, loc=0.0, scale=1.0, size=None): return self._d(10, loc, scale, size)
    def standard_t(self, df, size=None):
        _need(np.greater(df, 0), "df <= 0")
        return self._d(11, df, 0.0, size)
    def gumbel(self, loc=0.0, scale=1.0, size=None): return self._d(12, loc, scale, size)
    def pareto(self, a, size=None): return self._d(13, a, 0.0, size)
    def rayleigh(self, scale=1.0, size=None): return self._d(14, scale, 0.0, size)
    def power(self, a, size=None): return self._d(15, a, 0.0, size)
    def standard_cauchy(self, size=None): return self._d(16, 0.0, 0.0, size)

    def triangular(self, left, mode, right, size=None):
        _need(np.less_equal(left, mode), "left > mode")
        _need(np.less_equal(mode, right), "mode > right")
        _need(np.not_equal(left, right), "left == right")
        l, m, r = (np.asarray(x, np.float64) for x in (left, mode, right))
        s = _size(size, l, m, r)
        u = _nd.rng_draw(self._s, 0, np.float64(0), np.float64(0), s)
        base, lb, rb = r - l, m - l, r - m
        x = np.where(u <= lb / base, l + np.sqrt(u * (lb * base)), r - np.sqrt((1.0 - u) * (rb * base)))
        return x.item() if size is None and not x.ndim else x

    def poisson(self, lam=1.0, size=None):
        _need(np.greater_equal(lam, 0), "lam < 0 or lam is NaN")
        return self._int(self._d(20, lam, 0.0, size))

    def binomial(self, n, p, size=None):
        _need(np.greater_equal(n, 0), "n < 0")
        _need(np.logical_and(np.greater_equal(p, 0), np.less_equal(p, 1)), "p < 0, p > 1 or p is NaN")
        return self._int(self._d(21, n, p, size))

    def geometric(self, p, size=None):
        _need(np.logical_and(np.greater(p, 0), np.less_equal(p, 1)), "p <= 0, p > 1 or p contains NaNs")
        return self._int(self._d(22, p, 0.0, size))

    def _int(self, x): return x

    def multinomial(self, n, pvals, size=None):
        p = np.asarray(pvals, np.float64)
        if p[:-1].sum() > 1.0 + 1e-12:
            raise ValueError("sum(pvals[:-1]) > 1.0")
        s = () if size is None else _size(size)
        out = np.zeros(s + p.shape, np.int64)
        for i in np.ndindex(*s):
            left, rest = int(n), 1.0
            for j, q in enumerate(p.tolist()[:-1]):
                k = int(_nd.rng_draw(self._s, 21, np.float64(left), np.float64(q / rest), ()))
                out[i + (j,)] = k
                left -= k
                if left <= 0:
                    break
                rest -= q
            if left > 0:
                out[i + (len(p) - 1,)] = left
        return self._int(out)

    def dirichlet(self, alpha, size=None):
        a = np.asarray(alpha, np.float64)
        _need(a > 0, "alpha <= 0")
        s = () if size is None else _size(size)
        g = _nd.rng_draw(self._s, 4, a, np.float64(1), s + a.shape)
        return g * (1 / g.sum(-1, keepdims=True))

    def multivariate_normal(self, mean, cov, size=None, check_valid="warn", tol=1e-8, *, method="svd"):
        mean, cov = np.asarray(mean, np.float64), np.asarray(cov, np.float64)
        s = () if size is None else _size(size)
        x = self._d(1, 0.0, 1.0, s + (len(mean),)).reshape(-1, len(mean))
        u, w, v = np.linalg.svd(cov)
        return ((x @ (np.sqrt(w)[:, None] * v)) + mean).reshape(s + (len(mean),))

    def bytes(self, length): return _nd.rng_bytes(self._s, length)

    def _bounds(self, low, high, dtype, endpoint, size):
        d = np.dtype(dtype)
        if d.kind not in "iub":
            raise TypeError(f"Unsupported dtype {d!r} for {'integers' if isinstance(self, Generator) else 'randint'}")
        if high is None:
            low, high = 0, low
        lo_ok, hi_ok = (0, 1) if d.kind == "b" else (int(np.iinfo(d).min), int(np.iinfo(d).max))
        if not np.ndim(low) and not np.ndim(high):
            low, high = int(low), int(high) - (0 if endpoint else 1)
            if low < lo_ok:
                raise ValueError(f"low is out of bounds for {d}")
            if high > hi_ok:
                raise ValueError(f"high is out of bounds for {d}")
            if low > high:
                raise ValueError("low > high" if endpoint else "low >= high")
            a, b = np.array(low - 2 ** 64 if low >= 2 ** 63 else low, np.int64), np.array(high - low, np.uint64)
        else:
            a, h = np.asarray(low).astype(np.int64), np.asarray(high).astype(np.int64) - (0 if endpoint else 1)
            if np.any(a > h):
                raise ValueError("low > high" if endpoint else "low >= high")
            b = (h - a).astype(np.uint64)
        return _nd.rng_integers(self._s, a, b, _size(size, a, b), np.dtype(dtype).num_)

    def shuffle(self, x, axis=0):
        n = len(x)
        if isinstance(x, np.ndarray):
            if not x.ndim:
                raise TypeError("shuffle requires ndim >= 1")
            y = np.moveaxis(x, axis, 0)
            y[...] = y[_nd.rng_shuffle(self._s, len(y), 1, True, None)]
            return
        x[:] = [x[i] for i in _nd.rng_shuffle(self._s, n, 1, True, None).tolist()]

    def _weights(self, p, n):
        p = np.asarray(p, np.float64)
        if p.ndim != 1:
            raise ValueError("p must be 1-dimensional" if isinstance(self, Generator) else "'p' must be 1-dimensional")
        if len(p) != n:
            raise ValueError("a and p must have same size" if isinstance(self, Generator) else "'a' and 'p' must have same size")
        t = math.fsum(p.tolist())
        if t != t:
            raise ValueError("Probabilities contain NaN" if isinstance(self, Generator) else "probabilities contain NaN")
        if (p < 0).any():
            raise ValueError("Probabilities are not non-negative" if isinstance(self, Generator) else "probabilities are not non-negative")
        if abs(t - 1.0) > 1.4901161193847656e-08:
            raise ValueError("Probabilities do not sum to 1. See Notes section of docstring for more information." if isinstance(self, Generator) else "probabilities do not sum to 1")
        return p

    def _pick(self, p, s, replace):
        n = math.prod(s)
        if replace:
            c = p.cumsum()
            c = c / c[-1]
            return np.asarray(np.searchsorted(c, _nd.rng_draw(self._s, 0, np.float64(0), np.float64(0), s), side="right"))
        if np.count_nonzero(p > 0) < n:
            raise ValueError("Fewer non-zero entries in p than size")
        p, found, k = p.copy(), np.zeros(n, np.int64), 0
        while k < n:
            x = _nd.rng_draw(self._s, 0, np.float64(0), np.float64(0), (n - k,))
            if k:
                p[found[:k]] = 0
            c = np.cumsum(p)
            c = c / c[-1]
            new = np.searchsorted(c, x, side="right")
            first = np.sort(np.unique(new, return_index=True)[1])
            new = new[first]
            found[k:k + len(new)] = new
            k += len(new)
        return found.reshape(s)

    def _choice(self, a, size, replace, p, axis, draw):
        whole = isinstance(a, (int, np.integer))
        x = None if whole else np.asarray(a)
        if x is not None and not x.ndim:
            x, whole, a = None, True, x.item()
        n = int(a) if whole else x.shape[axis]
        s = () if size is None else _size(size)
        if n <= 0 and math.prod(s):
            raise ValueError("a must be a positive integer unless no samples are taken" if whole else "a cannot be empty unless no samples are taken")
        if p is not None:
            p = self._weights(p, n)
        if not replace and math.prod(s) > n:
            raise ValueError("Cannot take a larger sample than population when replace is False" if isinstance(self, Generator) else "Cannot take a larger sample than population when 'replace=False'")
        i = self._pick(p, s, replace) if p is not None else draw(n, s)
        if size is None:
            i = i.reshape(())[()]
            return i if whole else x[(slice(None),) * axis + (i,)]
        return i if whole else np.take(x, i, axis=axis)


class Generator(_Draws):
    def __init__(self, bit_generator): self.bit_generator, self._s = bit_generator, bit_generator._s
    def __repr__(self): return f"Generator({type(self.bit_generator).__name__})"

    def random(self, size=None, dtype=np.float64, out=None):
        if np.dtype(dtype) == np.float32:
            r = _nd.rng_float32(self._s, _size(size))
            r = r if size is not None else r.item()
        else:
            r = self._d(0, 0.0, 0.0, size)
        if out is not None:
            out[...] = self.random(out.shape, dtype) if size is None else r
            return out
        return r

    def standard_normal(self, size=None, dtype=np.float64, out=None):
        if np.dtype(dtype) != np.float64:
            raise NotImplementedError("standard_normal in single precision is not supported by Viper")
        return self._d(1, 0.0, 1.0, size)

    def integers(self, low, high=None, size=None, dtype=np.int64, endpoint=False):
        r = self._bounds(low, high, dtype, endpoint, size)
        return r[()] if size is None else r

    def permutation(self, x, axis=0):
        if isinstance(x, (int, np.integer)):
            return _nd.rng_shuffle(self._s, int(x), 1, True, None)
        x = np.asarray(x)
        if x.ndim == 1:
            r = x.copy()
            self.shuffle(r)
            return r
        return np.take(x, _nd.rng_shuffle(self._s, x.shape[axis], 1, True, None), axis=axis)

    def permuted(self, x, *, axis=None, out=None): raise NotImplementedError("Generator.permuted is not supported by Viper")

    def choice(self, a, size=None, replace=True, p=None, axis=0, shuffle=True):
        def draw(n, s):
            k = math.prod(s)
            if replace:
                return self._bounds(0, n, np.int64, False, s)
            if n > 10000 and k > n // (50 if shuffle else 20):
                i = _nd.rng_shuffle(self._s, n, max(n - k, 1), False, None)[n - k:].copy()
            else:
                i = _nd.rng_floyd(self._s, n, k)
                if shuffle:
                    _nd.rng_shuffle(self._s, k, 1, False, i)
            return i.reshape(s)
        return self._choice(a, size, replace, p, axis, draw)

    def spawn(self, n): return [Generator(type(self.bit_generator)(s)) for s in self.bit_generator.seed_seq.spawn(n)]


def default_rng(seed=None):
    if isinstance(seed, Generator):
        return seed
    return Generator(seed if isinstance(seed, BitGenerator) else PCG64(seed))


class RandomState(_Draws):
    def __init__(self, seed=None): self.seed(seed)

    def seed(self, seed=None):
        if seed is None:
            self._s = _nd.mt19937([int.from_bytes(os.urandom(4), "little") for _ in range(624)])
        elif np.ndim(seed):
            w = [int(x) for x in np.asarray(seed).ravel().tolist()]
            if not w:
                raise ValueError("Seed must be non-empty")
            if any(not 0 <= x < 2 ** 32 for x in w):
                raise ValueError("Seed must be between 0 and 2**32 - 1")
            self._s = _nd.mt19937(w)
        else:
            seed = operator.index(seed)
            if not 0 <= seed < 2 ** 32:
                raise ValueError("Seed must be between 0 and 2**32 - 1")
            self._s = _nd.mt19937(seed)

    def get_state(self, legacy=True):
        s = self._s
        gauss = np.frombuffer(s[3:4].tobytes(), np.float64)[0].item()
        if legacy:
            return "MT19937", s[4:].astype(np.uint32), int(s[1]), int(s[2]), gauss
        return {"bit_generator": "MT19937", "state": {"key": s[4:].astype(np.uint32), "pos": int(s[1])}, "has_gauss": int(s[2]), "gauss": gauss}

    def set_state(self, state):
        if isinstance(state, dict):
            state = "MT19937", state["state"]["key"], state["state"]["pos"], state["has_gauss"], state["gauss"]
        s = self._s
        s[4:], s[1] = np.asarray(state[1]).astype(np.uint64), state[2]
        s[2] = state[3] if len(state) > 3 else 0
        s[3:4] = np.frombuffer(np.array([state[4] if len(state) > 4 else 0.0]).tobytes(), np.uint64)

    def random_sample(self, size=None): return self._d(0, 0.0, 0.0, size)
    def random(self, size=None): return self._d(0, 0.0, 0.0, size)
    def rand(self, *shape): return self._d(0, 0.0, 0.0, shape or None)
    def randn(self, *shape): return self._d(1, 0.0, 1.0, shape or None)
    def standard_normal(self, size=None): return self._d(1, 0.0, 1.0, size)
    def _int(self, x): return x.astype(np.long) if isinstance(x, np.ndarray) else x

    def randint(self, low, high=None, size=None, dtype=int):
        plain = dtype is int
        r = self._bounds(low, high, np.long if plain else dtype, False, size)
        return (int(r[()]) if plain else r[()]) if size is None and not r.ndim else r

    def random_integers(self, low, high=None, size=None): return self.randint(1 if high is None else low, (low if high is None else high) + 1, size)

    def permutation(self, x):
        if isinstance(x, (int, np.integer)):
            r = np.arange(int(x), dtype=np.long)
            self.shuffle(r)
            return r
        x = np.asarray(x)
        if x.ndim == 1:
            r = x.copy()
            self.shuffle(r)
            return r
        return x[_nd.rng_shuffle(self._s, len(x), 1, True, None)]

    def choice(self, a, size=None, replace=True, p=None):
        def draw(n, s):
            if replace:
                return self._bounds(0, n, np.long, False, s)
            return self.permutation(n)[:math.prod(s)].reshape(s)
        return self._choice(a, size, replace, p, 0, draw)


_rand = RandomState()
seed, get_state, set_state = _rand.seed, _rand.get_state, _rand.set_state
random_sample = ranf = sample = _rand.random_sample
random, rand, randn, randint, random_integers = _rand.random, _rand.rand, _rand.randn, _rand.randint, _rand.random_integers
standard_normal, normal, uniform, exponential, standard_exponential = _rand.standard_normal, _rand.normal, _rand.uniform, _rand.exponential, _rand.standard_exponential
gamma, standard_gamma, beta, chisquare, lognormal, laplace, weibull = _rand.gamma, _rand.standard_gamma, _rand.beta, _rand.chisquare, _rand.lognormal, _rand.laplace, _rand.weibull
logistic, standard_t, gumbel, pareto, rayleigh, power, standard_cauchy, triangular = \
    _rand.logistic, _rand.standard_t, _rand.gumbel, _rand.pareto, _rand.rayleigh, _rand.power, _rand.standard_cauchy, _rand.triangular
poisson, binomial, geometric, multinomial, dirichlet, multivariate_normal = \
    _rand.poisson, _rand.binomial, _rand.geometric, _rand.multinomial, _rand.dirichlet, _rand.multivariate_normal
bytes, shuffle, permutation, choice = _rand.bytes, _rand.shuffle, _rand.permutation, _rand.choice

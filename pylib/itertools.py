class chain:
    def __init__(self, *iterables):
        self._it = _chain(iterables)

    @classmethod
    def from_iterable(cls, iterables):
        r = cls()
        r._it = _chain(iterables)
        return r

    def __iter__(self):
        return self

    def __next__(self):
        return next(self._it)


def _chain(iterables):
    for it in iterables:
        yield from it


class count:
    def __init__(self, start=0, step=1):
        self._n, self._step = start, step

    def __iter__(self):
        return self

    def __next__(self):
        n = self._n
        self._n += self._step
        return n


def cycle(iterable):
    saved = []
    for x in iterable:
        yield x
        saved.append(x)
    while saved:
        yield from saved


def repeat(obj, times=None):
    if times is None:
        while True:
            yield obj
    else:
        for _ in range(times):
            yield obj


def accumulate(iterable, func=None, *, initial=None):
    it = iter(iterable)
    total = initial
    if initial is None:
        try:
            total = next(it)
        except StopIteration:
            return
    yield total
    for x in it:
        total = total + x if func is None else func(total, x)
        yield total


def islice(iterable, *args):
    s = slice(*args)
    start, stop, step = s.start or 0, s.stop, s.step or 1
    if start < 0 or (stop is not None and stop < 0) or step < 1:
        raise ValueError("Indices for islice() must be None or an integer: 0 <= x <= sys.maxsize.")
    return _islice(iter(iterable), start, stop, step)


def _islice(it, start, stop, step):
    i, nxt = 0, start
    while stop is None or nxt < stop:
        while i <= nxt:
            try:
                x = next(it)
            except StopIteration:
                return
            i += 1
        yield x
        nxt += step
    while stop is not None and i < stop:
        try:
            next(it)
        except StopIteration:
            return
        i += 1


def takewhile(pred, iterable):
    for x in iterable:
        if not pred(x):
            break
        yield x


def dropwhile(pred, iterable):
    it = iter(iterable)
    for x in it:
        if not pred(x):
            yield x
            break
    yield from it


def filterfalse(pred, iterable):
    for x in iterable:
        if not (pred(x) if pred is not None else x):
            yield x


def compress(data, selectors):
    return (d for d, s in zip(data, selectors) if s)


def starmap(func, iterable):
    for args in iterable:
        yield func(*args)


def pairwise(iterable):
    it = iter(iterable)
    try:
        a = next(it)
    except StopIteration:
        return
    for b in it:
        yield a, b
        a = b


def batched(iterable, n):
    if n < 1:
        raise ValueError("n must be at least one")
    batch = []
    for x in iterable:
        batch.append(x)
        if len(batch) == n:
            yield tuple(batch)
            batch = []
    if batch:
        yield tuple(batch)


def groupby(iterable, key=None):
    # Groups are materialised, so they stay valid after advancing
    group, cur, first = [], None, True
    for x in iterable:
        k = x if key is None else key(x)
        if first or k != cur:
            if not first:
                yield cur, iter(group)
            group, cur, first = [], k, False
        group.append(x)
    if not first:
        yield cur, iter(group)


def zip_longest(*iterables, fillvalue=None):
    its = [iter(i) for i in iterables]
    active = len(its)
    if not active:
        return
    while True:
        vals = []
        for i, it in enumerate(its):
            if it is None:
                vals.append(fillvalue)
                continue
            try:
                vals.append(next(it))
            except StopIteration:
                active -= 1
                if not active:
                    return
                its[i] = None
                vals.append(fillvalue)
        yield tuple(vals)


def tee(iterable, n=2):
    it = iter(iterable)
    link = [None, None]                 # [value, next link]: shared, freed as the slowest one goes on

    def gen(link):
        while True:
            if link[1] is None:
                try:
                    x = next(it)
                except StopIteration:
                    return
                link[0], link[1] = x, [None, None]
            x, link = link
            yield x
    return tuple([gen(link) for _ in range(n)])


def product(*iterables, repeat=1):
    pools = [tuple(p) for p in iterables] * repeat
    n = len(pools)
    if any(not p for p in pools):
        return
    idx = [0] * n
    while True:
        yield tuple([pools[i][idx[i]] for i in range(n)])
        i = n - 1
        while i >= 0:
            idx[i] += 1
            if idx[i] < len(pools[i]):
                break
            idx[i] = 0
            i -= 1
        if i < 0:
            return


def permutations(iterable, r=None):
    pool = tuple(iterable)
    n = len(pool)
    r = n if r is None else r
    if r > n:
        return
    idx = list(range(n))
    cycles = list(range(n, n - r, -1))
    yield tuple([pool[i] for i in idx[:r]])
    while n:
        for i in reversed(range(r)):
            cycles[i] -= 1
            if cycles[i] == 0:
                idx[i:] = idx[i + 1:] + idx[i:i + 1]
                cycles[i] = n - i
            else:
                j = cycles[i]
                idx[i], idx[-j] = idx[-j], idx[i]
                yield tuple([pool[k] for k in idx[:r]])
                break
        else:
            return


def combinations(iterable, r):
    pool = tuple(iterable)
    n = len(pool)
    if r > n:
        return
    idx = list(range(r))
    yield tuple([pool[i] for i in idx])
    while True:
        for i in reversed(range(r)):
            if idx[i] != i + n - r:
                break
        else:
            return
        idx[i] += 1
        for j in range(i + 1, r):
            idx[j] = idx[j - 1] + 1
        yield tuple([pool[k] for k in idx])


def combinations_with_replacement(iterable, r):
    pool = tuple(iterable)
    n = len(pool)
    if not n and r:
        return
    idx = [0] * r
    yield tuple([pool[i] for i in idx])
    while True:
        for i in reversed(range(r)):
            if idx[i] != n - 1:
                break
        else:
            return
        idx[i:] = [idx[i] + 1] * (r - i)
        yield tuple([pool[k] for k in idx])

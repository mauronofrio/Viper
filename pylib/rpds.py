"""Persistent collections: Viper's own version of rpds-py (Copyright (c) 2023 Julian Berman, MIT license), that is made in Rust. Each change gives a new collection that shares most of the old one.

A map or a set is a tree: a dict of at most FEW entries, or a tuple of 16 trees chosen by four bits of the hash. No tree is ever changed.
The order of the items, which in the original changes at every run, is here that of insertion as long as there are few."""
import collections.abc as _abc

__all__ = ["HashTrieMap", "HashTrieSet", "List", "Stack", "Queue"]

FEW = 16
DEEP = 15                                          # below here every hash is the same: a dict of any size


def _grown(d, depth):
    """The tree of a dict, that the tree may keep."""
    if len(d) <= FEW or depth >= DEEP:
        return d
    parts = [{} for _ in range(16)]
    shift = 4 * depth
    for k, v in d.items():
        parts[hash(k) >> shift & 15][k] = v
    return tuple([_grown(p, depth + 1) for p in parts])


def _leaf(t, key):
    """The dict where the key is, or would be."""
    if type(t) is tuple:
        h = hash(key)
        while type(t) is tuple:
            t = t[h & 15]
            h >>= 4
    return t


def _set(d, k, v):
    """Like d[k] = v, but the new key takes the place of an equal one."""
    if type(k) is not str and k in d:
        del d[k]
    d[k] = v


def _put(t, k, v, h, depth):
    if type(t) is tuple:
        i = h >> 4 * depth & 15
        return t[:i] + (_put(t[i], k, v, h, depth + 1),) + t[i + 1:]
    d = t.copy()
    _set(d, k, v)
    return _grown(d, depth)


def _cut(t, k, h, depth):
    """Without a key that is there."""
    if type(t) is tuple:
        i = h >> 4 * depth & 15
        return t[:i] + (_cut(t[i], k, h, depth + 1),) + t[i + 1:]
    d = t.copy()
    del d[k]
    return d


def _walk(t):
    if type(t) is tuple:
        for x in t:
            yield from _walk(x)
    else:
        yield from t.items()


def _pairs(t):
    return _walk(t) if type(t) is tuple else t.items()


def _keys(t):
    return (k for k, _ in _walk(t)) if type(t) is tuple else t


def _whole(t):
    """A new dict with everything."""
    return dict(_walk(t)) if type(t) is tuple else t.copy()


def _insert(t, n, k, v):
    """(tree, size)"""
    return _put(t, k, v, hash(k), 0), n if k in _leaf(t, k) else n + 1


def _discard(t, n, k):
    return (_cut(t, k, hash(k), 0), n - 1) if k in _leaf(t, k) else (t, n)


def _insert_all(t, n, pairs):
    """pairs: a list, or something as long as its len()."""
    if len(pairs) * 4 < n:
        for k, v in pairs:
            t, n = _insert(t, n, k, v)
        return t, n
    d = _whole(t)
    for k, v in pairs:
        _set(d, k, v)
    return _grown(d, 0), len(d)


def _pair(x):
    if not isinstance(x, tuple):
        raise TypeError(f"'{type(x).__name__}' object is not an instance of 'tuple'")
    if len(x) != 2:
        raise ValueError(f"expected tuple of length 2, but got tuple of length {len(x)}")
    hash(x[0])
    return x


def _entries(t, n, value):
    """The tree with what is in a mapping or in an iterable of pairs."""
    if isinstance(value, HashTrieMap):
        if not n or value._t is t:
            return value._t, value._n
        return _insert_all(t, n, list(_pairs(value._t)))
    if isinstance(value, (dict, _abc.Mapping)):
        value = value.items()
    return _insert_all(t, n, [_pair(x) for x in value])


def _text(v, failed):
    try:
        return v.__repr__()
    except Exception:
        return failed


def _within(a, b):
    """Whether the keys of a tree are in another."""
    for k in _keys(a):
        if k not in _leaf(b, k):
            return False
    return True


def _is_set(x):
    return isinstance(x, (set, frozenset, _abc.Set))


class _Fixed:
    """What the classes of the original, that are of C, do not allow."""
    __slots__ = ()

    def __init_subclass__(cls):
        if cls.__module__ != "rpds":
            raise TypeError(f"type 'rpds.{cls.__mro__[1].__name__}' is not an acceptable base type")


class _Compared(_Fixed):
    """Comparisons as of sets. _sub(other): is everything of mine there? _sup(other): is everything of that one here?"""
    __slots__ = ()
    __hash__ = None

    def __eq__(self, other):
        if self is other:
            return True
        if not self._like(other):
            return NotImplemented
        n = len(self)
        return n == len(other) and (n == 0 or self._sup(other))

    def __ne__(self, other):
        r = self.__eq__(other)
        return r if r is NotImplemented else not r

    def __lt__(self, other):
        if not self._like(other):
            return NotImplemented
        n = len(self)
        return n < len(other) and (n == 0 or self._sub(other))

    def __le__(self, other):
        if not self._like(other):
            return NotImplemented
        n = len(self)
        return n <= len(other) and (n == 0 or self._sub(other))

    def __gt__(self, other):
        if not self._like(other):
            return NotImplemented
        n = len(other)
        return len(self) > n and (n == 0 or self._sup(other))

    def __ge__(self, other):
        if not self._like(other):
            return NotImplemented
        n = len(other)
        return len(self) >= n and (n == 0 or self._sup(other))


class _ByKey(_Compared):
    """Of keys: HashTrieSet and KeysView."""
    __slots__ = ("_t", "_n")

    def _like(self, other):
        return isinstance(other, _ByKey) or _is_set(other)

    def _sub(self, other):
        if isinstance(other, _ByKey):
            return self._t is other._t or _within(self._t, other._t)
        for k in _keys(self._t):
            if k not in other:
                return False
        return True

    def _sup(self, other):
        if isinstance(other, _ByKey):
            return self._t is other._t or _within(other._t, self._t)
        for k in other:
            if k not in _leaf(self._t, k):
                return False
        return True

    def __contains__(self, key, /):
        return key in _leaf(self._t, key)

    def __len__(self):
        return self._n


# --- the iterators ---

class _Iterator(_Fixed):
    __slots__ = ("_i",)

    def __iter__(self):
        return self

    def __next__(self):
        return next(self._i)


def _iterator(name):
    def new(items):
        r = object.__new__(cls)
        r._i = iter(items)
        return r
    cls = type(name, (_Iterator,), {"__slots__": (), "__module__": "rpds"})
    return new


_keys_iterator, _values_iterator, _items_iterator, _set_iterator, _list_iterator, _stack_iterator, _queue_iterator = map(
    _iterator, ("KeysIterator", "ValuesIterator", "ItemsIterator", "SetIterator", "ListIterator", "StackIterator", "QueueIterator"))


# --- maps ---

def _of(cls, t, n):
    r = object.__new__(cls)
    r._t = t
    r._n = n
    return r


class HashTrieMap(_Fixed):
    __slots__ = ("_t", "_n")

    def __new__(cls, value=None, **kwds):
        t, n = ({}, 0) if value is None else _entries({}, 0, value)
        if kwds:
            t, n = _insert_all(t, n, list(kwds.items()))
        return _of(HashTrieMap, t, n)

    def __contains__(self, key, /):
        return key in _leaf(self._t, key)

    def __iter__(self):
        return _keys_iterator(_keys(self._t))

    def __getitem__(self, key, /):
        d = _leaf(self._t, key)
        if key in d:
            return d[key]
        raise KeyError(key)

    def __len__(self):
        return self._n

    def __repr__(self):
        return "HashTrieMap({" + ", ".join([f"{_text(k, '<repr error>')}: {_text(v, '<repr error>')}" for k, v in _pairs(self._t)]) + "})"

    def __eq__(self, other):
        if not isinstance(other, HashTrieMap):
            return NotImplemented
        if self._t is other._t:
            return True
        return self._n == other._n and _same_pairs(self._t, other._t)

    def __ne__(self, other):
        r = self.__eq__(other)
        return r if r is NotImplemented else not r

    def __hash__(self):
        r = []
        for k, v in _pairs(self._t):
            try:
                h = hash(v)
            except Exception:
                raise TypeError(f"Unhashable type in HashTrieMap of key {_text(k, '<repr> error')}: {_text(v, '<repr> error')}") from None
            r.append((hash(k), h))
        return hash(frozenset(r))

    def __reduce__(self):
        return HashTrieMap, (list(_pairs(self._t)),)

    @classmethod
    def convert(cls, value):
        return value if isinstance(value, HashTrieMap) else _of(HashTrieMap, *_entries({}, 0, value))

    @classmethod
    def fromkeys(cls, keys, val=None):
        return _of(HashTrieMap, *_insert_all({}, 0, [(k, val) for k in keys]))

    def get(self, key, default=None):
        return _leaf(self._t, key).get(key, default)

    def keys(self):
        return _of(KeysView, self._t, self._n)

    def values(self):
        return _of(ValuesView, self._t, self._n)

    def items(self):
        return _of(ItemsView, self._t, self._n)

    def discard(self, key):
        return _of(HashTrieMap, *_discard(self._t, self._n, key))

    def insert(self, key, value):
        return _of(HashTrieMap, *_insert(self._t, self._n, key, value))

    def remove(self, key):
        t, n = _discard(self._t, self._n, key)
        if n == self._n:
            raise KeyError(key)
        return _of(HashTrieMap, t, n)

    def update(self, *maps, **kwds):
        t, n = self._t, self._n
        for m in maps:
            t, n = _entries(t, n, m)
        if kwds:
            t, n = _insert_all(t, n, list(kwds.items()))
        return _of(HashTrieMap, t, n)


def _same_pairs(a, b):
    """Whether everything of the first tree is in the second with an equal value."""
    for k, v in _pairs(a):
        d = _leaf(b, k)
        if k not in d:
            return False
        x = d[k]
        if x is not v and not v == x:
            return False
    return True


class KeysView(_ByKey):
    __slots__ = ()

    def __iter__(self):
        return _keys_iterator(_keys(self._t))

    def __and__(self, other):
        return self.intersection(other)

    def __or__(self, other):
        return self.union(other)

    def __repr__(self):
        return "keys_view({" + ", ".join([_text(k, "<repr failed>") for k in _keys(self._t)]) + "})"

    def intersection(self, other):
        return _of(HashTrieSet, *_insert_all({}, 0, [(k, None) for k in other if k in _leaf(self._t, k)]))

    def union(self, other):
        return _of(KeysView, *_insert_all(self._t, self._n, [(k, None) for k in other]))


class ValuesView(_Fixed):
    __slots__ = ("_t", "_n")

    def __iter__(self):
        return _values_iterator(v for _, v in _pairs(self._t))

    def __len__(self):
        return self._n

    def __repr__(self):
        return "values_view([" + ", ".join([_text(v, "<repr failed>") for _, v in _pairs(self._t)]) + "])"


class ItemsView(_Compared):
    __slots__ = ("_t", "_n")

    def _like(self, other):
        return isinstance(other, ItemsView) or _is_set(other)

    def _sub(self, other):
        if isinstance(other, ItemsView):
            return self._t is other._t or _same_pairs(self._t, other._t)
        for x in _pairs(self._t):
            if x not in other:
                return False
        return True

    def _sup(self, other):
        if isinstance(other, ItemsView):
            return self._t is other._t or _same_pairs(other._t, self._t)
        for x in other:
            if x not in self:
                return False
        return True

    def __contains__(self, item, /):
        if not isinstance(item, tuple) or len(item) != 2:
            return False
        k, v = item
        d = _leaf(self._t, k)
        if k not in d:
            return False
        x = d[k]
        return x is v or bool(x == v)

    def __iter__(self):
        return _items_iterator(_pairs(self._t))

    def __len__(self):
        return self._n

    def __repr__(self):
        return "items_view([" + ", ".join([repr(x) for x in _pairs(self._t)]) + "])"

    def __and__(self, other):
        return self.intersection(other)

    def __or__(self, other):
        return self.union(other)

    def intersection(self, other):
        return _of(HashTrieSet, *_insert_all({}, 0, [(x, None) for x in other if x in self]))

    def union(self, other):
        return _of(HashTrieSet, *_insert_all({}, 0, [(x, None) for x in _pairs(self._t)] + [(x, None) for x in other]))


# --- sets ---

class HashTrieSet(_ByKey):
    __slots__ = ()

    def __new__(cls, value=None):
        if value is None:
            return _of(HashTrieSet, {}, 0)
        if isinstance(value, HashTrieSet):
            return _of(HashTrieSet, value._t, value._n)
        return _of(HashTrieSet, *_insert_all({}, 0, [(k, None) for k in value]))

    def __and__(self, other):
        return self.intersection(other) if isinstance(other, HashTrieSet) else NotImplemented

    def __or__(self, other):
        return self.union(other) if isinstance(other, HashTrieSet) else NotImplemented

    def __sub__(self, other):
        return self.difference(other) if isinstance(other, HashTrieSet) else NotImplemented

    def __xor__(self, other):
        return self.symmetric_difference(other) if isinstance(other, HashTrieSet) else NotImplemented

    def __iter__(self):
        return _set_iterator(_keys(self._t))

    def __repr__(self):
        return "HashTrieSet({" + ", ".join([_text(k, "<repr failed>") for k in _keys(self._t)]) + "})"

    def __hash__(self):
        return hash(frozenset(_keys(self._t)))

    def __reduce__(self):
        return HashTrieSet, (list(_keys(self._t)),)

    def insert(self, value):
        return _of(HashTrieSet, *_insert(self._t, self._n, value, None))

    def discard(self, value):
        return _of(HashTrieSet, *_discard(self._t, self._n, value))

    def remove(self, value):
        t, n = _discard(self._t, self._n, value)
        if n == self._n:
            raise KeyError(value)
        return _of(HashTrieSet, t, n)

    def _by_size(self, other):
        """(the larger, the smaller): of the same size, the other one is the larger."""
        return (self, other) if self._n > other._n else (other, self)

    def difference(self, other):
        _a_set(other)
        t, n = self._t, self._n
        if t is other._t:
            return HashTrieSet()
        for k in _keys(other._t):
            t, n = _discard(t, n, k)
        return _of(HashTrieSet, t, n)

    def intersection(self, other):
        _a_set(other)
        if self._t is other._t:
            return _of(HashTrieSet, self._t, self._n)
        a, b = self._by_size(other)
        return _of(HashTrieSet, *_insert_all({}, 0, [(k, None) for k in _keys(b._t) if k in _leaf(a._t, k)]))

    def symmetric_difference(self, other):
        _a_set(other)
        if self._t is other._t:
            return HashTrieSet()
        a, b = self._by_size(other)
        t, n = a._t, a._n
        for k in _keys(b._t):
            m = n
            t, n = _discard(t, n, k)
            if n == m:
                t, n = _insert(t, n, k, None)
        return _of(HashTrieSet, t, n)

    def union(self, other):
        _a_set(other)
        return _of(HashTrieSet, *_joined(self, other))

    def update(self, *iterables):
        r = self
        for x in iterables:
            r = _of(HashTrieSet, *(_joined(r, x) if isinstance(x, HashTrieSet) else _insert_all(r._t, r._n, [(k, None) for k in x])))
        return _of(HashTrieSet, r._t, r._n)


def _a_set(x):
    if not isinstance(x, HashTrieSet):
        raise TypeError(f"'{type(x).__name__}' object is not an instance of 'HashTrieSet'")


def _joined(a, b):
    if a._t is b._t or not b._n:
        return a._t, a._n
    if not a._n:
        return b._t, b._n
    a, b = a._by_size(b)
    return _insert_all(a._t, a._n, [(k, None) for k in _keys(b._t)])


# --- lists, stacks and queues: chains of (item, rest), None at the end ---

def _chain(items):
    while items is not None:
        x, items = items
        yield x


def _turned(items):
    """(the chain in the other order, its length)"""
    r = None
    n = 0
    for x in _chain(items):
        r = x, r
        n += 1
    return r, n


class _Sequence(_Fixed):
    __slots__ = ("_n",)

    def __len__(self):
        return self._n

    def __eq__(self, other):
        if self is other:
            return True
        if type(self) is not type(other):
            return NotImplemented
        if self._n != other._n:
            return False
        for a, b in zip(self._items(), other._items()):
            if a is not b and not a == b:
                return False
        return True

    def __ne__(self, other):
        r = self.__eq__(other)
        return r if r is NotImplemented else not r

    def __hash__(self):
        r = []
        for i, x in enumerate(self._items()):
            try:
                r.append(hash(x))
            except Exception:
                raise TypeError(f"Unhashable type at {i} element in {type(self).__name__}: {_text(x, '<repr> error')}") from None
        return hash(tuple(r))

    def __repr__(self):
        r = [_text(x, "<repr failed>") for x in self._items()]
        if type(self) is Stack:
            r.reverse()
        return f"{type(self).__name__}([{', '.join(r)}])"


def _no_pickle(self):
    raise TypeError(f"cannot pickle 'rpds.{type(self).__name__}' object")


class List(_Sequence):
    __slots__ = ("_c",)

    def __new__(cls, *elements):
        if len(elements) == 1:
            elements = elements[0]
            if isinstance(elements, List):
                return _list(elements._c, elements._n)
        c = None
        n = 0
        for x in reversed(elements):
            c = x, c
            n += 1
        return _list(c, n)

    def _items(self):
        return _chain(self._c)

    def __iter__(self):
        return _list_iterator(_chain(self._c))

    def __reversed__(self):
        return _list(*_turned(self._c))

    def __reduce__(self):
        return List, (list(_chain(self._c)),)

    @property
    def first(self):
        if not self._n:
            raise IndexError("empty list has no first element")
        return self._c[0]

    @property
    def rest(self):
        return _list(self._c[1], self._n - 1) if self._n else _list(None, 0)

    def push_front(self, other):
        return _list((other, self._c), self._n + 1)

    def drop_first(self):
        if not self._n:
            raise IndexError("empty list has no first element")
        return _list(self._c[1], self._n - 1)


def _list(c, n):
    r = object.__new__(List)
    r._c = c
    r._n = n
    return r


class Stack(_Sequence):
    __slots__ = ("_c",)

    def __new__(cls, *args):
        c = None
        n = 0
        for x in args[0] if len(args) == 1 else args:
            c = x, c
            n += 1
        return _stack(c, n)

    __reduce_ex__ = lambda self, protocol, /: _no_pickle(self)

    def _items(self):
        return _chain(self._c)

    def __iter__(self):
        return _stack_iterator(_chain(self._c))

    def peek(self):
        if not self._n:
            raise IndexError("peeked an empty stack")
        return self._c[0]

    def pop(self):
        if not self._n:
            raise IndexError("popped an empty stack")
        return _stack(self._c[1], self._n - 1)

    def push(self, other):
        return _stack((other, self._c), self._n + 1)


def _stack(c, n):
    r = object.__new__(Stack)
    r._c = c
    r._n = n
    return r


class Queue(_Sequence):
    """_c: the items that go out next; _back: those that came in later, the last first. _c is empty only if everything is."""
    __slots__ = ("_c", "_back")

    def __new__(cls, *elements):
        if len(elements) == 1:
            elements = elements[0]
            if isinstance(elements, Queue):
                return _queue(elements._c, elements._back, elements._n)
        c = None
        n = 0
        for x in elements:
            c = x, c
            n += 1
        return _queue(_turned(c)[0], None, n)

    __reduce_ex__ = lambda self, protocol, /: _no_pickle(self)

    def _items(self):
        yield from _chain(self._c)
        if self._back is not None:
            yield from _chain(_turned(self._back)[0])

    def __iter__(self):
        return _queue_iterator(self._items())

    def peek(self):
        if not self._n:
            raise IndexError("peeked an empty queue")
        return self._c[0]

    def is_empty(self):
        return not self._n

    def enqueue(self, value):
        return _queue(self._c, (value, self._back), self._n + 1) if self._n else _queue((value, None), None, 1)

    def dequeue(self):
        if not self._n:
            raise IndexError("dequeued an empty queue")
        c, back = self._c[1], self._back
        if c is None:
            c, back = _turned(back)[0], None
        return _queue(c, back, self._n - 1)


def _queue(c, back, n):
    r = object.__new__(Queue)
    r._c = c
    r._back = back
    r._n = n
    return r


_abc.Mapping.register(HashTrieMap)
_abc.Set.register(HashTrieSet)
_abc.KeysView.register(KeysView)
_abc.ValuesView.register(ValuesView)
_abc.ItemsView.register(ItemsView)

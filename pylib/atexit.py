import _viper

_calls = []


def register(f, /, *a, **k):
    if not callable(f):
        raise TypeError("the first argument must be callable")
    if not _calls:
        _viper.atexit(_run_exitfuncs)
    _calls.append((f, a, k))
    return f


def unregister(f, /): _calls[:] = [c for c in _calls if c[0] != f]
def _clear(): _calls.clear()
def _ncallbacks(): return len(_calls)


def _run_exitfuncs():
    while _calls:
        f, a, k = _calls.pop()
        try:
            f(*a, **k)
        except SystemExit:
            pass
        except BaseException as e:
            import sys
            print(f"Exception ignored in atexit callback {f!r}:\n{type(e).__name__}: {e}", file=sys.stderr)

"""The compiled half of watchfiles: a thread in C++ (ext_watch.cpp) follows the folders."""
import sys
import time

import _watch

__all__ = ["RustNotify", "WatchfilesRustInternalError"]
__version__ = "0"


class WatchfilesRustInternalError(RuntimeError):
    """Internal or filesystem error."""


WatchfilesRustInternalError.__module__ = "_rust_notify"


def _wrong(e, name):
    e.add_note(f"while processing '{name}'")
    return e


def _is(x, kind, name):
    if not isinstance(x, kind):
        raise _wrong(TypeError(f"{"'None'" if x is None else f"'{type(x).__name__}' object"} is not an instance of '{kind.__name__}'"), name)
    return x


def _u64(x, name):
    if not hasattr(type(x), "__index__"):
        raise _wrong(TypeError(f"'{type(x).__name__}' object cannot be interpreted as an integer"), name)
    n = x.__index__()
    if n < 0:
        raise _wrong(OverflowError("can't convert negative int to unsigned"), name)
    if n >> 64:
        raise _wrong(OverflowError("int too big to convert"), name)
    return n


def _paths(x):
    if isinstance(x, str):
        raise _wrong(TypeError("Can't extract `str` to `Vec`"), "watch_paths")
    if not hasattr(type(x), "__len__") or not hasattr(type(x), "__getitem__") or isinstance(x, dict):
        raise _wrong(TypeError(f"'{type(x).__name__}' object is not an instance of 'Sequence'"), "watch_paths")
    paths = [_is(p, str, "watch_paths") for p in x]
    for p in paths:
        try:
            p.encode()
        except UnicodeEncodeError as e:
            raise _wrong(e, "watch_paths")
    return paths


class RustNotify:
    __slots__ = "_watcher", "_debug"

    def __new__(cls, watch_paths, debug, force_polling, poll_delay_ms, recursive, ignore_permission_denied):
        self = object.__new__(cls)
        paths, self._debug, polling, delay = _paths(watch_paths), _is(debug, bool, "debug"), _is(force_polling, bool, "force_polling"), _u64(poll_delay_ms, "poll_delay_ms")
        w = _watch.start(paths, debug, polling, min(delay, 1 << 40), _is(recursive, bool, "recursive"), _is(ignore_permission_denied, bool, "ignore_permission_denied"))
        if type(w) is str:
            raise WatchfilesRustInternalError(w)
        self._watcher = w
        return self

    def watch(self, debounce_ms, step_ms, timeout_ms, stop_event):
        debounce, step, timeout = _u64(debounce_ms, "debounce_ms") / 1000, _u64(step_ms, "step_ms") / 1000, _u64(timeout_ms, "timeout_ms") / 1000
        w = self._watcher
        if w is None:
            raise RuntimeError("RustNotify watcher closed")
        is_set = None if stop_event is None else stop_event.is_set
        last, until = 0, None
        end = time.monotonic() + timeout if timeout else None
        while True:
            try:
                time.sleep(step)
            except BaseException:                   # a signal, whatever its handler raises
                _watch.clear(w)
                return "signal"
            n = _watch.count(w)
            if type(n) is str:
                _watch.clear(w)
                raise WatchfilesRustInternalError(n)
            if is_set is not None and is_set():
                if self._debug:
                    print("stop event set, stopping...", file=sys.stderr)
                _watch.clear(w)
                return "stop"
            if n:
                if n == last:
                    break
                last = n
                now = time.monotonic()
                if until is None:
                    until = now + debounce
                elif now > until:
                    break
            elif end is not None and time.monotonic() > end:
                _watch.clear(w)
                return "timeout"
        return _watch.take(w)

    def __enter__(self):
        return self

    def close(self):
        self._watcher = None

    def __exit__(self, _exc_type, _exc_value, _traceback):
        self._watcher = None

    def __repr__(self):
        return "RustNotify(None)" if self._watcher is None else f"RustNotify({_watch.show(self._watcher)})"


RustNotify.__module__ = "builtins"

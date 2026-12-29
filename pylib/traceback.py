"""As in the standard library, but without the source lines, which a compiled program does not contain."""
import sys

_sentinel = object()
_CAUSE = "\nThe above exception was the direct cause of the following exception:\n\n"
_CONTEXT = "\nDuring handling of the above exception, another exception occurred:\n\n"


class FrameSummary:
    def __init__(self, filename, lineno, name, *, lookup_line=True, locals=None, line=None, **kw):
        self.filename, self.lineno, self.name, self.line, self.locals = filename, lineno, name, line or "", locals
        self.end_lineno = self.colno = self.end_colno = None

    def __eq__(self, other):
        if isinstance(other, FrameSummary):
            return tuple(self) == tuple(other)
        return tuple(self) == other if isinstance(other, tuple) else NotImplemented

    def __iter__(self): return iter((self.filename, self.lineno, self.name, self.line))
    def __getitem__(self, i): return (self.filename, self.lineno, self.name, self.line)[i]
    def __len__(self): return 4
    def __repr__(self): return f"<FrameSummary file {self.filename}, line {self.lineno} in {self.name}>"


class StackSummary(list):
    @classmethod
    def extract(cls, frame_gen, *, limit=None, lookup_lines=True, capture_locals=False):
        out = cls(FrameSummary(f.f_code.co_filename, n, f.f_code.co_name) for f, n in frame_gen)
        if limit is not None:
            out[:] = out[:limit] if limit >= 0 else out[limit:]
        return out

    @classmethod
    def from_list(cls, a_list):
        return cls(f if isinstance(f, FrameSummary) else FrameSummary(f[0], f[1], f[2], line=f[3]) for f in a_list)

    def format_frame_summary(self, f):
        row = f'  File "{f.filename}", line {f.lineno}, in {f.name}\n'
        return row + f"    {f.line.strip()}\n" if f.line else row

    def format(self, **kw):
        out, last, count = [], None, 0
        for f in self:
            key = f.filename, f.lineno, f.name
            if key != last:
                if count > 3:
                    out.append(_repeated(count - 3))
                last, count = key, 0
            count += 1
            if count <= 3:
                out.append(self.format_frame_summary(f))
        if count > 3:
            out.append(_repeated(count - 3))
        return out


def _repeated(n): return f"  [Previous line repeated {n} more time{'s' if n > 1 else ''}]\n"


class TracebackException:
    def __init__(self, exc_type, exc_value, exc_traceback, *, limit=None, lookup_lines=True, capture_locals=False,
                 compact=False, max_group_width=15, max_group_depth=10, save_exc_type=True, _seen=None):
        seen = _seen if _seen is not None else set()
        seen.add(id(exc_value))
        self.exc_type, self._str = exc_type, _text(exc_value)
        self.stack = StackSummary.extract(walk_tb(exc_traceback), limit=limit)
        self.__notes__ = getattr(exc_value, "__notes__", None)
        self.__suppress_context__ = bool(getattr(exc_value, "__suppress_context__", False))
        self.max_group_width, self.max_group_depth = max_group_width, max_group_depth

        def other(e):
            return None if e is None or id(e) in seen else TracebackException(type(e), e, e.__traceback__, limit=limit, _seen=seen)
        self.__cause__ = other(getattr(exc_value, "__cause__", None))
        self.__context__ = other(getattr(exc_value, "__context__", None)) if self.__cause__ is None and not self.__suppress_context__ else None
        self.exceptions = [other(e) for e in exc_value.exceptions] if isinstance(exc_value, BaseExceptionGroup) else None

    @classmethod
    def from_exception(cls, exc, *args, **kw): return cls(type(exc), exc, exc.__traceback__, *args, **kw)

    @property
    def exc_type_str(self):
        t = self.exc_type
        return t.__qualname__ if t.__module__ in ("builtins", "__main__") else t.__module__ + "." + t.__qualname__

    def __str__(self): return self._str

    def format_exception_only(self, *, show_group=False, **kw):
        if self.exc_type is None:
            yield "NoneType: None\n"
            return
        yield f"{self.exc_type_str}: {self._str}\n" if self._str else self.exc_type_str + "\n"
        if self.__notes__ is not None:
            for note in self.__notes__ if isinstance(self.__notes__, (list, tuple)) else [repr(self.__notes__)]:
                yield from (l + "\n" for l in str(note).split("\n"))

    def format(self, *, chain=True, **kw):
        if chain and self.__cause__ is not None:
            yield from self.__cause__.format()
            yield _CAUSE
        elif chain and self.__context__ is not None:
            yield from self.__context__.format()
            yield _CONTEXT
        if self.exceptions is not None:
            yield from self._group(0)
            return
        if self.stack:
            yield "Traceback (most recent call last):\n"
            yield from self.stack.format()
        yield from self.format_exception_only()

    def _group(self, depth):
        pad = "  " * depth
        bar = pad + "  | "
        if self.stack:
            yield (pad + "  + " if depth == 0 else bar) + "Exception Group Traceback (most recent call last):\n"
            for l in self.stack.format():
                yield bar + l
        for l in self.format_exception_only():
            yield bar + l
        n = len(self.exceptions)
        for i, e in enumerate(self.exceptions):
            yield (pad + "  +-+" if i == 0 else pad + "    +") + f"---------------- {i + 1} ----------------\n"
            if e is None:
                continue
            if e.exceptions is not None:
                yield from e._group(depth + 1)
                continue
            for l in "".join(e.format()).splitlines(True):
                yield pad + "    | " + l
        if n and self.exceptions[-1] is not None and self.exceptions[-1].exceptions is None:
            yield pad + "    +------------------------------------\n"

    def print(self, *, file=None, chain=True, **kw):
        for l in self.format(chain=chain):
            print(l, file=file or sys.stderr, end="")


def _text(v):
    try:
        return str(v)
    except Exception:
        return "<exception str() failed>"


def _args(exc, value, tb):
    if value is _sentinel:
        return (type(exc), exc, exc.__traceback__) if exc is not None else (None, None, None)
    return type(value) if value is not None else None, value, tb if tb is not _sentinel else None


def format_exception(exc, /, value=_sentinel, tb=_sentinel, limit=None, chain=True, **kw):
    t, v, b = _args(exc, value, tb)
    return list(TracebackException(t, v, b, limit=limit).format(chain=chain))


def format_exception_only(exc, /, value=_sentinel, *, show_group=False, **kw):
    t, v, _ = _args(exc, value, None)
    return list(TracebackException(t, v, None).format_exception_only())


def print_exception(exc, /, value=_sentinel, tb=_sentinel, limit=None, file=None, chain=True, **kw):
    print("".join(format_exception(exc, value, tb, limit, chain)), end="", file=file or sys.stderr)


def format_exc(limit=None, chain=True): return "".join(format_exception(sys.exc_info()[1], limit=limit, chain=chain))
def print_exc(limit=None, file=None, chain=True): print(format_exc(limit, chain), end="", file=file or sys.stderr)
def print_last(limit=None, file=None, chain=True): print_exception(sys.last_value, limit=limit, file=file, chain=chain)


def walk_tb(tb):
    while tb is not None:
        yield tb.tb_frame, tb.tb_lineno
        tb = tb.tb_next


def extract_tb(tb, limit=None): return StackSummary.extract(walk_tb(tb), limit=limit)
def format_list(extracted_list): return StackSummary.from_list(extracted_list).format()
def format_tb(tb, limit=None): return extract_tb(tb, limit).format()
def print_tb(tb, limit=None, file=None): print("".join(format_tb(tb, limit)), end="", file=file or sys.stderr)
def clear_frames(tb): pass


def print_list(extracted_list, file=None):
    for item in StackSummary.from_list(extracted_list).format():
        print(item, file=file or sys.stderr, end="")


# The calls in progress are not recorded: only those an exception has gone through.
def walk_stack(f):
    if f is None:
        f = sys._getframe().f_back.f_back.f_back.f_back
    while f is not None:
        yield f, f.f_lineno
        f = f.f_back


def extract_stack(f=None, limit=None):
    stack = StackSummary.extract(walk_stack(f if f is not None else sys._getframe().f_back), limit=limit)
    stack.reverse()
    return stack


def format_stack(f=None, limit=None): return format_list(extract_stack(f if f is not None else sys._getframe().f_back, limit))
def print_stack(f=None, limit=None, file=None): print("".join(format_list(extract_stack(f if f is not None else sys._getframe().f_back, limit))), end="", file=file or sys.stderr)

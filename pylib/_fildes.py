"""How C functions of CPython take a file descriptor: a number, or an object with fileno()."""


def fildes(x):
    if isinstance(x, int):
        if x is True or x is False:
            import warnings
            warnings.warn("bool is used as a file descriptor", RuntimeWarning, stacklevel=3)
        fd = int(x)
    else:
        f = getattr(x, "fileno", None)
        if f is None:
            raise TypeError("argument must be an int, or have a fileno() method.")
        fd = f()
        if not isinstance(fd, int):
            raise TypeError("fileno() returned a non-integer")
    if fd > 0x7FFFFFFF:
        raise OverflowError("signed integer is greater than maximum")
    if fd < 0:
        raise ValueError(f"file descriptor cannot be a negative integer ({fd})")
    return fd

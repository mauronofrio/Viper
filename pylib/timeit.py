"""timeit for functions. Statements given as text would need a Python compiler inside the program."""
import itertools
import time

__all__ = ["Timer", "timeit", "repeat", "default_timer"]
default_timer = time.perf_counter
default_number, default_repeat = 1000000, 5


def _function(x, what):
    if x == "pass":
        return lambda: None
    if isinstance(x, str):
        raise NotImplementedError(f"timeit: Viper cannot run {what} given as text, pass a function")
    if not callable(x):
        raise ValueError(f"{what} is neither a string nor callable")
    return x


class Timer:
    def __init__(self, stmt="pass", setup="pass", timer=default_timer, globals=None):
        self.timer = timer
        self._stmt, self._setup = _function(stmt, "stmt"), _function(setup, "setup")

    def inner(self, it, timer):
        stmt = self._stmt
        self._setup()
        t0 = timer()
        for _ in it:
            stmt()
        return timer() - t0

    def timeit(self, number=default_number):
        return self.inner(itertools.repeat(None, number), self.timer)

    def repeat(self, repeat=default_repeat, number=default_number):
        return [self.timeit(number) for _ in range(repeat)]

    def autorange(self, callback=None):
        i = 1
        while True:
            for j in 1, 2, 5:
                number = i * j
                time_taken = self.timeit(number)
                if callback:
                    callback(number, time_taken)
                if time_taken >= 0.2:
                    return number, time_taken
            i *= 10

    def print_exc(self, file=None):
        import traceback
        traceback.print_exc(file=file)


def timeit(stmt="pass", setup="pass", timer=default_timer, number=default_number, globals=None):
    return Timer(stmt, setup, timer, globals).timeit(number)


def repeat(stmt="pass", setup="pass", timer=default_timer, repeat=default_repeat, number=default_number, globals=None):
    return Timer(stmt, setup, timer, globals).repeat(repeat, number)

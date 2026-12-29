"""CPython's _lsprof counts the calls of the interpreter. A compiled program is measured with the tools of C++."""


class Profiler:
    def __init__(self, timer=None, timeunit=0.0, subcalls=True, builtins=True): pass
    def getstats(self): return []
    def clear(self): pass
    def disable(self): pass
    def enable(self, subcalls=True, builtins=True): raise NotImplementedError("cProfile is not supported by Viper: use perf or a C++ profiler on the executable")


class profiler_entry: pass
class profiler_subentry: pass

"""Memory blocks are not traced in a compiled program: everything answers as CPython does before tracemalloc.start()."""


def start(nframe=1, /): raise NotImplementedError("tracing memory is not supported by Viper")
def stop(): pass
def is_tracing(): return False
def clear_traces(): pass
def get_traceback_limit(): return 1
def get_traced_memory(): return 0, 0
def reset_peak(): pass
def get_tracemalloc_memory(): return 0
def _get_traces(): return []
def _get_object_traceback(obj, /): return None

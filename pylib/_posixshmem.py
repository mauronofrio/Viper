"""CPython's _posixshmem: shared memory by name."""
import _mp


def shm_open(path, flags, mode=511): return _mp.shm_open(path, flags, mode)
def shm_unlink(path): _mp.shm_unlink(path)

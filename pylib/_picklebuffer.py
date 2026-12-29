class PickleBuffer:
    """A buffer that protocol 5 can leave out of the stream."""
    __module__ = "_pickle"
    __slots__ = ("_view", "__weakref__")

    def __init__(self, object, /): self._view = memoryview(object)

    def raw(self):
        if self._view is None:
            raise ValueError("operation forbidden on released PickleBuffer object")
        v = self._view
        if not v.contiguous:
            raise BufferError("cannot extract raw buffer from non-contiguous buffer")
        return v.cast("B") if v.format != "B" or v.ndim != 1 else v[:]

    def release(self): self._view = None

    def __buffer__(self, flags):
        if self._view is None:
            raise ValueError("operation forbidden on released PickleBuffer object")
        return self._view

    def __reduce_ex__(self, protocol):              # in the stream it is what bytes or a bytearray are
        if protocol < 5:
            import pickle
            raise pickle.PicklingError("PickleBuffer can only be pickled with protocol >= 5")
        m = self.raw()
        return (bytes, (m.tobytes(),)) if m.readonly else (bytearray, (m.tobytes(),))

class AxisError(ValueError, IndexError):
    def __init__(self, axis, ndim=None, msg_prefix=None):
        self.axis, self.ndim, self._msg = axis, ndim, axis if ndim is None and msg_prefix is None else None
        super().__init__(axis, ndim, msg_prefix)

    def __str__(self):
        return self._msg if self._msg is not None else f"axis {self.axis} is out of bounds for array of dimension {self.ndim}"


class ComplexWarning(RuntimeWarning): pass
class VisibleDeprecationWarning(UserWarning): pass
class RankWarning(RuntimeWarning): pass
class TooHardError(RuntimeError): pass
class DTypePromotionError(TypeError): pass
class UFuncTypeError(TypeError): pass

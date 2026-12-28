from typing import Any, List as _L
ArrayLike = DTypeLike = Any


class NDArray:
    def __class_getitem__(cls, k): return cls

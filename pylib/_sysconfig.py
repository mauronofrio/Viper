"""What the C module answers on Windows. There is no Python installation around a compiled program: paths are empty."""


def config_vars(): return {"EXT_SUFFIX": ".pyd", "SOABI": "", "Py_GIL_DISABLED": 0}

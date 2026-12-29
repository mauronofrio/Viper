"""The codes of the system's errors, as the Python that compiles knows them."""
_host_constants_ = None
errorcode = {v: k for k, v in list(globals().items()) if type(v) is int}

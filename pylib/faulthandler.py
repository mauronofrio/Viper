"""A crash of a Viper program always says where it happened: there is nothing to switch on."""
_enabled = False


def enable(file=None, all_threads=True, c_stack=True):
    global _enabled
    _enabled = True


def disable():
    global _enabled
    was, _enabled = _enabled, False
    return was


def is_enabled(): return _enabled


def dump_traceback(file=None, all_threads=True):
    import sys, traceback
    traceback.print_stack(file=file or sys.stderr)


def dump_traceback_later(timeout, repeat=False, file=None, exit=False): raise NotImplementedError("Viper: faulthandler.dump_traceback_later is not supported")
def cancel_dump_traceback_later(): pass

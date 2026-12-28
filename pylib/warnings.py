import sys

filters = []
_seen = set()


def warn(message, category=None, stacklevel=1, source=None, *, skip_file_prefixes=()):
    if isinstance(message, Warning):
        category = type(message)
    elif category is None:
        category = UserWarning
    text = str(message)
    action = "default"
    for a, c, m in filters:
        if issubclass(category, c) and (m is None or m.match(text)):
            action = a
            break
    else:
        if category in (DeprecationWarning, PendingDeprecationWarning, ImportWarning, ResourceWarning):
            action = "ignore"
    if action == "error":
        raise message if isinstance(message, Warning) else category(message)
    if action == "ignore":
        return
    key = (text, category)
    if action != "always" and not _records:
        if key in _seen:
            return
        _seen.add(key)
    if not isinstance(message, Warning):
        message = category(message)
    if _records:
        _records[-1].append(WarningMessage(message, category))
    else:
        showwarning(message, category, sys.argv[0] if sys.argv else "", 0)


def warn_explicit(message, category, filename, lineno, module=None, registry=None, module_globals=None, source=None):
    warn(message, category)


def showwarning(message, category, filename, lineno, file=None, line=None):
    print(f"{category.__name__}: {message}", file=file or sys.stderr)


def formatwarning(message, category, filename, lineno, line=None):
    return f"{filename}:{lineno}: {category.__name__}: {message}\n"


def filterwarnings(action, message="", category=Warning, module="", lineno=0, append=False):
    if message:
        import re
        message = re.compile(message, re.I)
    filters.insert(len(filters) if append else 0, (action, category, message or None))


def simplefilter(action, category=Warning, lineno=0, append=False):
    filterwarnings(action, "", category, append=append)


def resetwarnings():
    filters.clear()


class WarningMessage:
    def __init__(self, message, category):
        self.message, self.category, self.filename, self.lineno = message, category, "", 0


_records = []


class catch_warnings:
    def __init__(self, *, record=False, module=None, action=None, category=Warning, lineno=0, append=False):
        self._record, self._action, self._category = record, action, category

    def __enter__(self):
        self._saved = filters[:]
        if self._action:
            simplefilter(self._action, self._category)
        if self._record:
            _records.append([])
            return _records[-1]

    def __exit__(self, *a):
        filters[:] = self._saved
        if self._record:
            _records.pop()


def deprecated(msg, /, *, category=DeprecationWarning, stacklevel=1):
    return lambda f: f


def _deprecated(name, message="", *, remove=None, _version=None):
    pass

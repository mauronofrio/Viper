"""CPython's _sqlite3, on top of the native _sqlite layer."""
import weakref
import _sqlite

SQLITE_ABORT = 4
SQLITE_ABORT_ROLLBACK = 516
SQLITE_ALTER_TABLE = 26
SQLITE_ANALYZE = 28
SQLITE_ATTACH = 24
SQLITE_AUTH = 23
SQLITE_AUTH_USER = 279
SQLITE_BUSY = 5
SQLITE_BUSY_RECOVERY = 261
SQLITE_BUSY_SNAPSHOT = 517
SQLITE_BUSY_TIMEOUT = 773
SQLITE_CANTOPEN = 14
SQLITE_CANTOPEN_CONVPATH = 1038
SQLITE_CANTOPEN_DIRTYWAL = 1294
SQLITE_CANTOPEN_FULLPATH = 782
SQLITE_CANTOPEN_ISDIR = 526
SQLITE_CANTOPEN_NOTEMPDIR = 270
SQLITE_CANTOPEN_SYMLINK = 1550
SQLITE_CONSTRAINT = 19
SQLITE_CONSTRAINT_CHECK = 275
SQLITE_CONSTRAINT_COMMITHOOK = 531
SQLITE_CONSTRAINT_FOREIGNKEY = 787
SQLITE_CONSTRAINT_FUNCTION = 1043
SQLITE_CONSTRAINT_NOTNULL = 1299
SQLITE_CONSTRAINT_PINNED = 2835
SQLITE_CONSTRAINT_PRIMARYKEY = 1555
SQLITE_CONSTRAINT_ROWID = 2579
SQLITE_CONSTRAINT_TRIGGER = 1811
SQLITE_CONSTRAINT_UNIQUE = 2067
SQLITE_CONSTRAINT_VTAB = 2323
SQLITE_CORRUPT = 11
SQLITE_CORRUPT_INDEX = 779
SQLITE_CORRUPT_SEQUENCE = 523
SQLITE_CORRUPT_VTAB = 267
SQLITE_CREATE_INDEX = 1
SQLITE_CREATE_TABLE = 2
SQLITE_CREATE_TEMP_INDEX = 3
SQLITE_CREATE_TEMP_TABLE = 4
SQLITE_CREATE_TEMP_TRIGGER = 5
SQLITE_CREATE_TEMP_VIEW = 6
SQLITE_CREATE_TRIGGER = 7
SQLITE_CREATE_VIEW = 8
SQLITE_CREATE_VTABLE = 29
SQLITE_DBCONFIG_DEFENSIVE = 1010
SQLITE_DBCONFIG_DQS_DDL = 1014
SQLITE_DBCONFIG_DQS_DML = 1013
SQLITE_DBCONFIG_ENABLE_FKEY = 1002
SQLITE_DBCONFIG_ENABLE_FTS3_TOKENIZER = 1004
SQLITE_DBCONFIG_ENABLE_LOAD_EXTENSION = 1005
SQLITE_DBCONFIG_ENABLE_QPSG = 1007
SQLITE_DBCONFIG_ENABLE_TRIGGER = 1003
SQLITE_DBCONFIG_ENABLE_VIEW = 1015
SQLITE_DBCONFIG_LEGACY_ALTER_TABLE = 1012
SQLITE_DBCONFIG_LEGACY_FILE_FORMAT = 1016
SQLITE_DBCONFIG_NO_CKPT_ON_CLOSE = 1006
SQLITE_DBCONFIG_RESET_DATABASE = 1009
SQLITE_DBCONFIG_TRIGGER_EQP = 1008
SQLITE_DBCONFIG_TRUSTED_SCHEMA = 1017
SQLITE_DBCONFIG_WRITABLE_SCHEMA = 1011
SQLITE_DELETE = 9
SQLITE_DENY = 1
SQLITE_DETACH = 25
SQLITE_DONE = 101
SQLITE_DROP_INDEX = 10
SQLITE_DROP_TABLE = 11
SQLITE_DROP_TEMP_INDEX = 12
SQLITE_DROP_TEMP_TABLE = 13
SQLITE_DROP_TEMP_TRIGGER = 14
SQLITE_DROP_TEMP_VIEW = 15
SQLITE_DROP_TRIGGER = 16
SQLITE_DROP_VIEW = 17
SQLITE_DROP_VTABLE = 30
SQLITE_EMPTY = 16
SQLITE_ERROR = 1
SQLITE_ERROR_MISSING_COLLSEQ = 257
SQLITE_ERROR_RETRY = 513
SQLITE_ERROR_SNAPSHOT = 769
SQLITE_FORMAT = 24
SQLITE_FULL = 13
SQLITE_FUNCTION = 31
SQLITE_IGNORE = 2
SQLITE_INSERT = 18
SQLITE_INTERNAL = 2
SQLITE_INTERRUPT = 9
SQLITE_IOERR = 10
SQLITE_IOERR_ACCESS = 3338
SQLITE_IOERR_AUTH = 7178
SQLITE_IOERR_BEGIN_ATOMIC = 7434
SQLITE_IOERR_BLOCKED = 2826
SQLITE_IOERR_CHECKRESERVEDLOCK = 3594
SQLITE_IOERR_CLOSE = 4106
SQLITE_IOERR_COMMIT_ATOMIC = 7690
SQLITE_IOERR_CONVPATH = 6666
SQLITE_IOERR_CORRUPTFS = 8458
SQLITE_IOERR_DATA = 8202
SQLITE_IOERR_DELETE = 2570
SQLITE_IOERR_DELETE_NOENT = 5898
SQLITE_IOERR_DIR_CLOSE = 4362
SQLITE_IOERR_DIR_FSYNC = 1290
SQLITE_IOERR_FSTAT = 1802
SQLITE_IOERR_FSYNC = 1034
SQLITE_IOERR_GETTEMPPATH = 6410
SQLITE_IOERR_LOCK = 3850
SQLITE_IOERR_MMAP = 6154
SQLITE_IOERR_NOMEM = 3082
SQLITE_IOERR_RDLOCK = 2314
SQLITE_IOERR_READ = 266
SQLITE_IOERR_ROLLBACK_ATOMIC = 7946
SQLITE_IOERR_SEEK = 5642
SQLITE_IOERR_SHMLOCK = 5130
SQLITE_IOERR_SHMMAP = 5386
SQLITE_IOERR_SHMOPEN = 4618
SQLITE_IOERR_SHMSIZE = 4874
SQLITE_IOERR_SHORT_READ = 522
SQLITE_IOERR_TRUNCATE = 1546
SQLITE_IOERR_UNLOCK = 2058
SQLITE_IOERR_VNODE = 6922
SQLITE_IOERR_WRITE = 778
SQLITE_LIMIT_ATTACHED = 7
SQLITE_LIMIT_COLUMN = 2
SQLITE_LIMIT_COMPOUND_SELECT = 4
SQLITE_LIMIT_EXPR_DEPTH = 3
SQLITE_LIMIT_FUNCTION_ARG = 6
SQLITE_LIMIT_LENGTH = 0
SQLITE_LIMIT_LIKE_PATTERN_LENGTH = 8
SQLITE_LIMIT_SQL_LENGTH = 1
SQLITE_LIMIT_TRIGGER_DEPTH = 10
SQLITE_LIMIT_VARIABLE_NUMBER = 9
SQLITE_LIMIT_VDBE_OP = 5
SQLITE_LIMIT_WORKER_THREADS = 11
SQLITE_LOCKED = 6
SQLITE_LOCKED_SHAREDCACHE = 262
SQLITE_LOCKED_VTAB = 518
SQLITE_MISMATCH = 20
SQLITE_MISUSE = 21
SQLITE_NOLFS = 22
SQLITE_NOMEM = 7
SQLITE_NOTADB = 26
SQLITE_NOTFOUND = 12
SQLITE_NOTICE = 27
SQLITE_NOTICE_RECOVER_ROLLBACK = 539
SQLITE_NOTICE_RECOVER_WAL = 283
SQLITE_OK = 0
SQLITE_OK_LOAD_PERMANENTLY = 256
SQLITE_OK_SYMLINK = 512
SQLITE_PERM = 3
SQLITE_PRAGMA = 19
SQLITE_PROTOCOL = 15
SQLITE_RANGE = 25
SQLITE_READ = 20
SQLITE_READONLY = 8
SQLITE_READONLY_CANTINIT = 1288
SQLITE_READONLY_CANTLOCK = 520
SQLITE_READONLY_DBMOVED = 1032
SQLITE_READONLY_DIRECTORY = 1544
SQLITE_READONLY_RECOVERY = 264
SQLITE_READONLY_ROLLBACK = 776
SQLITE_RECURSIVE = 33
SQLITE_REINDEX = 27
SQLITE_ROW = 100
SQLITE_SAVEPOINT = 32
SQLITE_SCHEMA = 17
SQLITE_SELECT = 21
SQLITE_TOOBIG = 18
SQLITE_TRANSACTION = 22
SQLITE_UPDATE = 23
SQLITE_WARNING = 28
SQLITE_WARNING_AUTOINDEX = 284
_RESULTS = {0: 'SQLITE_OK', 1: 'SQLITE_ERROR', 2: 'SQLITE_INTERNAL', 3: 'SQLITE_PERM', 4: 'SQLITE_ABORT', 5: 'SQLITE_BUSY', 6: 'SQLITE_LOCKED', 7: 'SQLITE_NOMEM', 8: 'SQLITE_READONLY', 9: 'SQLITE_INTERRUPT', 10: 'SQLITE_IOERR', 11: 'SQLITE_CORRUPT', 12: 'SQLITE_NOTFOUND', 13: 'SQLITE_FULL', 14: 'SQLITE_CANTOPEN', 15: 'SQLITE_PROTOCOL', 16: 'SQLITE_EMPTY', 17: 'SQLITE_SCHEMA', 18: 'SQLITE_TOOBIG', 19: 'SQLITE_CONSTRAINT', 20: 'SQLITE_MISMATCH', 21: 'SQLITE_MISUSE', 22: 'SQLITE_NOLFS', 23: 'SQLITE_AUTH', 24: 'SQLITE_FORMAT', 25: 'SQLITE_RANGE', 26: 'SQLITE_NOTADB', 27: 'SQLITE_NOTICE', 28: 'SQLITE_WARNING', 100: 'SQLITE_ROW', 101: 'SQLITE_DONE', 256: 'SQLITE_OK_LOAD_PERMANENTLY', 257: 'SQLITE_ERROR_MISSING_COLLSEQ', 261: 'SQLITE_BUSY_RECOVERY', 262: 'SQLITE_LOCKED_SHAREDCACHE', 264: 'SQLITE_READONLY_RECOVERY', 266: 'SQLITE_IOERR_READ', 267: 'SQLITE_CORRUPT_VTAB', 270: 'SQLITE_CANTOPEN_NOTEMPDIR', 275: 'SQLITE_CONSTRAINT_CHECK', 279: 'SQLITE_AUTH_USER', 283: 'SQLITE_NOTICE_RECOVER_WAL', 284: 'SQLITE_WARNING_AUTOINDEX', 512: 'SQLITE_OK_SYMLINK', 513: 'SQLITE_ERROR_RETRY', 516: 'SQLITE_ABORT_ROLLBACK', 517: 'SQLITE_BUSY_SNAPSHOT', 518: 'SQLITE_LOCKED_VTAB', 520: 'SQLITE_READONLY_CANTLOCK', 522: 'SQLITE_IOERR_SHORT_READ', 523: 'SQLITE_CORRUPT_SEQUENCE', 526: 'SQLITE_CANTOPEN_ISDIR', 531: 'SQLITE_CONSTRAINT_COMMITHOOK', 539: 'SQLITE_NOTICE_RECOVER_ROLLBACK', 769: 'SQLITE_ERROR_SNAPSHOT', 773: 'SQLITE_BUSY_TIMEOUT', 776: 'SQLITE_READONLY_ROLLBACK', 778: 'SQLITE_IOERR_WRITE', 779: 'SQLITE_CORRUPT_INDEX', 782: 'SQLITE_CANTOPEN_FULLPATH', 787: 'SQLITE_CONSTRAINT_FOREIGNKEY', 1032: 'SQLITE_READONLY_DBMOVED', 1034: 'SQLITE_IOERR_FSYNC', 1038: 'SQLITE_CANTOPEN_CONVPATH', 1043: 'SQLITE_CONSTRAINT_FUNCTION', 1288: 'SQLITE_READONLY_CANTINIT', 1290: 'SQLITE_IOERR_DIR_FSYNC', 1294: 'SQLITE_CANTOPEN_DIRTYWAL', 1299: 'SQLITE_CONSTRAINT_NOTNULL', 1544: 'SQLITE_READONLY_DIRECTORY', 1546: 'SQLITE_IOERR_TRUNCATE', 1550: 'SQLITE_CANTOPEN_SYMLINK', 1555: 'SQLITE_CONSTRAINT_PRIMARYKEY', 1802: 'SQLITE_IOERR_FSTAT', 1811: 'SQLITE_CONSTRAINT_TRIGGER', 2058: 'SQLITE_IOERR_UNLOCK', 2067: 'SQLITE_CONSTRAINT_UNIQUE', 2314: 'SQLITE_IOERR_RDLOCK', 2323: 'SQLITE_CONSTRAINT_VTAB', 2570: 'SQLITE_IOERR_DELETE', 2579: 'SQLITE_CONSTRAINT_ROWID', 2826: 'SQLITE_IOERR_BLOCKED', 2835: 'SQLITE_CONSTRAINT_PINNED', 3082: 'SQLITE_IOERR_NOMEM', 3338: 'SQLITE_IOERR_ACCESS', 3594: 'SQLITE_IOERR_CHECKRESERVEDLOCK', 3850: 'SQLITE_IOERR_LOCK', 4106: 'SQLITE_IOERR_CLOSE', 4362: 'SQLITE_IOERR_DIR_CLOSE', 4618: 'SQLITE_IOERR_SHMOPEN', 4874: 'SQLITE_IOERR_SHMSIZE', 5130: 'SQLITE_IOERR_SHMLOCK', 5386: 'SQLITE_IOERR_SHMMAP', 5642: 'SQLITE_IOERR_SEEK', 5898: 'SQLITE_IOERR_DELETE_NOENT', 6154: 'SQLITE_IOERR_MMAP', 6410: 'SQLITE_IOERR_GETTEMPPATH', 6666: 'SQLITE_IOERR_CONVPATH', 6922: 'SQLITE_IOERR_VNODE', 7178: 'SQLITE_IOERR_AUTH', 7434: 'SQLITE_IOERR_BEGIN_ATOMIC', 7690: 'SQLITE_IOERR_COMMIT_ATOMIC', 7946: 'SQLITE_IOERR_ROLLBACK_ATOMIC', 8202: 'SQLITE_IOERR_DATA', 8458: 'SQLITE_IOERR_CORRUPTFS'}

PARSE_DECLTYPES, PARSE_COLNAMES, LEGACY_TRANSACTION_CONTROL = 1, 2, -1
sqlite_version, _deprecated_version, threadsafety = _sqlite.version, "2.6.0", 3
adapters, converters = {}, {}
_declared = {}              # the declared types met -> their first word


class _Ignored:
    err_msg = None

    def __init__(self, exc, who):
        self.exc_type, self.exc_value, self.exc_traceback, self.object = type(exc), exc, exc.__traceback__, who


def _report(exc, who):
    import sys
    sys.unraisablehook(_Ignored(exc, who))


def enable_callback_tracebacks(enable, /): _sqlite.tracebacks(_report if enable else None)


class Warning(Exception): pass
class Error(Exception): pass
class InterfaceError(Error): pass
class DatabaseError(Error): pass
class InternalError(DatabaseError): pass
class OperationalError(DatabaseError): pass
class ProgrammingError(DatabaseError): pass
class IntegrityError(DatabaseError): pass
class DataError(DatabaseError): pass
class NotSupportedError(DatabaseError): pass


for _c in (Warning, Error, InterfaceError, DatabaseError, InternalError, OperationalError, ProgrammingError, IntegrityError, DataError, NotSupportedError):
    _c.__module__ = "sqlite3"


class PrepareProtocol: pass


def _raise(code, text):
    k = code & 255
    if k == 7:
        raise MemoryError
    cls = (InternalError if k in (2, 12) else DatabaseError if k == 11 else DataError if k == 18 else IntegrityError if k in (19, 20) else InterfaceError if k in (21, 25) else
           OperationalError if k in (1, 3, 4, 5, 6, 8, 9, 10, 13, 14, 15, 16, 17) else DatabaseError)
    e = cls(text)
    e.sqlite_errorcode, e.sqlite_errorname = code, _RESULTS.get(code, "unknown")
    raise e


def register_adapter(type, adapter, /): adapters[type, PrepareProtocol] = adapter
def register_converter(typename, converter, /): converters[typename.upper()] = converter
def complete_statement(statement): return _sqlite.complete(statement)


def adapt(obj, proto=PrepareProtocol, *alt):
    f = adapters.get((type(obj), proto))
    if f is not None:
        return f(obj)
    for name, who, arg in (("__adapt__", proto, obj), ("__conform__", obj, proto)):
        f = getattr(who, name, None)
        if f is not None:
            r = f(arg)
            if r is not None:
                return r
    if alt:
        return alt[0]
    raise ProgrammingError("can't adapt")


_BASIC = (int, float, str, bytes, bytearray, memoryview, type(None))


def _keyword(sql):
    """First word of a statement, after blanks and comments; None if there is no statement."""
    i, n = 0, len(sql)
    while i < n:
        c = sql[i]
        if c in " \t\r\n\f;":
            i += 1
        elif sql.startswith("--", i):
            i = sql.find("\n", i)
            if i < 0:
                return None
        elif sql.startswith("/*", i):
            i = sql.find("*/", i)
            if i < 0:
                return None
            i += 2
        else:
            break
    if i >= n:
        return None
    j = i
    while j < n and sql[j].isalpha():
        j += 1
    return sql[i:j].upper()


class Statement:
    __slots__ = ("handle", "sql", "dml", "names", "columns")


class Cursor:
    def __init__(self, connection, /):
        if not isinstance(connection, Connection):
            raise TypeError(f"Cursor() argument 1 must be sqlite3.Connection, not {type(connection).__name__}")
        self.connection, self.arraysize, self.description, self.rowcount, self.lastrowid = connection, 1, None, -1, None
        self.row_factory, self._st, self._closed, self._conv = connection.row_factory, None, False, None

    def _check(self):
        if self._closed:
            raise ProgrammingError("Cannot operate on a closed cursor.")
        self.connection._check()

    def _drop(self):
        if self._st is not None:
            st, self._st = self._st, None
            self.connection._release(st)

    def _bind(self, st, params):
        names, h = st.names, st.handle
        if type(params) in (tuple, list) or (not isinstance(params, dict) and hasattr(params, "__len__") and hasattr(params, "__getitem__") and not hasattr(params, "keys")):
            if len(params) != len(names):
                raise ProgrammingError(f"Incorrect number of bindings supplied. The current statement uses {len(names)}, and there are {len(params)} supplied.")
            i = _sqlite.bind_all(h, params)
            while i >= 0:
                self._one(h, i + 1, params[i], i + 1)
                i += 1
                while i < len(names) and _sqlite.bind(h, i + 1, params[i]) == 0:
                    i += 1
                if i == len(names):
                    break
        elif hasattr(params, "__getitem__") and (isinstance(params, dict) or hasattr(params, "keys")):
            for i, name in enumerate(names, 1):
                if name is None:
                    raise ProgrammingError(f"Binding {i} has no name, but you supplied a dictionary (which has only names).")
                try:
                    v = params[name[1:]]
                except LookupError:
                    raise ProgrammingError(f"You did not supply a value for binding parameter :{name[1:]}.") from None
                self._one(h, i, v, f":{name[1:]}")
        else:
            raise ProgrammingError("parameters are of unsupported type")

    def _one(self, h, i, v, label):
        if type(v) not in _BASIC:
            v = adapt(v, PrepareProtocol, v)
        r = _sqlite.bind(h, i, v)
        if r < 0:
            for t in (str, int, float, bytes):                      # subclasses of the basic types
                if isinstance(v, t):
                    r = _sqlite.bind(h, i, t.__str__(v) if t is str else t(v))
                    break
            else:
                raise ProgrammingError(f"Error binding parameter {label}: type '{type(v).__name__}' is not supported")
        if r:
            self.connection._fail()

    def _describe(self, st):
        cols = _sqlite.columns(st.handle)
        c, d = self.connection, []
        self._conv = [] if c._detect else None
        for name, decl in cols:
            if c._detect:
                f = None
                if c._detect & PARSE_COLNAMES and "[" in name:
                    f = converters.get(name[name.index("[") + 1:].partition("]")[0].upper())
                if f is None and c._detect & PARSE_DECLTYPES and decl:
                    if (kind := _declared.get(decl)) is None:
                        kind = _declared[decl] = decl.replace("(", " ").split(" ")[0].upper()
                    f = converters.get(kind)
                self._conv.append(f)
            if c._detect & PARSE_COLNAMES and "[" in name:
                name = name[:name.index("[")].rstrip(" ") if name[:name.index("[")].endswith(" ") else name
            d.append((name, None, None, None, None, None, None))
        self.description = tuple(d) if d else None

    def execute(self, sql, parameters=(), /):
        try:
            self._check()
        except ProgrammingError:
            self.rowcount = -1
            raise
        if not isinstance(sql, str):
            raise TypeError(f"execute() argument 1 must be str, not {type(sql).__name__}")
        self._drop()
        return self._run(sql, (parameters,), False)

    def executemany(self, sql, seq_of_parameters, /):
        try:
            self._check()
        except ProgrammingError:
            self.rowcount = -1
            raise
        if not isinstance(sql, str):
            raise TypeError(f"executemany() argument 1 must be str, not {type(sql).__name__}")
        self._drop()
        return self._run(sql, seq_of_parameters, True)

    def _run(self, sql, groups, many):
        c = self.connection
        d = c._db
        st = c._prepare(sql)
        self.description, self.rowcount = None, -1
        if st is None:
            return self
        if many and not st.dml:
            c._release(st)
            raise ProgrammingError("executemany() can only execute DML statements.")
        self._st = st
        h = st.handle
        try:
            if st.dml:
                self.rowcount = 0
                if c._autocommit == LEGACY_TRANSACTION_CONTROL and c._isolation is not None and _sqlite.autocommit(d):
                    c._exec("BEGIN " + c._isolation if c._isolation else "BEGIN")
            r = 101
            for params in groups:
                self._bind(st, params)
                r = _sqlite.step(h)
                if r != 100 and r != 101:
                    c._fail()
                if not many:
                    self._describe(st)
                    self.lastrowid = _sqlite.last_rowid(d)
                if r == 101:
                    if st.dml:
                        self.rowcount += _sqlite.changes(d)
                    _sqlite.reset(h)
                elif many:
                    while r == 100:
                        r = _sqlite.step(h)
                    if r != 101:
                        c._fail()
                    self.rowcount += _sqlite.changes(d)
                    _sqlite.reset(h)
        except BaseException:
            self.rowcount = -1
            self._drop()
            raise
        if r == 101:
            self._drop()
        return self

    def executescript(self, sql_script, /):
        self._check()
        if not isinstance(sql_script, str):
            raise TypeError(f"executescript() argument must be str, not {type(sql_script).__name__}")
        c = self.connection
        if "\0" in sql_script:
            raise ValueError("embedded null character")
        if c._autocommit == LEGACY_TRANSACTION_CONTROL and not _sqlite.autocommit(c._db):
            c._exec("COMMIT")
        while sql_script:
            r, h, sql_script = _sqlite.prepare(c._db, sql_script)
            if r:
                c._fail()
            if h is None:
                continue
            r = 100
            while r == 100:
                r = _sqlite.step(h)
            if r != 101:
                c._fail()
            _sqlite.finalize(h)
        return self

    def __iter__(self): return self

    def __next__(self):
        self._check()
        st = self._st
        if st is None:
            raise StopIteration
        c, h = self.connection, st.handle
        f = c.text_factory
        row = _sqlite.row(h, f is not str)
        conv = self._conv if self._conv is not None and any(self._conv) else None
        if f is not str:
            row = tuple([(v[0] if f is bytes else f(v[0])) if type(v) is tuple else v for v in row])
        else:
            for i, v in enumerate(row):
                if type(v) is tuple and (conv is None or conv[i] is None):
                    raise OperationalError(f"Could not decode to UTF-8 column '{self.description[i][0]}' with text '{v[0].decode('utf-8', 'replace')}'")
        if conv is not None:
            row = tuple([v if k is None else None if b is None else k(b) for v, k, b in zip(row, conv, _sqlite.raw(h))])
        r = _sqlite.step(h)
        if r != 100:
            if r != 101:
                try:
                    c._fail()
                finally:
                    self._drop()
            if st.dml:
                self.rowcount = _sqlite.changes(c._db)
            self._drop()
        return row if self.row_factory is None else self.row_factory(self, row)

    def fetchone(self): return next(self, None)

    def _rows(self, n):
        """The next n rows, all of them if 0."""
        out = []
        self._check()
        st, c = self._st, self.connection
        if st is not None and c.text_factory is str and self.row_factory is None and not (self._conv and any(self._conv)):
            r = _sqlite.rows(st.handle, out, n)          # stops at a row that is not simple
            if r != 100:
                if r != 101:
                    try:
                        c._fail()
                    finally:
                        self._drop()
                if st.dml:
                    self.rowcount = _sqlite.changes(c._db)
                self._drop()
                return out
        while len(out) != n or not n:
            r = next(self, self)
            if r is self:
                break
            out.append(r)
        return out

    def fetchmany(self, size=None):
        if size is None:
            size = self.arraysize
        elif not hasattr(type(size), "__index__"):
            raise TypeError(f"'{type(size).__name__}' object cannot be interpreted as an integer")
        return self._rows(max(size.__index__(), 0))

    def fetchall(self): return self._rows(0)

    def close(self):
        self.connection._check()
        self._drop()
        self._closed = True

    def setinputsizes(self, sizes, /): pass
    def setoutputsize(self, size, column=None, /): pass


class Row:
    def __new__(cls, cursor, data, /):
        if not isinstance(cursor, Cursor):
            raise TypeError(f"Row() argument 1 must be sqlite3.Cursor, not {type(cursor).__name__}")
        r = object.__new__(cls)
        r._d, r._names = data, cursor.description
        return r

    def keys(self): return [d[0] for d in self._names]

    def __getitem__(self, k):
        if isinstance(k, str):
            low = k.lower()
            for i, d in enumerate(self._names):
                if d[0] == k or d[0].lower() == low:
                    return self._d[i]
            raise IndexError("No item with that key")
        if not isinstance(k, (int, slice)):
            raise IndexError("Index must be int or string")
        return self._d[k]

    def __len__(self): return len(self._d)
    def __iter__(self): return iter(self._d)
    def __hash__(self): return hash(self._names) ^ hash(self._d)
    def __eq__(self, o): return self._names == o._names and self._d == o._d if isinstance(o, Row) else NotImplemented
    def __ne__(self, o): return not self == o if isinstance(o, Row) else NotImplemented


_OPEN = object()


class Blob:
    """Access to one BLOB of a table without reading all of it."""
    __iter__ = __contains__ = None

    def __new__(cls, connection=None, handle=None, key=None):
        if key is not _OPEN:
            raise TypeError("cannot create 'sqlite3.Blob' instances")
        b = object.__new__(cls)
        b._con, b._blob, b._at = connection, handle, 0
        return b

    def _check(self):
        self._con._check()
        if self._blob is None:
            raise ProgrammingError("Cannot operate on a closed blob.")

    def _close(self):
        if self._blob is not None:
            h, self._blob = self._blob, None
            _sqlite.blob_close(h)

    def close(self):
        self._con._check()
        self._close()

    def _get(self, n, at):
        r = _sqlite.blob_read(self._blob, n, at)
        if type(r) is int:
            self._con._fail()
        return r

    def _put(self, data, at):
        if len(data) > _sqlite.blob_bytes(self._blob) - at:
            raise ValueError("data longer than blob length")
        if _sqlite.blob_write(self._blob, data, at):
            self._con._fail()

    def read(self, length=-1, /):
        self._check()
        left = _sqlite.blob_bytes(self._blob) - self._at
        n = length.__index__()
        if n < 0 or n > left:
            n = left
        if n <= 0:
            return b""
        r = self._get(n, self._at)
        self._at += n
        return r

    def write(self, data, /):
        data = _bytes(data)
        self._check()
        self._put(data, self._at)
        self._at += len(data)

    def seek(self, offset, origin=0, /):
        self._check()
        size = _sqlite.blob_bytes(self._blob)
        if origin not in (0, 1, 2):
            raise ValueError("'origin' should be os.SEEK_SET, os.SEEK_CUR, or os.SEEK_END")
        base = 0 if origin == 0 else self._at if origin == 1 else size
        if offset > 2147483647 - base:
            raise OverflowError("seek offset results in overflow")
        if not 0 <= offset + base <= size:
            raise ValueError("offset out of blob range")
        self._at = offset + base

    def tell(self):
        self._check()
        return self._at

    def __len__(self):
        self._check()
        return _sqlite.blob_bytes(self._blob)

    def __enter__(self):
        self._check()
        return self

    def __exit__(self, type, val, tb, /):
        self._check()
        self._close()
        return False

    def _index(self, k):
        n = _sqlite.blob_bytes(self._blob)
        i = k.__index__()
        if i < 0:
            i += n
        if not 0 <= i < n:
            raise IndexError("Blob index out of range")
        return i

    def __getitem__(self, k):
        self._check()
        if hasattr(type(k), "__index__"):
            return self._get(1, self._index(k))[0]
        if not isinstance(k, slice):
            raise TypeError("Blob indices must be integers")
        r = range(*k.indices(_sqlite.blob_bytes(self._blob)))
        if not r:
            return b""
        low, high = min(r[0], r[-1]), max(r[0], r[-1])
        data = self._get(high - low + 1, low)
        return data if r.step == 1 else bytes([data[i - low] for i in r])

    def __setitem__(self, k, value):
        self._check()
        if hasattr(type(k), "__index__"):
            if not isinstance(value, int):
                raise TypeError(f"'{type(value).__name__}' object cannot be interpreted as an integer")
            i = self._index(k)
            if not 0 <= value <= 255:
                raise ValueError("byte must be in range(0, 256)")
            self._put(bytes([value]), i)
            return
        if not isinstance(k, slice):
            raise TypeError("Blob indices must be integers")
        r = range(*k.indices(_sqlite.blob_bytes(self._blob)))
        if not r:
            return
        value = _bytes(value)
        if len(value) != len(r):
            raise IndexError("Blob slice assignment is wrong size")
        if r.step == 1:
            self._put(value, r[0])
            return
        low, high = min(r[0], r[-1]), max(r[0], r[-1])
        data = bytearray(self._get(high - low + 1, low))
        for i, x in zip(r, value):
            data[i - low] = x
        self._put(bytes(data), low)

    def __delitem__(self, k):
        self._check()
        if hasattr(type(k), "__index__"):
            raise TypeError("Blob doesn't support item deletion")
        if isinstance(k, slice):
            raise TypeError("Blob doesn't support slice deletion")
        raise TypeError("Blob indices must be integers")


def _bytes(data):
    try:
        return memoryview(data).tobytes()
    except TypeError:
        raise TypeError(f"a bytes-like object is required, not '{type(data).__name__}'") from None


_LEVELS = ("", "DEFERRED", "IMMEDIATE", "EXCLUSIVE")


class Connection:
    Warning, Error, InterfaceError, DatabaseError, InternalError = Warning, Error, InterfaceError, DatabaseError, InternalError
    OperationalError, ProgrammingError, IntegrityError, DataError, NotSupportedError = OperationalError, ProgrammingError, IntegrityError, DataError, NotSupportedError

    def __init__(self, database, timeout=5.0, detect_types=0, isolation_level="", check_same_thread=True, factory=None, cached_statements=128, uri=False, *, autocommit=LEGACY_TRANSACTION_CONTROL):
        self._db = None
        name = database.__fspath__() if hasattr(database, "__fspath__") else database
        if isinstance(name, bytes):
            name = name.decode()
        if not isinstance(name, str):
            raise TypeError(f"expected str, bytes or os.PathLike object, not {type(name).__name__}")
        self.isolation_level = isolation_level
        db = _sqlite.open(name, 6 | (64 if uri else 0), int(timeout * 1000))
        if type(db) is tuple:
            _raise(*db)
        self._thread = _sqlite.thread() if check_same_thread else None
        self._db, self._detect, self._idle, self._keep = db, detect_types, {}, cached_statements
        self.row_factory, self.text_factory = None, str
        self._blobs, self._hooks = weakref.WeakSet(), {}
        self._autocommit = autocommit
        if autocommit is False:
            self._exec("BEGIN")

    def _check(self):
        self._own_thread()
        self._open()

    def _open(self):
        if self._db is None:
            raise ProgrammingError("Cannot operate on a closed database.")

    def _own_thread(self):
        if self._thread is not None and self._thread != _sqlite.thread():
            raise ProgrammingError(f"SQLite objects created in a thread can only be used in that same thread. The object was created in thread id {self._thread} and this is thread id {_sqlite.thread()}.")

    def _fail(self): _raise(*_sqlite.error(self._db))

    def _exec(self, sql):
        r, h, rest = _sqlite.prepare(self._db, sql)
        if r == 0:
            r = _sqlite.step(h)
        if r not in (0, 100, 101):
            self._fail()

    def _prepare(self, sql):
        st = self._idle.pop(sql, None)
        if st is not None:
            return st
        if "\0" in sql:
            raise ProgrammingError("the query contains a null character")
        r, h, rest = _sqlite.prepare(self._db, sql)
        if r:
            self._fail()
        if rest and _keyword(rest) is not None:
            raise ProgrammingError("You can only execute one statement at a time.")
        if h is None:
            return None
        st = Statement()
        st.handle, st.sql, st.dml, st.names = h, sql, _keyword(sql) in ("INSERT", "UPDATE", "DELETE", "REPLACE"), _sqlite.parameters(h)
        return st

    def _release(self, st):
        if self._db is None:
            return
        _sqlite.reset(st.handle)
        if len(self._idle) < self._keep:
            _sqlite.clear(st.handle)
            self._idle[st.sql] = st
        else:
            _sqlite.finalize(st.handle)

    @property
    def isolation_level(self):
        self._open()
        return self._isolation

    @isolation_level.setter
    def isolation_level(self, v):
        if v is not None:
            if not isinstance(v, str):
                raise TypeError("isolation_level must be str or None")
            if v.upper() not in _LEVELS:
                raise ValueError("isolation_level string must be '', 'DEFERRED', 'IMMEDIATE', or 'EXCLUSIVE'")
            v = v.upper()
        if v is None and hasattr(self, "_isolation"):
            self._check()
            if not _sqlite.autocommit(self._db):
                self._exec("COMMIT")
        self._isolation = v

    @property
    def autocommit(self):
        self._check()
        return self._autocommit

    @autocommit.setter
    def autocommit(self, v):
        self._check()
        if v is True and not _sqlite.autocommit(self._db):
            self._exec("COMMIT")
        elif v is False and _sqlite.autocommit(self._db):
            self._exec("BEGIN")
        self._autocommit = v

    @property
    def in_transaction(self):
        self._open()
        return not _sqlite.autocommit(self._db)

    @property
    def total_changes(self):
        self._open()
        return _sqlite.total_changes(self._db)

    def cursor(self, factory=Cursor):
        self._check()
        c = factory(self)
        if not isinstance(c, Cursor):
            raise TypeError(f"factory must return a cursor, not {type(c).__name__}")
        return c

    def execute(self, sql, parameters=(), /): return self.cursor().execute(sql, parameters)
    def executemany(self, sql, parameters, /): return self.cursor().executemany(sql, parameters)
    def executescript(self, sql_script, /): return self.cursor().executescript(sql_script)

    def _end(self, word):
        self._check()
        if self._autocommit is True:
            return
        if not _sqlite.autocommit(self._db):
            self._exec(word)
        if self._autocommit is False:
            self._exec("BEGIN")

    def commit(self): self._end("COMMIT")
    def rollback(self): self._end("ROLLBACK")

    def close(self):
        if self._db is None:
            return
        self._own_thread()
        if self._autocommit is False and not _sqlite.autocommit(self._db):
            self._exec("ROLLBACK")
        for st in self._idle.values():
            _sqlite.finalize(st.handle)
        self._idle.clear()
        for b in list(self._blobs):
            b._close()
        db, self._db = self._db, None
        _sqlite.close(db)
        self._hooks.clear()

    def __enter__(self):
        self._check()
        return self

    def __exit__(self, kind, value, tb):
        if kind is None:
            try:
                self.commit()
            except BaseException:
                self.rollback()
                raise
        else:
            self.rollback()
        return False

    def __call__(self, sql, /):
        self._check()
        if not isinstance(sql, str):
            raise TypeError(f"argument 1 must be str, not {type(sql).__name__}")
        return self._prepare(sql)

    def create_function(self, name, narg, func, /, *, deterministic=False):
        self._check()
        if _sqlite.function(self._db, name, narg, deterministic, func, False):
            raise OperationalError("Error creating function")

    def create_aggregate(self, name, n_arg, aggregate_class, /):
        self._check()
        if _sqlite.function(self._db, name, n_arg, False, aggregate_class, True):
            raise OperationalError("Error creating aggregate")

    def create_collation(self, name, callback, /):
        self._check()
        if callback is not None and not callable(callback):
            raise TypeError("parameter must be callable")
        if _sqlite.collation(self._db, name, callback):
            self._fail()

    def create_window_function(self, name, num_params, aggregate_class, /):
        self._check()
        r = _sqlite.window(self._db, name, num_params, aggregate_class)
        if r:
            raise ProgrammingError(_sqlite.errstr(r))

    def set_authorizer(self, authorizer_callback):
        self._check()
        r, keep = _sqlite.authorizer(self._db, authorizer_callback)
        self._hooks["authorizer"] = keep
        if r:
            raise OperationalError("Error setting authorizer callback")

    def set_progress_handler(self, progress_handler, n):
        self._check()
        self._hooks["progress"] = _sqlite.progress(self._db, progress_handler, n)

    def set_trace_callback(self, trace_callback):
        self._check()
        self._hooks["trace"] = _sqlite.trace(self._db, trace_callback)

    def enable_load_extension(self, enable, /):
        self._check()
        if _sqlite.extensions(self._db, enable):
            raise OperationalError("Error enabling load extension")

    def load_extension(self, name, /, *, entrypoint=None):
        self._check()
        e = _sqlite.load(self._db, name, entrypoint)
        if e is not None:
            raise OperationalError(e)

    def blobopen(self, table, column, row, /, *, readonly=False, name="main"):
        self._check()
        h = _sqlite.blob_open(self._db, name, table, column, row, not readonly)
        if type(h) is int:
            if h == SQLITE_MISUSE:
                raise InterfaceError(_sqlite.errstr(h))
            self._fail()
        b = Blob(self, h, _OPEN)
        self._blobs.add(b)
        return b

    def serialize(self, *, name="main"):
        self._check()
        r = _sqlite.serialize(self._db, name)
        if r is None:
            raise OperationalError(f"unable to serialize '{name}'")
        return r

    def deserialize(self, data, /, *, name="main"):
        self._check()
        if _sqlite.deserialize(self._db, data if isinstance(data, str) else _bytes(data), name):
            self._fail()

    def getconfig(self, op, /):
        self._check()
        return bool(self._config(op, -1))

    def setconfig(self, op, enable=True, /):
        self._check()
        if self._config(op, bool(enable)) != bool(enable):
            raise OperationalError("Unable to set config")

    def _config(self, op, value):
        if not SQLITE_DBCONFIG_ENABLE_FKEY <= op <= SQLITE_DBCONFIG_TRUSTED_SCHEMA:
            raise ValueError(f"unknown config 'op': {op}")
        r, now = _sqlite.config(self._db, op, value)
        if r:
            self._fail()
        return now

    def interrupt(self):
        self._open()
        _sqlite.interrupt(self._db)

    def getlimit(self, category, /): return self.setlimit(category, -1)

    def setlimit(self, category, limit, /):
        self._check()
        r = _sqlite.limit(self._db, category, limit)
        if r < 0:
            raise ProgrammingError("'category' is out of bounds")
        return r

    def backup(self, target, *, pages=-1, progress=None, name="main", sleep=0.25):
        import time
        self._check()
        if not isinstance(target, Connection):
            raise TypeError(f"backup() argument 1 must be sqlite3.Connection, not {type(target).__name__}")
        if target is self:
            raise ValueError("target cannot be the same connection instance")
        target._check()
        b = _sqlite.backup_init(target._db, "main", self._db, name)
        if b is None:
            target._fail()
        while True:
            r, left, total = _sqlite.backup_step(b, pages or -1)
            if progress is not None:
                progress(r, left, total)
            if r in (5, 6):
                time.sleep(sleep)
            elif r != 0:
                break
        r = _sqlite.backup_finish(b)
        if r:
            _raise(r, _sqlite.errstr(r))

    def iterdump(self, *, filter=None):
        self._check()
        from sqlite3.dump import _iterdump
        return _iterdump(self, filter=filter)


def connect(database, timeout=5.0, detect_types=0, isolation_level="", check_same_thread=True, factory=Connection, cached_statements=128, uri=False, *, autocommit=LEGACY_TRANSACTION_CONTROL):
    return factory(database, timeout, detect_types, isolation_level, check_same_thread, factory, cached_statements, uri, autocommit=autocommit)


for _c in (Connection, Cursor, Row, Blob, Statement, PrepareProtocol):
    _c.__module__ = "sqlite3"

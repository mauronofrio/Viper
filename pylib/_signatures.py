"""The parameters of the functions and methods that CPython writes in C, for inspect.signature(). The names come first: those of one line have the same ones."""
DEFAULTS = {"' '": ' ', "''": '', "'C'": 'C', "'\\n'": '\n', "'big'": 'big', "'r'": 'r', "'strict'": 'strict', "'utf-8'": 'utf-8', '()': (), '-1': -1, '0': 0, '0.0': 0.0, '1': 1, '1e-09': 1e-09, '2': 2, '4': 4, '511': 511, '8': 8, '9223372036854775807': 9223372036854775807, 'False': False, 'None': None, 'True': True, "b' '": b' ', "b''": b''}
TEXT = r'''
abs math.acos math.acosh math.asin math.asinh math.atan math.atanh math.cbrt math.ceil math.cos math.cosh math.degrees math.erf math.erfc math.exp math.exp2 math.expm1 math.fabs math.floor math.frexp math.gamma math.isfinite math.isinf math.isnan math.lgamma math.log1p math.log10 math.log2 math.modf math.radians math.sin math.sinh math.sqrt math.tan math.tanh math.trunc math.ulp: x, /
aiter: async_iterable, /
all any itertools.cycle itertools.pairwise itertools._tee: iterable, /
ascii callable hash id len repr gc.is_tracked gc.is_finalized: obj, /
atexit.register: func, /, *args, **kwargs
atexit.unregister: func, /
bin hex oct: number, /
bool: object=False, /
bool.__and__ bool.__rand__ bool.__xor__ bool.__rxor__ bool.__or__ bool.__ror__ memoryview.__lt__ memoryview.__le__ memoryview.__eq__ memoryview.__ne__ memoryview.__gt__ memoryview.__ge__ bytearray.__lt__ bytearray.__le__ bytearray.__eq__ bytearray.__ne__ bytearray.__gt__ bytearray.__ge__ bytearray.__mod__ bytearray.__rmod__ bytearray.__add__ bytearray.__mul__ bytearray.__rmul__ bytearray.__iadd__ bytearray.__imul__ bytearray.remove bytes.__lt__ bytes.__le__ bytes.__eq__ bytes.__ne__ bytes.__gt__ bytes.__ge__ bytes.__mod__ bytes.__rmod__ bytes.__add__ bytes.__mul__ bytes.__rmul__ complex.__lt__ complex.__le__ complex.__eq__ complex.__ne__ complex.__gt__ complex.__ge__ complex.__add__ complex.__radd__ complex.__sub__ complex.__rsub__ complex.__mul__ complex.__rmul__ complex.__truediv__ complex.__rtruediv__ dict.__lt__ dict.__le__ dict.__eq__ dict.__ne__ dict.__gt__ dict.__ge__ dict.__or__ dict.__ror__ dict.__ior__ float.__lt__ float.__le__ float.__eq__ float.__ne__ float.__gt__ float.__ge__ float.__add__ float.__radd__ float.__sub__ float.__rsub__ float.__mul__ float.__rmul__ float.__mod__ float.__rmod__ float.__divmod__ float.__rdivmod__ float.__floordiv__ float.__rfloordiv__ float.__truediv__ float.__rtruediv__ frozenset.__lt__ frozenset.__le__ frozenset.__eq__ frozenset.__ne__ frozenset.__gt__ frozenset.__ge__ frozenset.__sub__ frozenset.__rsub__ frozenset.__and__ frozenset.__rand__ frozenset.__xor__ frozenset.__rxor__ frozenset.__or__ frozenset.__ror__ int.__lt__ int.__le__ int.__eq__ int.__ne__ int.__gt__ int.__ge__ int.__add__ int.__radd__ int.__sub__ int.__rsub__ int.__mul__ int.__rmul__ int.__mod__ int.__rmod__ int.__divmod__ int.__rdivmod__ int.__lshift__ int.__rlshift__ int.__rshift__ int.__rrshift__ int.__and__ int.__rand__ int.__xor__ int.__rxor__ int.__or__ int.__ror__ int.__floordiv__ int.__rfloordiv__ int.__truediv__ int.__rtruediv__ list.__lt__ list.__le__ list.__eq__ list.__ne__ list.__gt__ list.__ge__ list.__add__ list.__mul__ list.__rmul__ list.__iadd__ list.__imul__ list.remove list.count object.__lt__ object.__le__ object.__eq__ object.__ne__ object.__gt__ object.__ge__ range.__lt__ range.__le__ range.__eq__ range.__ne__ range.__gt__ range.__ge__ set.__lt__ set.__le__ set.__eq__ set.__ne__ set.__gt__ set.__ge__ set.__sub__ set.__rsub__ set.__and__ set.__rand__ set.__xor__ set.__rxor__ set.__or__ set.__ror__ set.__isub__ set.__iand__ set.__ixor__ set.__ior__ slice.__lt__ slice.__le__ slice.__eq__ slice.__ne__ slice.__gt__ slice.__ge__ str.__lt__ str.__le__ str.__eq__ str.__ne__ str.__gt__ str.__ge__ str.__mod__ str.__rmod__ str.__add__ str.__mul__ str.__rmul__ tuple.__lt__ tuple.__le__ tuple.__eq__ tuple.__ne__ tuple.__gt__ tuple.__ge__ tuple.__add__ tuple.__mul__ tuple.__rmul__ tuple.count type.__or__ type.__ror__: self, value, /
bool.__repr__ bool.__invert__ memoryview.__repr__ memoryview.__hash__ memoryview.__iter__ memoryview.__len__ memoryview.release memoryview.tolist memoryview.toreadonly memoryview.__enter__ bytearray.__repr__ bytearray.__str__ bytearray.__iter__ bytearray.__len__ bytearray.__alloc__ bytearray.__reduce__ bytearray.__sizeof__ bytearray.capitalize bytearray.clear bytearray.copy bytearray.isalnum bytearray.isalpha bytearray.isascii bytearray.isdigit bytearray.islower bytearray.isspace bytearray.istitle bytearray.isupper bytearray.lower bytearray.reverse bytearray.swapcase bytearray.title bytearray.upper bytes.__repr__ bytes.__hash__ bytes.__str__ bytes.__iter__ bytes.__len__ bytes.__getnewargs__ bytes.__bytes__ bytes.capitalize bytes.isalnum bytes.isalpha bytes.isascii bytes.isdigit bytes.islower bytes.isspace bytes.istitle bytes.isupper bytes.lower bytes.swapcase bytes.title bytes.upper classmethod.__repr__ complex.__repr__ complex.__hash__ complex.__neg__ complex.__pos__ complex.__abs__ complex.__bool__ complex.conjugate complex.__complex__ complex.__getnewargs__ dict.__repr__ dict.__iter__ dict.__len__ dict.__sizeof__ dict.popitem dict.keys dict.items dict.values dict.clear dict.copy dict.__reversed__ enumerate.__iter__ enumerate.__next__ enumerate.__reduce__ filter.__iter__ filter.__next__ filter.__reduce__ float.__repr__ float.__hash__ float.__neg__ float.__pos__ float.__abs__ float.__bool__ float.__int__ float.__float__ float.conjugate float.__trunc__ float.__floor__ float.__ceil__ float.as_integer_ratio float.hex float.is_integer float.__getnewargs__ frozenset.__repr__ frozenset.__hash__ frozenset.__iter__ frozenset.__len__ frozenset.copy frozenset.__reduce__ frozenset.__sizeof__ int.__repr__ int.__hash__ int.__neg__ int.__pos__ int.__abs__ int.__bool__ int.__invert__ int.__int__ int.__float__ int.__index__ int.conjugate int.bit_length int.bit_count int.as_integer_ratio int.__trunc__ int.__floor__ int.__ceil__ int.__getnewargs__ int.__sizeof__ int.is_integer list.__repr__ list.__iter__ list.__len__ list.__reversed__ list.__sizeof__ list.clear list.copy list.reverse map.__iter__ map.__next__ map.__reduce__ object.__repr__ object.__hash__ object.__str__ object.__reduce__ object.__getstate__ object.__sizeof__ object.__dir__ range.__repr__ range.__hash__ range.__iter__ range.__bool__ range.__len__ range.__reversed__ range.__reduce__ reversed.__iter__ reversed.__next__ reversed.__length_hint__ reversed.__reduce__ set.__repr__ set.__iter__ set.__len__ set.clear set.copy set.pop set.__reduce__ set.__sizeof__ slice.__repr__ slice.__hash__ slice.__reduce__ staticmethod.__repr__ str.__repr__ str.__hash__ str.__str__ str.__iter__ str.__len__ str.capitalize str.casefold str.title str.lower str.swapcase str.upper str.isascii str.islower str.isupper str.istitle str.isspace str.isdecimal str.isdigit str.isnumeric str.isalpha str.isalnum str.isidentifier str.isprintable str.__sizeof__ str.__getnewargs__ super.__repr__ tuple.__repr__ tuple.__hash__ tuple.__iter__ tuple.__len__ tuple.__getnewargs__ type.__repr__ type.mro type.__subclasses__ type.__dir__ type.__sizeof__ zip.__iter__ zip.__next__ zip.__reduce__ BaseException.__repr__ BaseException.__str__ BaseException.__reduce__ BaseExceptionGroup.__str__ AttributeError.__str__ AttributeError.__getstate__ AttributeError.__reduce__ ImportError.__str__ ImportError.__reduce__ NameError.__str__ OSError.__str__ OSError.__reduce__ SyntaxError.__str__ KeyError.__str__ UnicodeDecodeError.__str__ UnicodeEncodeError.__str__ UnicodeTranslateError.__str__ EnvironmentError.__str__ EnvironmentError.__reduce__ IOError.__str__ IOError.__reduce__ WindowsError.__str__ WindowsError.__reduce__: self, /
breakpoint: *args, **kws
bytearray.__init__ classmethod.__init__ dict.__init__ property.__init__ list.__init__ object.__init__ set.__init__ staticmethod.__call__ staticmethod.__init__ str.format super.__init__ type.__call__ type.__init__ BaseException.__init__ BaseExceptionGroup.__init__ Exception.__init__ GeneratorExit.__init__ KeyboardInterrupt.__init__ SystemExit.__init__ ArithmeticError.__init__ AssertionError.__init__ AttributeError.__init__ BufferError.__init__ EOFError.__init__ ImportError.__init__ LookupError.__init__ MemoryError.__init__ NameError.__init__ OSError.__init__ ReferenceError.__init__ RuntimeError.__init__ StopAsyncIteration.__init__ StopIteration.__init__ SyntaxError.__init__ SystemError.__init__ TypeError.__init__ ValueError.__init__ Warning.__init__ FloatingPointError.__init__ OverflowError.__init__ ZeroDivisionError.__init__ BytesWarning.__init__ DeprecationWarning.__init__ EncodingWarning.__init__ FutureWarning.__init__ ImportWarning.__init__ PendingDeprecationWarning.__init__ ResourceWarning.__init__ RuntimeWarning.__init__ SyntaxWarning.__init__ UnicodeWarning.__init__ UserWarning.__init__ BlockingIOError.__init__ ChildProcessError.__init__ ConnectionError.__init__ FileExistsError.__init__ FileNotFoundError.__init__ InterruptedError.__init__ IsADirectoryError.__init__ NotADirectoryError.__init__ PermissionError.__init__ ProcessLookupError.__init__ TimeoutError.__init__ IndentationError.__init__ IndexError.__init__ KeyError.__init__ ModuleNotFoundError.__init__ NotImplementedError.__init__ PythonFinalizationError.__init__ RecursionError.__init__ UnboundLocalError.__init__ UnicodeError.__init__ BrokenPipeError.__init__ ConnectionAbortedError.__init__ ConnectionRefusedError.__init__ ConnectionResetError.__init__ TabError.__init__ UnicodeDecodeError.__init__ UnicodeEncodeError.__init__ UnicodeTranslateError.__init__ EnvironmentError.__init__ IOError.__init__ WindowsError.__init__: self, /, *args, **kwargs
bytearray.__reduce_ex__: self, proto=0, /
bytearray.append: self, item, /
bytearray.center bytearray.ljust bytearray.rjust bytes.center bytes.ljust bytes.rjust: self, width, fillchar=b' ', /
bytearray.decode bytes.decode str.encode: self, /, encoding='utf-8', errors='strict'
bytearray.expandtabs bytes.expandtabs str.expandtabs: self, /, tabsize=8
bytearray.extend: self, iterable_of_ints, /
bytearray.fromhex bytes.fromhex float.fromhex: type, string, /
bytearray.insert: self, index, item, /
bytearray.join bytes.join: self, iterable_of_bytes, /
bytearray.lstrip bytearray.rstrip bytearray.strip bytes.lstrip bytes.rstrip bytes.strip: self, bytes=None, /
bytearray.maketrans bytes.maketrans: frm, to, /
bytearray.partition bytearray.rpartition bytes.partition bytes.rpartition str.partition str.rpartition: self, sep, /
bytearray.pop list.pop: self, index=-1, /
bytearray.removeprefix bytes.removeprefix str.removeprefix: self, prefix, /
bytearray.removesuffix bytes.removesuffix str.removesuffix: self, suffix, /
bytearray.replace bytes.replace: self, old, new, count=-1, /
bytearray.rsplit bytearray.split bytes.rsplit bytes.split str.split str.rsplit: self, /, sep=None, maxsplit=-1
bytearray.splitlines bytes.splitlines str.splitlines: self, /, keepends=False
bytearray.translate bytes.translate: self, table, /, delete=b''
bytearray.zfill bytes.zfill str.zfill: self, width, /
chr: i, /
classmethod staticmethod sys.setprofile sys._setprofileallthreads sys.settrace sys._settraceallthreads: function, /
classmethod.__get__ property.__get__ staticmethod.__get__ super.__get__: self, instance, owner=None, /
cmath.acos cmath.acosh cmath.asin cmath.asinh cmath.atan cmath.atanh cmath.cos cmath.cosh cmath.exp cmath.isfinite cmath.isinf cmath.isnan cmath.log10 cmath.phase cmath.polar cmath.sin cmath.sinh cmath.sqrt cmath.tan cmath.tanh: z, /
cmath.rect: r, phi, /
compile: source, filename, mode, flags=0, dont_inherit=False, optimize=-1, *, _feature_version=-1
complex: real=0, imag=0
complex.__format__ float.__format__ int.__format__ object.__format__ str.__format__: self, format_spec, /
complex.__pow__ complex.__rpow__ float.__pow__ float.__rpow__ int.__pow__ int.__rpow__: self, value, mod=None, /
delattr hasattr: obj, name, /
dict.__class_getitem__ enumerate.__class_getitem__ frozenset.__class_getitem__ list.__class_getitem__ object.__subclasshook__ set.__class_getitem__ tuple.__class_getitem__ BaseExceptionGroup.__class_getitem__: type, object, /
dict.fromkeys: type, iterable, value=None, /
dict.get dict.setdefault: self, key, default=None, /
divmod math.copysign math.fmod math.pow math.remainder: x, y, /
enumerate: iterable, start=0
eval: source, /, globals=None, locals=None
exec: source, /, globals=None, locals=None, *, closure=None
filter itertools.filterfalse itertools.starmap: function, iterable, /
float: x=0, /
float.__getformat__: type, typestr, /
float.__round__: self, ndigits=None, /
format: value, format_spec='', /
frozenset list set tuple: iterable=(), /
frozenset.__contains__ property.getter property.setter property.deleter list.append range.count range.index reversed.__setstate__ set.__contains__ set.add set.discard set.remove slice.indices zip.__setstate__ BaseException.__setstate__ BaseException.with_traceback BaseException.add_note BaseExceptionGroup.derive BaseExceptionGroup.split BaseExceptionGroup.subgroup: self, object, /
frozenset.difference frozenset.intersection frozenset.union set.difference set.difference_update set.intersection set.intersection_update set.union set.update: self, /, *others
frozenset.isdisjoint frozenset.issubset frozenset.issuperset frozenset.symmetric_difference set.isdisjoint set.issubset set.issuperset set.symmetric_difference set.symmetric_difference_update: self, other, /
functools._CacheInfo: hits, misses, maxsize, currsize
functools.cmp_to_key: mycmp
functools.partial functools.partialmethod: func, /, *args, **keywords
functools.singledispatchmethod functools.cached_property: func
gc.collect: generation=2
gc.get_objects: generation=None
gc.get_referrers gc.get_referents: *objs
gc.set_debug: flags, /
globals locals object sys._clear_internal_caches sys._clear_type_cache sys._current_frames sys._current_exceptions sys.exception sys.exc_info sys.getdefaultencoding sys.getallocatedblocks sys.getfilesystemencoding sys.getfilesystemencodeerrors sys.getrecursionlimit sys.getwindowsversion sys._enablelegacywindowsfsencoding sys.is_finalizing sys.getswitchinterval sys.getprofile sys.gettrace sys._debugmallocstats sys.get_coroutine_origin_tracking_depth sys.get_asyncgen_hooks sys.deactivate_stack_trampoline sys.is_stack_trampoline_active sys.get_int_max_str_digits sys._baserepl sys._get_cpu_count_config sys._is_gil_enabled time.time time.time_ns time.monotonic time.monotonic_ns time.process_time time.process_time_ns time.thread_time time.thread_time_ns time.perf_counter time.perf_counter_ns gc.enable gc.disable gc.isenabled gc.get_debug gc.get_count gc.get_threshold gc.get_stats gc.freeze gc.unfreeze gc.get_freeze_count atexit._clear atexit._run_exitfuncs atexit._ncallbacks os.getcwd os.getcwdb os.listdrives os.listvolumes os.times os.getpid os.getppid os.getlogin os.pipe os.abort os.cpu_count os.process_cpu_count _abc.get_cache_token: 
input: prompt='', /
int.from_bytes: type, /, bytes, byteorder='big', *, signed=False
int.to_bytes: self, /, length=1, byteorder='big', *, signed=False
isinstance: obj, class_or_tuple, /
issubclass: cls, class_or_tuple, /
itertools.accumulate: iterable, func=None, *, initial=None
itertools.batched: iterable, n, *, strict=False
itertools.chain: *iterables
itertools.combinations itertools.combinations_with_replacement: iterable, r
itertools.compress: data, selectors
itertools.count: start=0, step=1
itertools.dropwhile itertools.takewhile: predicate, iterable, /
itertools.groupby: iterable, key=None
itertools.permutations: iterable, r=None
itertools.product: *iterables, repeat=1
itertools.tee: iterable, n=2, /
itertools.zip_longest: *iterables, fillvalue=None
list.__getitem__: self, index, /
list.extend str.join: self, iterable, /
list.index tuple.index: self, value, start=0, stop=9223372036854775807, /
list.insert: self, index, object, /
list.sort: self, /, *, key=None, reverse=False
map: function, iterable, /, *iterables
marshal.dump: value, file, version=4, /, *, allow_code=True
marshal.dumps: value, version=4, /, *, allow_code=True
marshal.load: file, /, *, allow_code=True
marshal.loads: bytes, /, *, allow_code=True
math.atan2: y, x, /
math.comb: n, k, /
math.dist math.sumprod: p, q, /
math.factorial math.isqrt: n, /
math.fma: x, y, z, /
math.fsum: seq, /
math.gcd math.lcm: *integers
math.isclose cmath.isclose: a, b, *, rel_tol=1e-09, abs_tol=0.0
math.ldexp: x, i, /
math.nextafter: x, y, /, *, steps=None
math.perm: n, k=None, /
math.prod: iterable, /, *, start=1
memoryview: object
memoryview.__buffer__ bytearray.__buffer__ bytes.__buffer__: self, flags, /
memoryview.__exit__: self, /, *exc_info
memoryview.__getattribute__ bytearray.__getattribute__ bytes.__getattribute__ complex.__getattribute__ dict.__getattribute__ enumerate.__getattribute__ filter.__getattribute__ property.__getattribute__ int.__getattribute__ list.__getattribute__ map.__getattribute__ object.__getattribute__ object.__delattr__ range.__getattribute__ reversed.__getattribute__ set.__getattribute__ slice.__getattribute__ super.__getattribute__ tuple.__getattribute__ type.__getattribute__ type.__delattr__ zip.__getattribute__ BaseException.__getattribute__: self, name, /
memoryview.__getitem__ memoryview.__delitem__ bytearray.__getitem__ bytearray.__delitem__ bytearray.__contains__ bytes.__getitem__ bytes.__contains__ dict.__getitem__ dict.__delitem__ dict.__contains__ list.__delitem__ list.__contains__ range.__getitem__ range.__contains__ str.__getitem__ str.__contains__ tuple.__getitem__ tuple.__contains__: self, key, /
memoryview.__release_buffer__ bytearray.__release_buffer__: self, buffer, /
memoryview.__setitem__ bytearray.__setitem__ dict.__setitem__ list.__setitem__: self, key, value, /
memoryview._from_flags: type, /, object, flags
memoryview.tobytes: self, /, order='C'
object.__init_subclass__: type, /
object.__reduce_ex__: self, protocol, /
object.__setattr__ type.__setattr__: self, name, value, /
open: file, mode='r', buffering=-1, encoding=None, errors=None, newline=None, closefd=True, opener=None
operator.call: obj, /, *args, **kwargs
operator.contains operator.indexOf operator.countOf operator.is_ operator.is_not operator.add operator.sub operator.mul operator.matmul operator.floordiv operator.truediv operator.mod operator.lshift operator.rshift operator.and_ operator.xor operator.or_ operator.iadd operator.isub operator.imul operator.imatmul operator.ifloordiv operator.itruediv operator.imod operator.ilshift operator.irshift operator.iand operator.ixor operator.ior operator.concat operator.iconcat operator.getitem operator.delitem operator.pow operator.ipow operator.eq operator.ne operator.lt operator.le operator.gt operator.ge operator._compare_digest: a, b, /
operator.length_hint: obj, default=0, /
operator.setitem: a, b, c, /
operator.truth operator.index operator.neg operator.pos operator.abs operator.inv operator.invert operator.not_: a, /
ord: c, /
os.access: path, mode, *, dir_fd=None, effective_ids=False, follow_symlinks=True
os.chdir os.fspath: path
os.close os.device_encoding os.fstat os.fsync: fd
os.closerange: fd_low, fd_high, /
os.dup os.isatty os.get_inheritable os.get_blocking: fd, /
os.dup2: fd, fd2, inheritable=True
os.execv: path, argv, /
os.execve: path, argv, env
os.fchmod: fd, mode
os.get_handle_inheritable: handle, /
os.kill: pid, signal, /
os.lchmod: path, mode
os.link: src, dst, *, src_dir_fd=None, dst_dir_fd=None, follow_symlinks=True
os.listdir os.scandir: path=None
os.listmounts: volume
os.lseek: fd, position, whence, /
os.lstat os.readlink os.rmdir os.unlink os.remove: path, *, dir_fd=None
os.mkdir: path, mode=511, *, dir_fd=None
os.open: path, flags, mode=511, *, dir_fd=None
os.putenv: name, value, /
os.read os.ftruncate: fd, length, /
os.rename os.replace: src, dst, *, src_dir_fd=None, dst_dir_fd=None
os.set_blocking: fd, blocking, /
os.set_handle_inheritable: handle, inheritable, /
os.set_inheritable: fd, inheritable, /
os.spawnv: mode, path, argv, /
os.spawnve: mode, path, argv, env, /
os.stat: path, *, dir_fd=None, follow_symlinks=True
os.strerror: code, /
os.symlink: src, dst, target_is_directory=False, *, dir_fd=None
os.system: command
os.truncate: path, length
os.umask: mask, /
os.unsetenv: name, /
os.urandom: size, /
os.waitpid: pid, options, /
os.waitstatus_to_exitcode os._exit: status
os.write: fd, data, /
pow: base, exp, mod=None
print: *args, sep=' ', end='\n', file=None, flush=False
property: fget=None, fset=None, fdel=None, doc=None
property.__delete__ type.__instancecheck__: self, instance, /
property.__set__: self, instance, value, /
property.__set_name__: self, owner, name, /
reversed: sequence, /
round: number, ndigits=None
setattr: obj, name, value, /
sorted: iterable, /, *, key=None, reverse=False
str.center str.ljust str.rjust: self, width, fillchar=' ', /
str.format_map: self, mapping, /
str.lstrip str.rstrip str.strip: self, chars=None, /
str.replace: self, old, new, /, count=-1
str.translate: self, table, /
sum: iterable, /, start=0
sys._getframe: depth=0, /
sys._getframemodulename: depth=0
sys.activate_stack_trampoline: backend, /
sys.addaudithook: hook
sys.audit: event, /, *args
sys.breakpointhook: *args, **kwargs
sys.call_tracing: func, args, /
sys.displayhook sys.getrefcount time.sleep time.mktime: object, /
sys.excepthook: exctype, value, traceback, /
sys.exit: status=None, /
sys.getunicodeinternedsize: *, _only_immortal=False
sys.intern sys._is_interned: string, /
sys.set_coroutine_origin_tracking_depth: depth
sys.set_int_max_str_digits: maxdigits
sys.setrecursionlimit: limit, /
sys.setswitchinterval: interval, /
sys.unraisablehook: unraisable, /
type.__prepare__: cls, name, bases, /, **kwds
type.__subclasscheck__: self, subclass, /
zip: *iterables, strict=False
'''


def find(name):
    for line in TEXT.splitlines():
        names, _, params = line.partition(": ")
        if name in names.split():
            return params

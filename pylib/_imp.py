"""What importlib and pydoc ask of the interpreter; there are no modules to import from files here."""
import sys

check_hash_based_pycs = "default"
pyc_magic_number_token = 168627187


def extension_suffixes(): return [".cp313-win_amd64.pyd", ".pyd"] if sys.platform == "win32" else [".so"]
def acquire_lock(): pass
def release_lock(): pass
def lock_held(): return False
def is_builtin(name): return 0
def is_frozen(name): return False
def is_frozen_package(name): return False
def find_frozen(name, *, withdata=False): return None
def _fix_co_filename(code, path): pass
def source_hash(key, source): raise NotImplementedError("Viper: _imp.source_hash is not supported")
def create_dynamic(spec, file=None): raise ImportError("Viper: a compiled program cannot load extension modules")
create_builtin = get_frozen_object = init_frozen = exec_dynamic = exec_builtin = create_dynamic

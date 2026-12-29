"""What importlib and pydoc ask of the interpreter; there are no modules to import from files here."""
import sys

check_hash_based_pycs = "default"
pyc_magic_number_token = 168627699


def extension_suffixes(): return [".cp313-win_amd64.pyd", ".pyd"] if sys.platform == "win32" else [".so"]
def acquire_lock(): pass
def release_lock(): pass
def lock_held(): return False
def is_builtin(name): return 0
def is_frozen(name): return False
def is_frozen_package(name): return False
def find_frozen(name, *, withdata=False): return None
def _fix_co_filename(code, path): pass


def source_hash(key, source):
    """SipHash-1-3 with the key (key, 0)."""
    m, data = 0xffffffffffffffff, bytes(source)
    a, b, c, d = key ^ 0x736f6d6570736575, 0x646f72616e646f6d, key ^ 0x6c7967656e657261, 0x7465646279746573

    def turn(a, b, c, d):
        a = a + b & m
        c = c + d & m
        b = (b << 13 | b >> 51) & m ^ a
        d = (d << 16 | d >> 48) & m ^ c
        a = (a << 32 | a >> 32) & m
        c = c + b & m
        a = a + d & m
        b = (b << 17 | b >> 47) & m ^ c
        d = (d << 21 | d >> 43) & m ^ a
        return a, b, (c << 32 | c >> 32) & m, d
    n = len(data)
    data += bytes(7 - n % 8) + bytes([n & 255])
    for i in range(0, len(data), 8):
        w = int.from_bytes(data[i:i + 8], "little")
        d ^= w
        a, b, c, d = turn(a, b, c, d)
        a ^= w
    c ^= 255
    for _ in range(3):
        a, b, c, d = turn(a, b, c, d)
    return (a ^ b ^ c ^ d).to_bytes(8, "little")


def create_dynamic(spec, file=None): raise ImportError("Viper: a compiled program cannot load extension modules")
create_builtin = get_frozen_object = init_frozen = exec_dynamic = exec_builtin = create_dynamic

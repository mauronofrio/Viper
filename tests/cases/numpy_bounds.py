# Arrays never reach outside their memory, whatever the shapes, masks and buffers they are given.
import io
import numpy as np


def show(name, f, *a, **k):
    try: r = f(*a, **k)
    except Exception as e: print(name, "->", type(e).__name__); return
    print(name, "->", repr(r).replace("\n", ""))


a, z = np.arange(16), np.zeros(0)
show("reshape", lambda: a.reshape(2**62 + 4, 4).shape); show("reshape", lambda: z.reshape(2**32, 2**32).shape); show("reshape", lambda: a.reshape(-1, 2**62, 4).shape); show("reshape", lambda: z.reshape(0, 5).shape); show("reshape", lambda: a.reshape(-1, 0)); show("reshape", lambda: a.reshape(-2, 8).shape)
def setshape(x, s): x.shape = s; return x.shape
show("shape=", setshape, np.arange(4), (2**62 + 1, 4)); show("shape=", setshape, np.arange(4), (2, 2)); show("shape=", setshape, np.arange(4), (3,))
def npy(descr, shape, data):
    h = f"{{'descr': {descr!r}, 'fortran_order': False, 'shape': {shape}, }}".encode(); h += b" " * (63 - (10 + len(h)) % 64) + b"\n"
    return np.load(io.BytesIO(b"\x93NUMPY\x01\x00" + len(h).to_bytes(2, "little") + h + data))
show("npy", npy, "<i8", (2**62 + 2, 4), bytes(128)); show("npy", npy, "|O", (2,), b"A" * 64); show("npy", npy, "<i8", (2, 2), bytes(32)); show("npy", npy, "<i8", (5,), bytes(32)); show("npy", npy, "<i8", (2,), bytes(32)); show("npy", npy, "<i8", (-1, 2), bytes(32))
show("frombuffer", np.frombuffer, b"A" * 32, object); show("frombuffer", np.frombuffer, b"12345678" * 2, np.int64, -1, -8); show("frombuffer", np.frombuffer, b"", np.int64); show("frombuffer", np.frombuffer, b"1234", "S0"); show("frombuffer", np.frombuffer, b"1234", "S2"); show("frombuffer", np.frombuffer, b"12345678", np.int32, 1, 4); show("frombuffer", np.frombuffer, b"12345678", np.int32, 1, 40)
show("view", lambda: np.array([1, 2, 3, 4]).view(object)); show("view", lambda: np.array([None, 1]).view(np.int64)); show("view", lambda: np.array([1, 2], np.int64).view(np.int32)); show("view", lambda: np.arange(6, dtype=np.int32)[::2].view(np.int64))
show("ndarray", lambda: np.ndarray((1000000,), np.int64, bytearray(8))); show("ndarray", lambda: np.ndarray((3,), np.int64, bytearray(24), 0, (800000,))); show("ndarray", lambda: np.ndarray((3,), np.int64, bytearray(24), 0, (-8,))); show("ndarray", lambda: np.ndarray((3,), np.int64, bytes(range(24)), 0, (8,))); show("ndarray", lambda: np.ndarray((2, 2), np.uint8, bytearray(b"abcdef"), 1)); show("ndarray", lambda: np.ndarray((2,), np.uint8, bytearray(b"abcdef"), 10))
show("huge", lambda: np.zeros(2**57, "U1024")); show("huge", lambda: np.empty((2**56,), "S4096")); show("huge", lambda: np.zeros((2**40, 2**40))); show("huge", lambda: np.empty((2**33, 2**33), np.int8)); show("dims", lambda: np.zeros((1,) * 65)); show("dims", lambda: np.zeros((1,) * 64).ndim); show("dims", lambda: np.zeros(1).reshape((1,) * 65)); show("neg", lambda: np.zeros((-1,)))

one, m23 = np.ones(3), np.array([[True, False, True], [True, True, True]])
out = np.zeros((2, 3))
show("where", lambda: np.sqrt(one, out=out, where=m23)); show("where", lambda: np.sqrt(one, out=out.copy(), where=np.ones(2, bool))); show("where", lambda: np.sqrt(one, where=m23).shape); show("where", lambda: np.sqrt(one, where=np.ones(2, bool)).shape); show("where", lambda: np.add(one, 1, where=m23).shape); show("where", lambda: np.add(one, 1, where=np.ones((1,) * 40 + (3,), bool)).ndim)
show("where", lambda: np.add(np.ones(300000), 1, where=np.ones(2, bool)).shape); show("where", lambda: np.add(one, 1, out=np.zeros(3), where=m23)); show("where", lambda: np.add(one, 1, out=np.zeros(3), where=np.array([1, 0, 1], bool))); show("where", lambda: np.add(one, 1, out=np.zeros(3), where=False)); show("where", lambda: np.add(one, one, out=np.zeros((2, 3)), where=np.array([[True], [False]])))
show("reduce", lambda: np.add.reduce(np.ones(300000), where=np.ones(2, bool))); show("reduce", lambda: np.sum(np.ones((2, 3)), where=m23)); show("reduce", lambda: np.sum(np.ones((2, 3)), axis=0, where=[True, False, True])); show("reduce", lambda: np.max(np.arange(3), where=[True, True, False], initial=-1))

me = []; me.append(me); show("self", lambda: np.array(me)); deep = 1
for _ in range(100): deep = [deep]
show("deep", lambda: np.array(deep)); print(np.array(["ab", "c"]).byteswap().byteswap().tolist(), np.array(["ab"]).byteswap().tobytes(), np.array([b"ab"]).byteswap().tobytes(), np.array([1, 256], np.int16).byteswap())
show("strided", lambda: np.lib.stride_tricks.as_strided(np.arange(6), (3, 2), (16, 8))); show("windows", lambda: np.lib.stride_tricks.sliding_window_view(np.arange(5), 3))

# precision
x = np.array([1e5, 1e10, 1e22, 1.5e300, -7.25e15, 0.5, 3.0]); print(np.sin(x).tolist(), np.cos(x).tolist(), np.tan(x).tolist())
big = np.array([2**62, 2**62, 2**62]); print(np.nanmean(big), np.mean(big), np.nanmean([1.0, np.nan, 4.0]), np.nanmean(np.array([200, 200], np.uint8)), np.nanmean([[1, np.nan], [3, 4]], axis=0), np.nanvar([2**62, 0]), np.nanmean([True, False]), np.nanmean(np.array([1, 2], np.float32)).dtype)

#!/usr/bin/env python3
"""What Viper's numpy does not support must be an error, never a wrong result."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CALLS = """np.zeros(2, complex)
np.zeros(2, "c16")
np.array([1, 2], dtype=np.complexfloating)
np.zeros(2, "datetime64[D]")
np.zeros(2, [("a", "i4")])
np.zeros(2, ">i4")
np.datetime64("2020-01-01")
np.fft.fft([1, 2])
np.ma.array([1])
np.linalg.eig(np.array([[0.0, 1], [-1, 0]]))
np.sort([2, 1], order="x")
np.genfromtxt(["a,b", "1,2"], delimiter=",", names=True)
np.quantile([1, 2, 3], 0.5, weights=[1, 1, 5])
np.nansum([1, 2], where=[True, False])
np.pad([1, 2, 3], 2, "mean", stat_length=1)
np.pad([1, 2, 3], 2, "linear_ramp")
np.nditer(np.arange(3), flags=["multi_index"])
np.add([1.5], [2], casting="no")
np.random.default_rng(0).permuted([1, 2])""".splitlines()


class Gaps(unittest.TestCase):
    def test_unsupported_requests_raise(self):
        src = "import numpy as np\n" + "".join(f"try: print('RESULT', {i}, {c})\nexcept Exception as e: print('error', {i}, type(e).__name__)\n" for i, c in enumerate(CALLS))
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            py, exe = Path(tmp) / "gaps.py", Path(tmp) / "gaps.exe"
            py.write_text(src, encoding="utf-8")
            subprocess.run([sys.executable, ROOT / "viper.py", py, "-o", exe], check=True, capture_output=True)
            out = subprocess.run([exe], capture_output=True, text=True).stdout.splitlines()
        self.assertEqual([CALLS[int(x.split()[1])] for x in out if x.startswith("RESULT")], [])
        self.assertEqual(sum(x.startswith("error") for x in out), len(CALLS))

    def test_a_list_that_changes_while_it_is_read(self):       # numpy itself crashes here
        src = """import numpy as np
l = []
class Grow:
    def __float__(self): l.extend([1.0] * 200000); return 1.0
class Clear:
    def __float__(self): l.clear(); return 1.0
for c in (Grow, Clear):
    l[:] = [c(), 2.0, 3.0]
    try: print(np.array(l, dtype=float).shape)
    except RuntimeError as e: print("RuntimeError")
"""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            py, exe = Path(tmp) / "grow.py", Path(tmp) / "grow.exe"
            py.write_text(src, encoding="utf-8")
            subprocess.run([sys.executable, ROOT / "viper.py", py, "-o", exe], check=True, capture_output=True)
            r = subprocess.run([exe], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.split()), (0, ["RuntimeError"] * 2))


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
"""cryptography, whose compiled half Viper has its own version of: the same output as with Python.
The package is the one Python finds, or the one in the folder VIPER_TEST_SITE; without a recent one there is nothing to test."""
import importlib.metadata
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from compiler import CRYPTOGRAPHY  # noqa: E402

SITE = os.environ.get("VIPER_TEST_SITE")


def version():
    try:
        d = next(iter(importlib.metadata.distributions(name="cryptography", path=[SITE])), None) if SITE else importlib.metadata.distribution("cryptography")
        return int(d.version.split(".")[0]) if d else 0
    except importlib.metadata.PackageNotFoundError:
        return 0


@unittest.skipUnless(version() >= CRYPTOGRAPHY, f"needs cryptography {CRYPTOGRAPHY} or later")
class Cryptography(unittest.TestCase):
    def test_same_output_as_python(self):
        program = ROOT / "tests" / "crypto_program.py"
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "program.exe"
            r = subprocess.run([sys.executable, ROOT / "viper.py", program, *(["-I", SITE] if SITE else []), "-o", exe], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[-3000:])
            env = dict(os.environ, PYTHONUTF8="1", **({"PYTHONPATH": SITE} if SITE else {}))
            want, got = (subprocess.run(c, capture_output=True, text=True, encoding="utf-8", env=env) for c in ([sys.executable, program], [exe]))
        self.assertEqual(want.returncode, 0, want.stderr[-3000:])
        self.maxDiff = 6000
        self.assertEqual(got.stdout.splitlines(), want.stdout.splitlines(), got.stderr[-3000:])
        self.assertEqual(got.returncode, 0)


if __name__ == "__main__":
    unittest.main()

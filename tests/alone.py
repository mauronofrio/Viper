"""python -S tests/alone.py ...: viper.py as if Python had no packages installed, whatever there is on this machine."""
import sys
import sysconfig
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
real = sysconfig.get_path
sysconfig.get_path = lambda name, *a, **k: str(ROOT / "no packages") if name in ("purelib", "platlib") else real(name, *a, **k)
sys.path[0], sys.argv[0] = str(ROOT), "viper.py"
import viper

if __name__ == "__main__":
    sys.exit(viper.main())

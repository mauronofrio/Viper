"""How a compiled program starts as one of the processes of multiprocessing, instead of running from the top.
Its command line is `program --multiprocessing-WHAT name=value...`; CPython would run `python -c "from multiprocessing... import main; main(...)"`."""
import sys


def start():
    what = sys.argv[1]
    if what == "--multiprocessing-fork":
        from multiprocessing.spawn import freeze_support
        freeze_support()
    if sys.platform != "win32" and what == "--multiprocessing-tracker":
        from multiprocessing.resource_tracker import main
        main(int(sys.argv[2]))
        sys.exit()

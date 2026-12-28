import sys

import _win

if sys.platform != "win32":
    raise ModuleNotFoundError("No module named 'winsound'", name="winsound")

SND_ASYNC, SND_NODEFAULT, SND_MEMORY, SND_LOOP, SND_NOSTOP, SND_PURGE = 1, 2, 4, 8, 16, 64
SND_APPLICATION, SND_NOWAIT, SND_ALIAS, SND_FILENAME = 128, 8192, 65536, 131072
MB_OK, MB_ICONHAND, MB_ICONQUESTION, MB_ICONEXCLAMATION, MB_ICONASTERISK = 0, 16, 32, 48, 64
MB_ICONERROR = MB_ICONSTOP = MB_ICONHAND
MB_ICONWARNING, MB_ICONINFORMATION = MB_ICONEXCLAMATION, MB_ICONASTERISK


def PlaySound(sound, flags):
    if flags & SND_MEMORY and flags & SND_ASYNC:
        raise RuntimeError("Cannot play asynchronously from memory")
    if not _win.play(sound, flags):
        raise RuntimeError("Failed to play sound")


def Beep(frequency, duration):
    if not 37 <= frequency <= 32767:
        raise ValueError("frequency must be in 37 thru 32767")
    if not _win.beep(frequency, duration):
        raise RuntimeError("Failed to beep")


def MessageBeep(type=MB_OK):
    if not _win.message_beep(type):
        raise RuntimeError("MessageBeep failed")

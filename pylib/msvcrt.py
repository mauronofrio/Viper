import _proc
_host_constants_ = None
from _proc import get_osfhandle, kbhit, locking, open_osfhandle, setmode

LK_UNLCK, LK_LOCK, LK_NBLCK, LK_RLCK, LK_NBRLCK = 0, 1, 2, 3, 4


def ungetwch(c): _proc.ungetch(ord(c))
def ungetch(c): _proc.ungetch(c[0])
def heapmin(): pass
def SetErrorMode(mode, /): return _proc.error_mode(mode)
def GetErrorMode(): return _proc.error_mode(None)


def getwch(): return chr(_proc.getch(False))
def getwche(): return chr(_proc.getch(True))
def getch(): return bytes([_proc.getch(False) & 255])
def getche(): return bytes([_proc.getch(True) & 255])
def putwch(c): _proc.putch(c)
def putch(c): _proc.putch(c.decode("latin1"))

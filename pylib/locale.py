LC_ALL, LC_CTYPE, LC_NUMERIC, LC_TIME = 0, 2, 4, 5
class Error(Exception): pass
def setlocale(cat, loc=None): return "C"
def getlocale(cat=2): return ("en_US", "UTF-8")
def getpreferredencoding(do_setlocale=True): return "utf-8"
def getencoding(): return "utf-8"
def localeconv(): return {"decimal_point": ".", "thousands_sep": "", "grouping": []}

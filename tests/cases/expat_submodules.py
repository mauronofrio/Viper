import xml.parsers.expat.errors as E, xml.parsers.expat.model as M
from xml.parsers.expat.errors import XML_ERROR_SYNTAX, codes
import xml.parsers.expat.errors
print(E.__name__, M.__name__, codes[XML_ERROR_SYNTAX], xml.parsers.expat.errors is E, M.XML_CTYPE_SEQ)
import codeop
for s in ("a = \\", "a = \\\n", "a = 1\\\n", "x = [\\", "\\", "if 1: \\"):
    try: print(repr(s), codeop.compile_command(s) is None)
    except SyntaxError as e: print(repr(s), e.msg)
a, b = compile("1+2", "f", "eval"), compile("1+2", "f", "eval"); print(a == b, hash(a) == hash(b), a == compile("1+3", "f", "eval"), a != b, a == 1)

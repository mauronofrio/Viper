# a class named like its module but for the case: Token.py must not be found on Windows and macOS
from modpkg.token import Token
from modpkg import token
import modpkg.token as t
print(Token.kind, token.where, t.Token is Token)
try:
    import modpkg.Token
except ImportError as e: print(type(e).__name__)

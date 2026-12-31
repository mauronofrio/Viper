"""__import__ of a package by a name made at run time, that also asks for a module in it."""
import tongues


def texts(language="eng"):
    try:
        found = __import__(f"tongues.{language}", globals(), locals(), ["texts"])
    except ImportError as e:
        return repr(e)
    return found.__name__, found.texts.HELLO


print(texts(), texts("ita"), tongues.__doc__)
from tongues.eng import texts as copyright, texts as license      # site adds these names to the builtin ones
credits = f"{copyright.HELLO} {license.HELLO}"
print(credits)

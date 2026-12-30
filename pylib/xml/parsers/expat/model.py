"""The module that pyexpat makes, for those who import it by name."""
import sys
import pyexpat

globals().update(vars(pyexpat.model))
sys.modules["xml.parsers.expat.model"] = pyexpat.model

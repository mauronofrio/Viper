"""A module that is an object: `import name` gives what sys.modules holds."""
import sys, types


class Tool(types.ModuleType):
    def __getattr__(self, name): return "made " + name
    def __call__(self): return "called"


sys.modules[__name__] = Tool(__name__)

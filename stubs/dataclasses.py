CPP_INCLUDE = []
CPP_NAMESPACE = ""
CPP_PREAMBLE = ""

def dataclass(cls=None, *, init=True, repr=True, eq=True, order=False,
              unsafe_hash=False, frozen=False): ...
def field(*, default=None, default_factory=None, repr=True,
          hash=None, init=True, compare=True, metadata=None): ...

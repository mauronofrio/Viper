"""What `opcode` and `dis` ask of the interpreter. A compiled program has no bytecode of its own: these are the tables of the Python that compiled it."""
_host_constants_ = None


def has_arg(op): return op in _HAS["arg"]
def has_const(op): return op in _HAS["const"]
def has_name(op): return op in _HAS["name"]
def has_jump(op): return op in _HAS["jump"]
def has_free(op): return op in _HAS["free"]
def has_local(op): return op in _HAS["local"]
def has_exc(op): return op in _HAS["exc"]
def get_intrinsic1_descs(): return _ONE
def get_intrinsic2_descs(): return _TWO
def get_nb_ops(): return _NB
def get_specialization_stats(): return None
def _no(*a, **k): raise NotImplementedError("there is no bytecode in a compiled program")


stack_effect = get_executor = _no

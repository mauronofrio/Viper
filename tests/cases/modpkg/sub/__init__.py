from ..core import state
def touch(): state["n"] += 1; return state["n"]

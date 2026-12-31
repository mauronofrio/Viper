"""Finds which definitions a schema uses, and how many times."""


class MissingDefinitionError(LookupError):
    __module__ = "pydantic_core._pydantic_core._schema_gather"

    def __init__(self, schema_reference, /):
        LookupError.__init__(self, schema_reference)
        self._reference = schema_reference

    @property
    def schema_reference(self):
        return self._reference


_ITEMS = {"list", "deque", "set", "frozenset", "generator"}
_MAPS = {"dict", "frozendict", "ordered-dict", "counter"}


def _children(s, kind):
    out = []

    def one(key):
        if key in s:
            out.append(s[key])

    def many(key):
        if key in s:
            out.extend(s[key])

    def arguments():
        for p in list(s["arguments_schema"]):
            out.append(p["schema"])
    if kind == "definitions":
        out.append(s["schema"])
        out.extend(s["definitions"])
    elif kind in _ITEMS:
        one("items_schema")
    elif kind == "tuple":
        many("items_schema")
    elif kind in _MAPS:
        one("keys_schema")
        one("values_schema")
    elif kind == "union":
        for c in list(s["choices"]):
            out.append(c[0] if isinstance(c, tuple) else c)
    elif kind == "tagged-union":
        out.extend(s["choices"].values())
    elif kind == "chain":
        out.extend(s["steps"])
    elif kind == "lax-or-strict":
        out += (s["lax_schema"], s["strict_schema"])
    elif kind == "json-or-python":
        out += (s["json_schema"], s["python_schema"])
    elif kind == "model-fields" or kind == "typed-dict":
        one("extras_schema")
        many("computed_fields")
        out.extend(s["fields"].values())
    elif kind == "dataclass-args":
        many("computed_fields")
        out.extend(s["fields"])
    elif kind == "named-tuple":
        out.extend(s["fields"])
    elif kind == "arguments":
        arguments()
        one("var_args_schema")
        one("var_kwargs_schema")
    elif kind == "arguments-v3":
        arguments()
    elif kind == "call":
        out.append(s["arguments_schema"])
        one("return_schema")
    elif kind == "computed-field":
        out.append(s["return_schema"])
    elif kind == "function-before":
        one("schema")
        one("json_schema_input_schema")
    elif kind == "function-plain":
        one("return_schema")
        one("json_schema_input_schema")
    elif kind == "function-wrap":
        one("return_schema")
        one("schema")
        one("json_schema_input_schema")
    else:
        one("schema")
    one("serialization")
    return out


def gather_schemas_for_cleaning(schema, definitions):
    """({reference: its only definition-ref schema, or None if used more than once}, schemas with a discriminator to apply)."""
    collected = {}
    deferred = []
    spans = {}                  # id of a schema: [first, end] of the references met inside
    met = []
    steps = [(schema, None, False)]
    while steps:
        s, span, meta = steps.pop()
        if span is not None:                        # everything inside has been seen
            if meta:
                m = s.get("metadata")
                if m is not None and "pydantic_internal_union_discriminator" in m:
                    deferred.append(s)
            span[1] = len(met)
            continue
        span = spans.get(id(s))
        if span is not None:
            for r in met[span[0]:span[1]]:
                collected[r] = None
            continue
        span = spans[id(s)] = [len(met), None]
        if not isinstance(s, dict):
            raise TypeError(f"'{type(s).__name__}' object is not an instance of 'dict'")
        kind = s["type"]
        if not isinstance(kind, str):
            raise TypeError(f"'{type(kind).__name__}' object is not an instance of 'str'")
        meta = True
        if kind == "definition-ref":
            ref = s["schema_ref"]
            met.append(ref)
            if ref in collected:
                collected[ref] = None
                inside = ()
                meta = False
            else:
                d = definitions.get(ref)
                if d is None:
                    raise MissingDefinitionError(ref)
                collected[ref] = s
                inside = [d]
                if "serialization" in s:
                    inside.append(s["serialization"])
        else:
            inside = _children(s, kind)
        steps.append((s, span, meta))
        for x in reversed(inside):
            steps.append((x, None, False))
    return collected, deferred

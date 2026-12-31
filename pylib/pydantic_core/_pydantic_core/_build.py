"""What validators and serializers share when they are built: options, definitions."""
import sys

from ._errors import SchemaError

RECURSION_LIMIT = 99 if sys.platform == "win32" else 255


def option(schema, config, key, config_key=None):
    v = schema.get(key)
    if v is None and config:
        v = config.get(config_key or key)
    return v


def is_strict(schema, config):
    return bool(option(schema, config, "strict"))


def need(schema, key):
    try:
        return schema[key]
    except KeyError:
        raise KeyError(key) from None


class Slot:
    """A definition: the thing built, there once its schema has been read."""
    __slots__ = ("ref", "value", "name", "busy")

    def __init__(self, ref):
        self.ref = ref
        self.value = None
        self.name = None
        self.busy = False

    def get_name(self):
        if self.name is not None:
            return self.name
        if self.value is None or self.busy:
            return "..."
        self.busy = True
        try:
            self.name = self.value.get_name()
        finally:
            self.busy = False
        return self.name


class Definitions:
    __slots__ = ("slots", "prebuilt")

    def __init__(self, prebuilt):
        self.slots = {}
        self.prebuilt = prebuilt

    def get(self, ref):
        s = self.slots.get(ref)
        if s is None:
            s = self.slots[ref] = Slot(ref)
        return s

    def add(self, ref, value):
        s = self.get(ref)
        if s.value is not None:
            raise SchemaError(f"Duplicate ref: `{ref}`")
        s.value = value
        return s

    def finish(self):
        for s in self.slots.values():
            if s.value is None:
                raise SchemaError(f"Definitions error: definition `{s.ref}` was never filled")
        return self.slots


def extra_behavior(schema, config, default):
    s = option(schema, config, "extra_behavior", "extra_fields_behavior")
    return default if s is None else check_extra(s)


def check_extra(s):
    if s not in ("allow", "forbid", "ignore"):
        raise SchemaError(f"Invalid extra_behavior: `{s}`")
    return s


def class_repr(schema, cls):
    s = schema.get("cls_repr")
    if s is not None:
        return s
    return cls.__qualname__ if isinstance(cls, type) else repr(cls)

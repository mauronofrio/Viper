"""Metadata of the packages built into the program: the compiler embeds the .dist-info of those it translated."""
import importlib
import re

import _viper


class PackageNotFoundError(ModuleNotFoundError):
    def __str__(self): return f"No package metadata was found for {self.name}"

    @property
    def name(self): return self.args[0]


def _read(name):
    data = _viper.resource("dist-info/" + name)
    return None if data is None else data.decode("utf-8").replace("\r\n", "\n")


def _norm(name): return re.sub(r"[-_.]+", "-", name).lower()
def _names(): return (_read("INDEX") or "").split()


class EntryPoint:
    pattern = re.compile(r"(?P<module>[\w.]+)\s*(:\s*(?P<attr>[\w.]+)\s*)?((?P<extras>\[.*\])\s*)?$")
    dist = None

    def __init__(self, name, value, group): self.__dict__.update(name=name, value=value, group=group)

    def load(self):
        obj = importlib.import_module(self.module)
        for a in filter(None, (self.attr or "").split(".")):
            obj = getattr(obj, a)
        return obj

    @property
    def module(self): return self.pattern.match(self.value).group("module")

    @property
    def attr(self): return self.pattern.match(self.value).group("attr")

    @property
    def extras(self): return re.findall(r"\w+", self.pattern.match(self.value).group("extras") or "")

    def matches(self, **params): return all(getattr(self, k) == v for k, v in params.items())
    def _key(self): return self.name, self.value, self.group
    def __lt__(self, other): return self._key() < other._key()
    def __eq__(self, other): return self._key() == other._key()
    def __hash__(self): return hash(self._key())
    def __setattr__(self, name, value): raise AttributeError("EntryPoint objects are immutable.")
    def __repr__(self): return f"EntryPoint(name={self.name!r}, value={self.value!r}, group={self.group!r})"


class EntryPoints(tuple):
    __slots__ = ()

    def __getitem__(self, name):
        for ep in self:
            if ep.name == name:
                return ep
        raise KeyError(name)

    def select(self, **params): return EntryPoints(ep for ep in self if ep.matches(**params))

    @property
    def names(self): return {ep.name for ep in self}

    @property
    def groups(self): return {ep.group for ep in self}

    def __repr__(self): return f"EntryPoints({tuple(self)!r})"


class Distribution:
    def __init__(self, name): self._id = name

    @classmethod
    def from_name(cls, name):
        if not name:
            raise ValueError("A distribution name is required.")
        if _norm(name) not in _names():
            raise PackageNotFoundError(name)
        return cls(_norm(name))

    @classmethod
    def discover(cls, **kwargs):
        if kwargs.get("name"):
            return iter([cls(_norm(kwargs["name"]))] if _norm(kwargs["name"]) in _names() else [])
        return iter([cls(n) for n in _names()])

    def read_text(self, filename): return _read(f"{self._id}/{filename}")

    def _fields(self, field):
        head = self.read_text("METADATA").split("\n\n", 1)[0]
        return [m.group(1).strip() for m in re.finditer(rf"^{field}:(.*)$", head, re.M | re.I)]

    @property
    def metadata(self):
        import email
        return email.message_from_string(self.read_text("METADATA"))

    @property
    def name(self): return self._fields("Name")[0]

    @property
    def version(self): return self._fields("Version")[0]

    @property
    def requires(self): return self._fields("Requires-Dist") or None

    @property
    def entry_points(self):
        r, group = [], None
        for line in map(str.strip, (self.read_text("entry_points.txt") or "").splitlines()):
            if not line or line.startswith("#"):
                continue
            if line.startswith("[") and line.endswith("]"):
                group = line.strip("[]")
                continue
            name, _, value = (p.strip() for p in line.partition("="))
            ep = EntryPoint(name, value, group)
            ep.__dict__["dist"] = self
            r.append(ep)
        return EntryPoints(r)

    @property
    def files(self): raise NotImplementedError("the files of a package are not part of a program compiled by Viper")


def distribution(distribution_name): return Distribution.from_name(distribution_name)
def distributions(**kwargs): return Distribution.discover(**kwargs)
def metadata(distribution_name): return distribution(distribution_name).metadata
def version(distribution_name): return distribution(distribution_name).version
def requires(distribution_name): return distribution(distribution_name).requires
def files(distribution_name): return distribution(distribution_name).files


def entry_points(**params):
    return EntryPoints(ep for d in distributions() for ep in d.entry_points).select(**params)


def packages_distributions():
    r = {}
    for d in distributions():
        for top in (d.read_text("tops") or "").split():
            r.setdefault(top, []).append(d.name)
    return r

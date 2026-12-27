"""Compiled programs carry no package metadata, so every lookup reports a missing package."""


class PackageNotFoundError(ModuleNotFoundError):
    def __str__(self): return f"No package metadata was found for {self.args[0]}"


def version(name): raise PackageNotFoundError(name)
def metadata(name): raise PackageNotFoundError(name)
def distribution(name): raise PackageNotFoundError(name)
def files(name): raise PackageNotFoundError(name)
def requires(name): raise PackageNotFoundError(name)
def entry_points(**params): return ()

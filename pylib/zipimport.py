"""Modules are part of the executable, so there is nothing to import from zip files."""


class ZipImportError(ImportError): pass


class zipimporter:
    def __init__(self, path): raise ZipImportError(f"not a Zip file: {path!r}", path=path)

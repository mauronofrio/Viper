"""Downloads the packages a program imports and that are not installed (option --fetch).

pip does the work, so its settings (index, proxy, certificates) apply. Only wheels are accepted: they are unpacked,
while a source package would run its own code on this machine during installation.
"""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import build

# Packages whose name on PyPI is not the name of the module.
PACKAGES = {
    "attr": "attrs", "bs4": "beautifulsoup4", "dateutil": "python-dateutil", "docx": "python-docx", "dotenv": "python-dotenv",
    "google.protobuf": "protobuf", "jose": "python-jose", "jwt": "PyJWT", "markdown_it": "markdown-it-py",
    "OpenSSL": "pyOpenSSL", "pkg_resources": "setuptools", "pptx": "python-pptx", "serial": "pyserial",
    "slugify": "python-slugify", "socks": "PySocks", "usb": "pyusb", "websocket": "websocket-client", "yaml": "PyYAML",
}
REQUIREMENT = re.compile(r"([A-Za-z0-9][\w.-]*)\s*(\[[\w\s,.-]*\])?\s*((?:(?:===?|~=|!=|<=?|>=?)\s*[\w.*+!-]+\s*,?\s*)*)$")


class FetchError(Exception):
    pass


def normal(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def requirements(folder):
    """Versions asked by requirements.txt next to the program: {normalized name: requirement}."""
    f = Path(folder) / "requirements.txt"
    found = {}
    for line in f.read_text(encoding="utf-8-sig").splitlines() if f.is_file() else ():
        m = REQUIREMENT.match(re.split(r"\s#|^#|;", line)[0].strip())
        if m:
            found[normal(m[1])] = m[0]
    return found


def fetch(modules, folder):
    """Folder with the packages of `modules`, downloaded unless it was done before."""
    wanted = requirements(folder)
    names = [PACKAGES.get(m, m) for m in sorted(modules)]
    specs = [wanted.get(normal(n), n) for n in names]
    base = Path(os.environ.get("VIPER_FETCH_DIR") or build.cache_dir() / "packages")
    target = base / hashlib.sha256("\n".join([sys.version, *specs]).encode()).hexdigest()[:16]
    if target.is_dir():
        return target
    base.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(dir=base))
    try:
        r = subprocess.run([sys.executable, "-m", "pip", "install", "--only-binary", ":all:", "--no-compile", "--quiet",
                            "--no-input", "--disable-pip-version-check", "--target", str(tmp), "--", *specs],
                           capture_output=True, text=True, errors="replace")
        if r.returncode:
            raise FetchError(f"could not download {', '.join(specs)}:\n{r.stderr.strip()[-1500:]}")
        for info in sorted(tmp.glob("*.dist-info")):
            name, _, version = info.name[:-len(".dist-info")].rpartition("-")
            print(f"viper: downloaded {name} {version}", file=sys.stderr)
        try:
            os.rename(tmp, target)
        except OSError:
            if not target.is_dir():         # else another process was faster
                raise
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return target

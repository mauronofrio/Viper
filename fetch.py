"""Downloads the packages a program imports and that are not installed (option --fetch).

pip does the work, so its settings (index, proxy, certificates) apply. Only wheels are accepted: they are unpacked,
while a source package would run its own code on this machine during installation.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import build
import cmodules

# Packages whose name on PyPI is not the name of the module.
PACKAGES = {
    "attr": "attrs", "bs4": "beautifulsoup4", "dateutil": "python-dateutil", "docx": "python-docx", "dotenv": "python-dotenv",
    "google.protobuf": "protobuf", "jose": "python-jose", "jwt": "PyJWT", "markdown_it": "markdown-it-py",
    "OpenSSL": "pyOpenSSL", "pkg_resources": "setuptools", "pptx": "python-pptx", "serial": "pyserial",
    "slugify": "python-slugify", "socks": "PySocks", "usb": "pyusb", "websocket": "websocket-client", "yaml": "PyYAML",
}
REQUIREMENT = re.compile(r"([A-Za-z0-9][\w.-]*)\s*(\[[\w\s,.-]*\])?\s*\(?\s*((?:(?:===?|~=|!=|<=?|>=?)\s*[\w.*+!-]+\s*,?\s*)*)\)?\s*(;.*)?$")
HASH = re.compile(r"\s--hash[=\s]\s*(\w+:\w+)")
OTHER_FILE = re.compile(r"(-r|-c|--requirement|--constraint)(?:\s*=\s*|\s+|(?<=-[rc]))(\S.*)$")
MANIFEST = ".viper.json"            # what was downloaded: {file: sha256}
FRESH = 86400                       # seconds before new versions are looked for


class FetchError(Exception):
    pass


def normal(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def warn(text):
    print(f"viper: warning: {text}", file=sys.stderr)


class Requirements:
    """What requirements.txt, next to the program, says about versions."""
    def __init__(self, folder):
        self.lines, self.limits = [], []        # to install, only limits (from "-c file"); as pip wants them
        self.extras, self.names, self.links = {}, set(), {}
        self.hashed = False
        self.seen = set()
        f = Path(folder) / "requirements.txt"
        if f.is_file():
            self.read(f, self.lines)

    def read(self, f, into):
        if (f, into is self.limits) in self.seen:
            return
        self.seen.add((f, into is self.limits))
        try:
            text = f.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError) as e:
            raise FetchError(f"cannot read {f}: {e}") from e
        for line in re.sub(r"\\\r?\n", " ", text).splitlines():
            line = re.split(r"(?:^|\s)#", line)[0].strip()
            if not line:
                continue
            if other := OTHER_FILE.match(line):
                self.read(f.parent / other[2].strip("\"'"), self.limits if other[1] in ("-c", "--constraint") else into)
                continue
            hashes = HASH.findall(line)
            m = REQUIREMENT.match(HASH.sub("", line).strip())
            if not m:
                if link := re.match(r"([A-Za-z0-9][\w.-]*)\s*(?:\[[^]]*\])?\s*@", line):
                    self.links[normal(link[1])] = line
                else:
                    warn(f"{f.name}: ignored: {line}" + (" (set it in the configuration of pip)" if line.startswith("--") else ""))
                continue
            name = normal(m[1])
            self.names.add(name)
            if m[2]:
                self.extras[name] = m[2]
            self.hashed |= bool(hashes)
            into.append(" ".join([m[1] + (m[2] or "" if into is self.lines else "") + m[3].strip(" ,"), m[4] or "", *(f"--hash={h}" for h in hashes)]))


def digest(f):
    with open(f, "rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def intact(folder):
    """Whether the files are those that were downloaded."""
    try:
        files = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
        return all(digest(folder / f) == h for f, h in files.items())
    except (OSError, ValueError, AttributeError):
        return False


def fetch(modules, folder):
    """Folder with the packages of `modules`: downloaded now, or before if they are intact and recent."""
    wanted = Requirements(folder)
    names = [PACKAGES.get(m) or cmodules.PACKAGES.get(m, (m,))[0] for m in sorted(modules)]
    for n in names:
        if normal(n) in wanted.links and normal(n) not in wanted.names:
            raise FetchError(f"--fetch downloads from the index of pip only, not from an address: {wanted.links[normal(n)]}")
        if wanted.hashed and normal(n) not in wanted.names:
            raise FetchError(f"requirements.txt gives hashes, but none for {n}")
    # With hashes pip wants every package listed: the file is installed as it is.
    install = wanted.lines if wanted.hashed else [n + wanted.extras.get(normal(n), "") for n in names]
    limits = wanted.limits if wanted.hashed else [re.sub(r"^([\w.-]+)\s*\[[^]]*\]", r"\1", x) for x in wanted.lines + wanted.limits]
    base = Path(os.environ.get("VIPER_FETCH_DIR") or build.cache_dir() / "packages")
    target = base / hashlib.sha256("\n".join([sys.version, *install, "-", *limits]).encode()).hexdigest()[:16]
    usable = target.is_dir() and intact(target)
    if usable and (wanted.hashed or time.time() - target.stat().st_mtime < FRESH):
        return target
    base.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(dir=base))
    try:
        site = tmp / "site"
        (tmp / "install.txt").write_text("\n".join(install), encoding="utf-8")
        (tmp / "limits.txt").write_text("\n".join(limits), encoding="utf-8")
        r = subprocess.run([sys.executable, "-m", "pip", "install", "--only-binary", ":all:", "--no-compile", "--quiet",
                            "--no-input", "--disable-pip-version-check", "--target", str(site), *(["--require-hashes"] if wanted.hashed else []),
                            "-r", str(tmp / "install.txt"), "-c", str(tmp / "limits.txt")],
                           capture_output=True, text=True, errors="replace")
        if r.returncode:
            if usable:
                warn(f"could not look for new versions of {', '.join(names)}: using those downloaded before")
                return target
            raise FetchError(f"could not download {', '.join(names)}:\n{r.stderr.strip()[-1500:]}")
        for info in sorted(site.glob("*.dist-info")):
            name, _, version = info.name[:-len(".dist-info")].rpartition("-")
            print(f"viper: downloaded {name} {version}", file=sys.stderr)
        files = {f.relative_to(site).as_posix(): digest(f) for f in site.rglob("*") if f.is_file()}
        (site / MANIFEST).write_text(json.dumps(files), encoding="utf-8")
        try:
            if target.is_dir():
                os.rename(target, tmp / "old")
            os.rename(site, target)
        except OSError:                     # another process was faster, or is reading the old ones
            if not (target.is_dir() and intact(target)):
                raise
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return target

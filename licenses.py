"""Collects the license notices of what an executable contains (option --licenses)."""
import re
import sys
import sysconfig
from pathlib import Path

import build

HERE = Path(__file__).resolve().parent
# Native extension -> library linked into the executable: (name, folder of its notices in MSYS2, package on Linux, where the terms are)
LIBRARIES = {
    "_tls": ("OpenSSL", "openssl", "libssl-dev", "https://openssl-library.org/source/license/"),
    "_zlib": ("zlib", "zlib", "zlib1g-dev", "https://zlib.net/zlib_license.html"),
    "_bz2rt": ("bzip2", "bzip2", "libbz2-dev", "https://sourceware.org/bzip2/"),
    "_lzmart": ("liblzma (XZ Utils)", "xz", "liblzma-dev", "https://tukaani.org/xz/"),
}
COMPILER = [("GCC runtime libraries (GPL with the GCC Runtime Library Exception)", "gcc-libs", "libstdc++6", "https://www.gnu.org/licenses/gcc-exception-3.1.html")]
if sys.platform == "win32":
    COMPILER += [("MinGW-w64 runtime", "crt", "", "https://www.mingw-w64.org/"), ("winpthreads", "libwinpthread", "", "https://www.mingw-w64.org/")]
WANTED = {"gcc-libs": ("COPYING.RUNTIME", "README"), "xz": ("COPYING", "COPYING.0BSD"), "crt": ("COPYING.MinGW-w64-runtime.txt",)}      # else every file


def read(f):
    return f.read_text(encoding="utf-8", errors="replace").strip()


def library(name, folder, package, address):
    top = Path(build.find_compiler()).resolve().parent.parent / "share" / "licenses" / folder
    files = sorted(f for f in top.glob("*") if f.is_file() and f.name in WANTED.get(folder, (f.name,)))
    if not files and package and (f := Path("/usr/share/doc") / package / "copyright").is_file():
        files = [f]
    return name, "\n\n".join(map(read, files)) or f"The text is not on the machine where the program was made. The terms are at {address}"


def package(info):
    """The notices of an installed package, from its .dist-info folder."""
    meta = read(info / "METADATA")
    field = lambda k: next(iter(re.findall(rf"^{k}:\s*(.+)$", meta, re.M | re.I)), "").strip()
    files = sorted(f for f in info.rglob("*") if f.is_file() and re.match(r"(?i)(licen[cs]e|copying|notice|authors|copyright)", f.name))
    declared = field("License-Expression") or "; ".join(re.findall(r"^Classifier: License :: (.+)$", meta, re.M)) or field("License") or "none"
    return f"{field('Name')} {field('Version')}", f"License declared by the package: {declared}\n\n" + ("\n\n".join(map(read, files)) or "The package contains no license text: look for it at its source.")


def notices(units):
    """The text for the program made of `units`."""
    parts = [("Viper Runtime Library Exception", "Parts of this program come from Viper, Copyright (C) 2025-2026 mauronofrio, used under this permission.\n\n" + read(HERE / "LICENSE-EXCEPTION.md"))]
    texts = [f for f in (Path(sys.base_prefix) / "LICENSE.txt", Path(sysconfig.get_path("stdlib")) / "LICENSE.txt") if f.is_file()]
    parts.append(("Python standard library, translated and in part modified", read(texts[0]) if texts else "Copyright (c) Python Software Foundation; All Rights Reserved. The terms are at https://docs.python.org/3/license.html"))
    parts.append(("Unicode character data", "Copyright (c) Unicode, Inc. The terms are at https://www.unicode.org/license.txt"))
    parts += [library(*LIBRARIES[x]) for x in build.used_extensions(units[-1].code) if x in LIBRARIES]
    if "_nd" in build.used_extensions(units[-1].code):
        parts.append(("Tables of numpy's random generator", read(HERE / "runtime" / "LICENSE.numpy")))
    parts += [library(*x) for x in COMPILER]
    parts += [package(info) for info in units[-1].packages]
    line = "=" * 100
    return "This program contains the following works of others.\n\n" + "\n\n".join(f"{line}\n{name}\n{line}\n\n{text}" for name, text in parts) + "\n"

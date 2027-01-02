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
    "_ossl": ("OpenSSL", "openssl", "libssl-dev", "https://openssl-library.org/source/license/"),
    "_zlib": ("zlib", "zlib", "zlib1g-dev", "https://zlib.net/zlib_license.html"),
    "_bz2rt": ("bzip2", "bzip2", "libbz2-dev", "https://sourceware.org/bzip2/"),
    "_lzmart": ("liblzma (XZ Utils)", "xz", "liblzma-dev", "https://tukaani.org/xz/"),
}
# The same for the libraries of modules in C, by what the linker is asked for
LINKED = {
    "-ltiff": ("LibTIFF", "libtiff", "libtiff-dev", "https://libtiff.gitlab.io/libtiff/project/license.html"),
    "-ljpeg": ("libjpeg-turbo", "libjpeg-turbo", "libjpeg-turbo8-dev", "https://github.com/libjpeg-turbo/libjpeg-turbo/blob/main/LICENSE.md"),
    "-lopenjp2": ("OpenJPEG", "openjpeg", "libopenjp2-7-dev", "https://github.com/uclouvain/openjpeg/blob/master/LICENSE"),
    "-lz": LIBRARIES["_zlib"], "-lbz2": LIBRARIES["_bz2rt"], "-llzma": LIBRARIES["_lzmart"],
    "-lzstd": ("Zstandard", "zstd", "libzstd-dev", "https://github.com/facebook/zstd/blob/dev/LICENSE"),
    "-lLerc": ("LERC", "lerc", "liblerc-dev", "https://github.com/Esri/lerc/blob/master/LICENSE"),
    "-ldeflate": ("libdeflate", "libdeflate", "libdeflate-dev", "https://github.com/ebiggers/libdeflate/blob/master/COPYING"),
    "-lfreetype": ("FreeType", "freetype", "libfreetype-dev", "https://freetype.org/license.html"),
    "-lharfbuzz": ("HarfBuzz", "harfbuzz", "libharfbuzz-dev", "https://github.com/harfbuzz/harfbuzz/blob/main/COPYING"),
    "-lgraphite2": ("Graphite2", "graphite2", "libgraphite2-dev", "https://github.com/silnrsi/graphite/blob/master/COPYING"),
    "-lpng": ("libpng", "libpng", "libpng-dev", "http://www.libpng.org/pub/png/src/libpng-LICENSE.txt"),
    "-lbrotlidec": ("Brotli", "brotli", "libbrotli-dev", "https://github.com/google/brotli/blob/master/LICENSE"),
    "-llcms2": ("Little CMS", "lcms2", "liblcms2-dev", "https://github.com/mm2/Little-CMS/blob/master/LICENSE"),
    "-lwebp": ("libwebp", "libwebp", "libwebp-dev", "https://chromium.googlesource.com/webm/libwebp/+/refs/heads/main/COPYING"),
    "-lavif": ("libavif", "libavif", "libavif-dev", "https://github.com/AOMediaCodec/libavif/blob/main/LICENSE"),
    "-lyuv": ("libyuv", "libyuv", "libyuv-dev", "https://chromium.googlesource.com/libyuv/libyuv/+/refs/heads/main/LICENSE"),
    "-ldav1d": ("dav1d", "dav1d", "libdav1d-dev", "https://code.videolan.org/videolan/dav1d/-/blob/master/COPYING"),
    "-lrav1e": ("rav1e", "rav1e", "librav1e-dev", "https://github.com/xiph/rav1e/blob/master/LICENSE"),
    "-lSvtAv1Enc": ("SVT-AV1", "svt-av1", "libsvtav1enc-dev", "https://gitlab.com/AOMediaCodec/SVT-AV1/-/blob/master/LICENSE.md"),
    "-laom": ("libaom", "aom", "libaom-dev", "https://aomedia.googlesource.com/aom/+/refs/heads/main/LICENSE"),
    "-lxcb": ("libxcb", "", "libxcb1-dev", "https://gitlab.freedesktop.org/xorg/lib/libxcb/-/blob/master/COPYING"),
}
COMPILER = [("GCC runtime libraries (GPL with the GCC Runtime Library Exception)", "gcc-libs", "libstdc++6", "https://www.gnu.org/licenses/gcc-exception-3.1.html")]
if sys.platform == "win32":
    COMPILER += [("MinGW-w64 runtime", "crt", "", "https://www.mingw-w64.org/"), ("winpthreads", "libwinpthread", "", "https://www.mingw-w64.org/")]
WANTED = {"freetype": ("FTL.TXT",), "lcms2": ("LICENSE",), "gcc-libs": ("COPYING.RUNTIME", "README"), "xz": ("COPYING", "COPYING.0BSD"), "crt": ("COPYING.MinGW-w64-runtime.txt",)}      # else every file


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
    linked = [LIBRARIES[x] for x in build.used_extensions(units[-1].code) if x in LIBRARIES]
    linked += [LINKED[x] for m in units[-1].in_c for x in m.libs if x in LINKED]
    parts += [library(*x) for x in dict.fromkeys(linked)]
    if "_nd" in build.used_extensions(units[-1].code):
        parts.append(("Tables of numpy's random generator", read(HERE / "runtime" / "LICENSE.numpy")))
    parts += [library(*x) for x in COMPILER]
    parts += [package(info) for info in units[-1].packages]
    line = "=" * 100
    return "This program contains the following works of others.\n\n" + "\n\n".join(f"{line}\n{name}\n{line}\n\n{text}" for name, text in parts) + "\n"

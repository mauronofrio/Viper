#!/usr/bin/env python3
"""Packages with compiled halves: cryptography and bcrypt, that Viper has its own versions of, and others whose C code it compiles.
The same output as with Python.
The packages are those Python finds, or those in the folder VIPER_TEST_SITE; without recent ones there is nothing to test."""
import importlib.metadata
import os
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import cmodules  # noqa: E402
from compiler import CRYPTOGRAPHY, PYDANTIC_CORE, TOKENIZERS  # noqa: E402

SITE = os.environ.get("VIPER_TEST_SITE")


def installed(name):
    return any(True for _ in importlib.metadata.distributions(name=name, **({"path": [SITE]} if SITE else {})))


def full_version(name):
    return next((d.version for d in importlib.metadata.distributions(name=name, **({"path": [SITE]} if SITE else {}))), "")


def version(name):
    try:
        d = next(iter(importlib.metadata.distributions(name=name, path=[SITE])), None) if SITE else importlib.metadata.distribution(name)
        return int(d.version.split(".")[0]) if d else 0
    except importlib.metadata.PackageNotFoundError:
        return 0


def functions(exe):
    """Begin and end of each function in the table with which Windows handles exceptions."""
    d = exe.read_bytes()
    pe = struct.unpack_from("<I", d, 60)[0]
    n, optional = struct.unpack_from("<H", d, pe + 6)[0], struct.unpack_from("<H", d, pe + 20)[0]
    sections = [struct.unpack_from("<8xIIII", d, pe + 24 + optional + 40 * i) for i in range(n)]
    at, size = struct.unpack_from("<II", d, pe + 24 + 112 + 8 * 3)
    start = next(at - address + offset for length, address, _, offset in sections if address <= at < address + length)
    return [struct.unpack_from("<II", d, i) for i in range(start, start + size, 12)]


class SameOutput(unittest.TestCase):
    def check(self, program, *options, lacking=None):
        program = ROOT / "tests" / program
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "program.exe"
            r = subprocess.run([sys.executable, ROOT / "viper.py", program, *options, *(["-I", SITE] if SITE else []), "-o", exe], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[-3000:])
            if sys.platform == "win32":
                table = functions(exe)
                self.assertEqual([(a, b) for a, b in zip(table, table[1:]) if b[0] < a[1]], [], "functions that overlap")
            env = dict(os.environ, PYTHONUTF8="1", **({"PYTHONPATH": os.pathsep.join([SITE, *(os.path.join(SITE, d) for d in ("win32", "win32/lib", "pywin32_system32"))])} if SITE else {}))
            want, got = (subprocess.run(c, capture_output=True, text=True, encoding="utf-8", env=env, timeout=600) for c in ([sys.executable, program], [exe]))
        self.assertEqual(want.returncode, 0, want.stderr[-3000:])
        self.maxDiff = 6000
        got.lines, want.lines = got.stdout.splitlines(), want.stdout.splitlines()
        if lacking:
            lacking(got.lines, want.lines)
        self.assertEqual(got.lines, want.lines, got.stderr[-3000:])
        self.assertEqual(got.returncode, 0)

    @unittest.skipUnless(version("cryptography") >= CRYPTOGRAPHY, f"needs cryptography {CRYPTOGRAPHY} or later")
    def test_cryptography(self): self.check("crypto_program.py")

    @unittest.skipUnless(version("bcrypt") >= 4, "needs bcrypt 4 or later")
    def test_bcrypt(self): self.check("bcrypt_program.py")

    @unittest.skipUnless(version("pillow") >= 13, "needs Pillow 13 or later")
    def test_pillow(self):
        def lacking(got, want):
            """Lines of libraries that are not installed here, while Pillow's wheel has them all."""
            ours, theirs = got[0].split()[1:], want[0].split()[1:]
            missing = set(theirs) - set(ours)
            if os.environ.get("CI"):
                self.assertEqual(missing, set())
            want[:] = [got[0]] + [x for x in want[1:] if not any(x.startswith(f"[{m}]") for m in missing)]
        self.check("pillow_program.py", "--fetch", lacking=lacking)

    @unittest.skipUnless(version("regex") >= 2025, "needs regex 2025 or later")
    def test_regex(self): self.check("regex_program.py", "--fetch")

    @unittest.skipUnless(version("psutil") >= 7, "needs psutil 7 or later")
    def test_psutil(self): self.check("psutil_program.py", "--fetch")

    @unittest.skipUnless(all(map(version, ("xxhash", "mmh3", "ujson", "lz4", "brotli"))), "needs xxhash, mmh3, ujson, lz4 and brotli")
    def test_codecs(self): self.check("codecs_program.py", "--fetch")

    @unittest.skipUnless(installed("zstandard"), "needs zstandard")
    def test_zstandard(self): self.check("zstandard_program.py", "--fetch")

    @unittest.skipUnless(installed("backports.zstd"), "needs backports.zstd")
    def test_backports_zstd(self): self.check("backports_zstd_program.py", "--fetch")

    @unittest.skipUnless(version("pyOpenSSL") >= 26 and version("cryptography") >= CRYPTOGRAPHY and sys.platform == "win32", "needs Windows, pyOpenSSL 26 and a recent cryptography")
    def test_pyopenssl(self): self.check("pyopenssl_program.py")

    @unittest.skipUnless(installed("frostwork") and installed("scrapy") and version("cryptography") >= CRYPTOGRAPHY and cmodules.include_dir("libexslt/exslt.h"), "needs scrapy 2.20 or later and libxslt")
    def test_scrapy(self):
        self.check("scrapy_program.py", "--fetch")
        if sys.platform == "win32":                # the TLS of pyOpenSSL needs callbacks
            self.check("scrapy_tls_program.py", "--fetch")

    @unittest.skipUnless(version("caldav") >= 3, "needs caldav 3 or later")
    def test_caldav(self): self.check("caldav_program.py", "--fetch")

    @unittest.skipUnless(version("hiredis") >= 3, "needs hiredis 3 or later")
    def test_hiredis(self): self.check("hiredis_program.py", "--fetch")

    @unittest.skipUnless(installed("httptools"), "needs httptools")
    def test_httptools(self): self.check("httptools_program.py", "--fetch")

    @unittest.skipUnless(version("lxml") >= 6 and cmodules.include_dir("libexslt/exslt.h"), "needs lxml 6 or later and libxslt")
    def test_lxml(self): self.check("lxml_program.py", "--fetch")

    @unittest.skipUnless(version("bitarray") >= 3, "needs bitarray 3 or later")
    def test_bitarray(self): self.check("bitarray_program.py", "--fetch")

    @unittest.skipUnless(version("pycryptodome") >= 3, "needs pycryptodome 3 or later")
    def test_pycryptodome(self): self.check("pycryptodome_program.py", "--fetch")

    @unittest.skipUnless(installed("typing_extensions"), "needs typing_extensions")
    def test_typing_extensions(self): self.check("typing_extensions_program.py")

    @unittest.skipUnless(version("greenlet") >= 3 and version("sqlalchemy") >= 2 and installed("aiosqlite"), "needs greenlet 3, sqlalchemy 2 and aiosqlite")
    def test_greenlet(self): self.check("greenlet_program.py")

    @unittest.skipUnless(version("orjson") >= 3, "needs orjson 3")
    def test_orjson(self): self.check("orjson_program.py")

    @unittest.skipUnless(version("jsonschema") >= 4 and installed("rpds-py"), "needs jsonschema and rpds-py")
    def test_jsonschema(self): self.check("jsonschema_program.py")

    @unittest.skipUnless(full_version("pydantic_core").startswith(PYDANTIC_CORE + "."), f"needs the pydantic of pydantic_core {PYDANTIC_CORE}")
    def test_pydantic(self): self.check("pydantic_program.py")

    @unittest.skipUnless(full_version("pydantic_core").startswith(PYDANTIC_CORE + ".") and all(map(installed, ("fastapi", "httpx", "uvicorn", "python-multipart"))), "needs fastapi, its pydantic, httpx, uvicorn and python-multipart")
    def test_fastapi(self): self.check("fastapi_program.py")

    @unittest.skipUnless(full_version("pydantic_core").startswith(PYDANTIC_CORE + ".") and all(map(installed, ("openai", "anthropic", "jiter"))), "needs openai, anthropic, jiter and their pydantic")
    def test_sdks(self): self.check("sdk_program.py")

    @unittest.skipUnless(version("django") >= 5, "needs Django 5 or later")
    def test_django(self): self.check("django_program.py")

    @unittest.skipUnless(version("flask") >= 3, "needs Flask 3")
    def test_flask(self): self.check("flask_program.py")

    @unittest.skipUnless(installed("tiktoken"), "needs tiktoken")
    def test_tiktoken(self): self.check("tiktoken_program.py")

    @unittest.skipUnless(full_version("tokenizers").startswith(TOKENIZERS + "."), f"needs tokenizers {TOKENIZERS}")
    def test_tokenizers(self): self.check("tokenizers_program.py")

    @unittest.skipUnless(version("watchfiles") and version("anyio"), "needs watchfiles")
    def test_watchfiles(self): self.check("watchfiles_program.py")

    @unittest.skipUnless(all(map(installed, ("msgpack", "rapidfuzz", "protobuf"))), "needs msgpack, rapidfuzz, protobuf")
    def test_halves(self): self.check("halves_program.py")

    @unittest.skipUnless(installed("uuid_utils") and installed("meteorjson"), "needs uuid_utils, meteorjson")
    def test_uuid_utils(self): self.check("uuid_utils_program.py")

    @unittest.skipUnless(installed("jellyfish"), "needs jellyfish")
    def test_jellyfish(self): self.check("jellyfish_program.py")

    @unittest.skipUnless(installed("msgspec"), "needs msgspec")
    def test_msgspec(self): self.check("msgspec_program.py")

    @unittest.skipUnless(installed("litestar"), "needs litestar")
    def test_litestar(self): self.check("litestar_program.py")

    @unittest.skipUnless(installed("mcp"), "needs mcp")
    def test_mcp(self): self.check("mcp_program.py")

    @unittest.skipUnless(version("typeguard") >= 4, "needs typeguard 4 or later")
    def test_typeguard(self): self.check("typeguard_program.py")

    @unittest.skipUnless(version("pycryptodomex") >= 3, "needs pycryptodomex 3 or later")
    def test_pycryptodomex(self): self.check("pycryptodomex_program.py", "--fetch")

    @unittest.skipUnless(installed("twisted"), "needs twisted")
    def test_twisted(self): self.check("twisted_program.py")

    @unittest.skipUnless(installed("pywin32"), "needs pywin32")
    def test_pywin32(self): self.check("pywin32_program.py")

    @unittest.skipUnless(installed("faker"), "needs faker")
    def test_faker(self): self.check("faker_program.py")


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
"""
viper - turns Python programs into native executables through C++.

  python viper.py app.py                 build app(.exe)
  python viper.py app.py --run a b       build and run with arguments a b
  python viper.py app.py -o app.cpp      write one self-contained C++20 file
  python viper.py app.py --train "a b"   build, run with arguments a b, build again for what that run did most
"""
import argparse
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

import build
import cmodules
import compiler
import fetch
import licenses


def static_engine(args):
    """The original annotation-driven C++17 translator (value semantics)."""
    import ast
    from core import Transpiler, TranspileError
    from resolver import ImportResolver
    files = [args.file] + args.more
    try:
        modules = [ast.parse(Path(p).read_text(encoding="utf-8"), filename=p) for p in files]
        names = [Path(p).stem for p in files]
        for tree, name in ImportResolver(set(names)).collect(modules):
            modules.append(tree)
            names.append(name)
        code = Transpiler(modules, names).transpile()
    except (OSError, SyntaxError, TranspileError) as e:
        sys.exit(f"viper: {e}")
    if args.output:
        Path(args.output).write_text(code, encoding="utf-8")
        print(f"Written to {args.output}")
    else:
        print(code)


def translate(src, args):
    """Compile, downloading the missing packages if --fetch allows it."""
    missing, packages = set(), []
    while True:
        try:
            units, warnings = compiler.translate(src, args.path, packages)
            if not args.fetch or not units[-1].sourceless:
                return units, warnings
            for dist, version in sorted(units[-1].sourceless):
                cmodules.download(dist, version)
        except compiler.MissingPackage as e:
            if not args.fetch:
                todo = "Install with pip, or use --fetch to download from PyPI" if "is not installed" in str(e) else "Use --fetch to download them from PyPI"
                raise compiler.CompileError(f"{e}\n{todo}") from e
            if e.sourceless:
                for dist, version in sorted(e.sourceless):
                    cmodules.download(dist, version)
                continue
            if missing & set(e.modules):
                raise compiler.CompileError(f"{e}\nThe packages downloaded for it do not contain it") from e
            missing |= set(e.modules)
            packages = [fetch.fetch(missing, src.parent)]


def main():
    p = argparse.ArgumentParser(prog="viper", description="Compile Python programs to native executables via C++")
    p.add_argument("file", help="main Python file (its imports are found automatically)")
    p.add_argument("more", nargs="*", help="extra files, only with --static")
    p.add_argument("-o", "--output", help="output: a .cpp file or an executable (default: next to the source)")
    p.add_argument("-I", "--path", action="append", default=[], help="extra folder to search for modules")
    p.add_argument("--fetch", action="store_true", help="download the imported packages that are not installed (with pip)")
    p.add_argument("--licenses", metavar="FILE", help="write the license notices of what the program contains, to distribute with it")
    p.add_argument("--train", action="append", metavar="ARGS", default=[], help="run the program with these arguments (one string) while building, to make it faster at what it does then; can be repeated")
    p.add_argument("--static", action="store_true", help="use the old typed C++17 translator")
    p.add_argument("--run", nargs=argparse.REMAINDER, metavar="ARG", help="run the program after building")
    args = p.parse_args()
    if args.static:
        return static_engine(args)
    if args.more:
        p.error("pass only the main file: imported modules are compiled automatically")
    src = Path(args.file)
    for option, value in (("-o", args.output), ("--licenses", args.licenses)):
        out = Path(value or "")
        if value and (out.suffix.lower() in (".py", ".pyw", ".pyi") or out.is_dir() or (out.exists() and src.exists() and out.samefile(src))):
            p.error(f"{option} {value}: this is a folder or a Python source, it cannot be overwritten")
    try:
        units, warnings = translate(src, args)
        for w in warnings:
            print(f"viper: warning: {w}", file=sys.stderr)
        if args.licenses:
            Path(args.licenses).write_text(licenses.notices(units), encoding="utf-8")
        if args.output and args.output.endswith((".cpp", ".cc")):
            if args.train:
                p.error("--train builds a program, not a .cpp file")
            Path(args.output).write_text(build.standalone(units), encoding="utf-8")
            print(f"Written to {args.output}")
            return 0
        with tempfile.TemporaryDirectory() as tmp:
            if args.output:
                exe = Path(args.output)
            else:
                exe = (Path(tmp) if args.run is not None else src.parent) / src.stem
                if sys.platform == "win32":
                    exe = exe.with_name(exe.name + ".exe")
            build.build(units, exe, [shlex.split(x) for x in args.train])
            if args.run is not None:
                return subprocess.run([str(exe.resolve()), *args.run]).returncode
            print(f"Built {exe}")
            return 0
    except (OSError, compiler.CompileError, build.BuildError, fetch.FetchError, cmodules.SourceError) as e:
        sys.exit(f"viper: {e}")


if __name__ == "__main__":
    sys.exit(main())

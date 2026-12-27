import os
import fnmatch


class Error(OSError): pass
class SameFileError(Error): pass
class SpecialFileError(OSError): pass
class ExecError(OSError): pass
class ReadError(OSError): pass


def copyfileobj(fsrc, fdst, length=0):
    while True:
        b = fsrc.read(length or 65536)
        if not b:
            break
        fdst.write(b)


def copyfile(src, dst, *, follow_symlinks=True):
    if os.path.exists(dst) and os.path.samefile(src, dst):
        raise SameFileError(f"{src!r} and {dst!r} are the same file")
    with open(src, "rb") as a, open(dst, "wb") as b:
        copyfileobj(a, b)
    return dst


def copymode(src, dst, *, follow_symlinks=True):
    os.chmod(dst, os.stat(src).st_mode & 0o7777)


def copystat(src, dst, *, follow_symlinks=True):
    st = os.stat(src)
    os.utime(dst, (st.st_atime, st.st_mtime))
    os.chmod(dst, st.st_mode & 0o7777)


def copy(src, dst, *, follow_symlinks=True):
    if os.path.isdir(dst):
        dst = os.path.join(dst, os.path.basename(src))
    copyfile(src, dst)
    copymode(src, dst)
    return dst


def copy2(src, dst, *, follow_symlinks=True):
    if os.path.isdir(dst):
        dst = os.path.join(dst, os.path.basename(src))
    copyfile(src, dst)
    copystat(src, dst)
    return dst


def ignore_patterns(*patterns):
    return lambda path, names: set([n for p in patterns for n in fnmatch.filter(names, p)])


def copytree(src, dst, symlinks=False, ignore=None, copy_function=copy2, ignore_dangling_symlinks=False,
             dirs_exist_ok=False):
    names = os.listdir(src)
    skip = ignore(os.fspath(src), names) if ignore else ()
    os.makedirs(dst, exist_ok=dirs_exist_ok)
    for n in names:
        if n in skip:
            continue
        a, b = os.path.join(src, n), os.path.join(dst, n)
        if os.path.isdir(a):
            copytree(a, b, symlinks, ignore, copy_function, ignore_dangling_symlinks, dirs_exist_ok)
        else:
            copy_function(a, b)
    return dst


def rmtree(path, ignore_errors=False, onerror=None, *, onexc=None, dir_fd=None):
    if os.path.islink(path):
        raise OSError("Cannot call rmtree on a symbolic link")

    def attempt(f, p):
        try:
            f(p)
        except OSError as e:
            if onexc is not None:
                onexc(f, p, e)
            elif onerror is not None:
                onerror(f, p, (type(e), e, None))
            elif not ignore_errors:
                raise
    try:
        names = os.listdir(path)
    except OSError as e:
        if ignore_errors:
            return
        if onexc is not None:
            onexc(os.listdir, path, e)
            return
        raise
    for n in names:
        p = os.path.join(path, n)
        if os.path.isdir(p) and not os.path.islink(p):
            rmtree(p, ignore_errors, onerror, onexc=onexc)
        else:
            attempt(os.unlink, p)
    attempt(os.rmdir, path)


def move(src, dst, copy_function=copy2):
    real = dst
    if os.path.isdir(dst):
        real = os.path.join(dst, os.path.basename(os.fspath(src).rstrip("/\\")))
        if os.path.exists(real):
            raise Error(f"Destination path '{real}' already exists")
    try:
        os.rename(src, real)
    except OSError:
        if os.path.isdir(src):
            copytree(src, real, copy_function=copy_function)
            rmtree(src)
        else:
            copy_function(src, real)
            os.unlink(src)
    return real


def which(cmd, mode=1, path=None):
    exts = os.environ.get("PATHEXT", "").split(";") if os.name == "nt" else [""]
    if os.path.dirname(cmd):
        return cmd if os.path.isfile(cmd) else None
    for d in (path or os.environ.get("PATH", os.defpath)).split(os.pathsep):
        for e in ([""] if any([e and cmd.lower().endswith(e.lower()) for e in exts]) else exts):
            p = os.path.join(d, cmd + e)
            if os.path.isfile(p):
                return p
    return None


def get_terminal_size(fallback=(80, 24)):
    c, l = [int(x) if x.isdigit() else 0 for x in (os.environ.get("COLUMNS", ""), os.environ.get("LINES", ""))]
    if c <= 0 or l <= 0:
        try:
            s = os.get_terminal_size()
        except OSError:
            s = os.terminal_size(fallback)
        c, l = c if c > 0 else s[0] or fallback[0], l if l > 0 else s[1] or fallback[1]
    return os.terminal_size((c, l))

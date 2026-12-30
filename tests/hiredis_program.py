"""hiredis: the reader of the protocol of Redis, and the commands."""
import hiredis
def show(f, *a, **k):
    try: r = f(*a, **k); print(r)
    except Exception as e: print(type(e).__module__, type(e).__name__, e)
print(hiredis.__version__)
r = hiredis.Reader(); r.feed(b"$5\r\nhello\r\n:42\r\n+OK\r\n*3\r\n$1\r\na\r\n:1\r\n$-1\r\n-ERR bad thing\r\n%1\r\n+k\r\n,1.5\r\n~2\r\n:1\r\n:2\r\n#t\r\n_\r\n(123456789012345678901234567890\r\n=7\r\ntxt:abc\r\n>2\r\n+a\r\n+b\r\n$4\r\nab")
for i in range(14): show(r.gets)
print(r.has_data(), r.gets()); r.feed(b"cd\r\n"); print(r.gets(), r.has_data(), r.len() if hasattr(r, "len") else 0)
r = hiredis.Reader(encoding="utf-8", errors="replace", protocolError=ValueError, replyError=lambda m: KeyError(m), notEnoughData=Ellipsis); r.feed("$5\r\ncaff\u00e8"[:8].encode() + b"\xc3\r\n-no\r\n"); show(r.gets); show(r.gets); print(r.gets()); show(r.setmaxbuf, 0); print(r.getmaxbuf()); r.set_encoding(encoding="latin-1", errors="strict"); r.feed(b"+\xe8\r\n"); print(r.gets()); r.feed(b"?x\r\n"); show(r.gets)
print(hiredis.pack_command(("SET", b"k", 3, 2.5, "è"))); show(hiredis.pack_command, ("a", None)); show(hiredis.Reader, encoding=3)
print(issubclass(hiredis.HiredisError, Exception), hiredis.ProtocolError.__mro__, hiredis.PushNotification.__bases__)

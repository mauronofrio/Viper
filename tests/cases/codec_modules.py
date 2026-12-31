import encodings
import encodings.utf_8
import encodings.utf_8_sig
import encodings.latin_1
import encodings.ascii

d = encodings.utf_8.IncrementalDecoder()
print(repr(d.decode(b"a\xc3")), repr(d.decode(b"\xa9")), d.getstate())
d = encodings.utf_8_sig.IncrementalDecoder("replace")
print(repr(d.decode(b"\xef\xbb")), repr(d.decode(b"\xbfx\xff", True)))
print(encodings.utf_8.encode("é"), encodings.utf_8.decode(b"\xc3\xa9"))
print(encodings.utf_8_sig.encode("é"), encodings.utf_8_sig.decode(b"\xef\xbb\xbf\xc3\xa9"))
for m in encodings.utf_8, encodings.utf_8_sig, encodings.latin_1, encodings.ascii:
    r = m.getregentry()
    print(m.__name__, r.name, r.encode("a")[1], r.incrementalencoder("strict").encode("ab"))

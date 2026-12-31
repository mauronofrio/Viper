import codecs

codecs.lookup("utf-8")              # loads its module before the program asks for it
codecs.lookup("idna")
import encodings.idna
import encodings.utf_8

print(encodings.utf_8.IncrementalDecoder().decode(b"\xc3\xa9"), encodings.idna.ToASCII("è"))

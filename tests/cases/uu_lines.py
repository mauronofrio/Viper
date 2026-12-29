import binascii
for d in (b"", b"a", b"ab", b"cat", b"\0\0\0\0", bytes(range(45))):
    for t in (False, True):
        e = binascii.b2a_uu(d, backtick=t)
        print(e, binascii.a2b_uu(e) == d)
for d in (b"!", b"#86\n", "#86)C", b"#86)C  \n", b"#86)Cxx", b"#\x01", b"`\n", b" "):
    try: print(binascii.a2b_uu(d))
    except binascii.Error as e: print("Error", e)
try: binascii.b2a_uu(bytes(46))
except binascii.Error as e: print(e)

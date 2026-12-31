# -*- coding: windows-1252 -*-
"""A source that is not UTF-8 says so in its first lines."""
import oldmods.latin
print(ascii("café"), ascii(oldmods.latin.word), len(oldmods.latin.word), oldmods.latin.__doc__.encode("utf-8"))
print("café".encode("latin-1"), b"\xe9")

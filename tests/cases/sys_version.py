import sys
print(sys.version_info[:2], sys.version_info >= (3, 13), sys.version_info.major, sys.version_info.minor, sys.version_info[0], len(sys.version_info), sys.hexversion >> 16, sys.version.split(".")[:2], sys.version_info >= (3, 8, 0, "beta"), tuple(sys.version_info)[3:])
if sys.version_info >= (3, 13): print("new")
else: print("old")

import errno
for x in sorted(errno.errorcode.items()): print(*x)
for x in sorted((k, v) for k, v in vars(errno).items() if k[0] == "E"): print(*x)

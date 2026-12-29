import socket

print(socket.SO_OOBINLINE != 0, socket.IPPROTO_ICMPV6, socket.IPPORT_RESERVED, socket.IPPORT_USERRESERVED, socket.SOL_TCP, socket.IP_TOS != 0, socket.NI_MAXHOST)
print(repr(socket.AI_ALL), repr(socket.MSG_DONTROUTE), repr(socket.SOCK_RDM), repr(socket.AF_INET))
print(hasattr(socket, "TCP_MAXSEG"), hasattr(socket, "NOT_THERE"), "SOL_UDP" in socket.__all__)
s = socket.socket()
s.setsockopt(socket.SOL_SOCKET, socket.SO_OOBINLINE, 1)
print(s.getsockopt(socket.SOL_SOCKET, socket.SO_OOBINLINE) != 0)
s.close()
for f in (lambda: socket.getservbyport(80), lambda: socket.getservbyport(53, "udp"), lambda: socket.getservbyport(1, "none"), lambda: socket.getservbyport(70000), lambda: socket.getservbyport(-1),
          lambda: socket.getservbyname("http", "tcp"), lambda: socket.getprotobyname("tcp"), lambda: socket.if_nametoindex("no such one"), lambda: socket.if_indextoname(2**31 - 5),
          lambda: socket.getservbyport("a"), lambda: socket.getservbyport()):
    try:
        print(f())
    except Exception as e:
        print(type(e).__name__, str(e)[:14] if isinstance(e, OSError) else e)
known = socket.if_nameindex()
print(all(socket.if_nametoindex(n) == i and socket.if_indextoname(i) == n for i, n in known), len(known) > 0)


import code, codeop, pstats, xmlrpc.server, xmlrpc.client, faulthandler, io, contextlib, threading, enum
class C(enum.Enum): A = 1; B = 2; D = 1
print(C._value2member_map_, C._member_names_, list(C._member_map_))
for s in ("x = 1", "if x:", "x +", "def f():\n  return 1\n", "(1,"):
    try: print(repr(s), codeop.compile_command(s) is None)
    except SyntaxError as e: print(repr(s), "SyntaxError", e.msg)
i = code.InteractiveInterpreter({"a": 5})
with contextlib.redirect_stdout(io.StringIO()) as o: print(i.runsource("print(a + 1)"), i.runsource("for"), i.runsource("while a:"))
print(o.getvalue())
s = xmlrpc.server.SimpleXMLRPCServer(("127.0.0.1", 0), logRequests=False, allow_none=True)
s.register_function(lambda a, b: a + b, "add"); s.register_function(lambda: 1 / 0, "bad")
threading.Thread(target=s.serve_forever, daemon=True).start()
p = xmlrpc.client.ServerProxy(f"http://127.0.0.1:{s.server_address[1]}")
print(p.add(2, 3), p.add("a", "è"), p.add([1], [{"k": 2.5}]))
try: p.bad()
except xmlrpc.client.Fault as e: print(e)
s.shutdown(); s.server_close()

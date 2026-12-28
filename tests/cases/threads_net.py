import socketserver, http.server, threading, socket, urllib.request, subprocess, sys, logging, time, random
from concurrent.futures import ThreadPoolExecutor
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self): time.sleep(0.01); b = ("path " + self.path).encode(); self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_POST(self): d = self.rfile.read(int(self.headers["Content-Length"])); self.send_response(201); self.send_header("Content-Length", str(len(d))); self.end_headers(); self.wfile.write(d[::-1])
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); t = threading.Thread(target=srv.serve_forever); t.start(); url = f"http://127.0.0.1:{srv.server_port}/"
get = lambda i: urllib.request.urlopen(url + str(i)).read().decode()
with ThreadPoolExecutor(8) as ex: print(list(ex.map(get, range(40))) == [f"path /{i}" for i in range(40)])
r = urllib.request.urlopen(url, data=b"abc"); print(r.status, r.read()); srv.shutdown(); t.join(); srv.server_close()
a, b = socket.socketpair(); got = []
rd = threading.Thread(target=lambda: got.append(b.recv(10))); rd.start(); time.sleep(0.02); a.sendall(b"late"); rd.join(); print(got); a.close(); b.close()
shared, lk = {}, threading.Lock()                       # many threads over the same containers
def mix(seed):
    r = random.Random(seed)
    for i in range(3000):
        k = r.randrange(50); shared.setdefault(k, []).append(i); str(shared[k][-3:])
        if i % 100 == 0: sorted(shared, key=lambda x: -x); [x for x in list(shared.values())]
with ThreadPoolExecutor(8) as ex: list(ex.map(mix, range(8)))
print(sum(map(len, shared.values())))
logging.basicConfig(stream=sys.stdout, format="%(threadName)s %(message)s"); t = threading.Thread(target=logging.warning, args=("hi",), name="T1"); t.start(); t.join()

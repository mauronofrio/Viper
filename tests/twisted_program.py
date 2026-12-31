"""twisted: a line protocol, a web server and its client, deferreds; for test_packages.py."""
import sys
sys.modules["OpenSSL"] = None                 # without TLS: pyOpenSSL would need service_identity too

from twisted.internet import reactor, defer, protocol, task
from twisted.protocols.basic import LineReceiver
from twisted.web import server, resource
from twisted.web.client import Agent, readBody
from twisted.internet.endpoints import TCP4ServerEndpoint, TCP4ClientEndpoint, connectProtocol
class Echo(LineReceiver):
    def lineReceived(self, l): self.sendLine(b"got " + l)
class C(LineReceiver):
    def __init__(self): self.d = defer.Deferred()
    def connectionMade(self): self.sendLine(b"one")
    def lineReceived(self, l): self.transport.loseConnection(); self.d.callback(l)
class Page(resource.Resource):
    isLeaf = True
    def render_GET(self, r): r.setHeader("x-a", "1"); return b"page " + r.path
@defer.inlineCallbacks
def main(r):
    f = protocol.ServerFactory.forProtocol(Echo); p = yield TCP4ServerEndpoint(r, 0, interface="127.0.0.1").listen(f)
    c = yield connectProtocol(TCP4ClientEndpoint(r, "127.0.0.1", p.getHost().port), C()); print((yield c.d))
    w = reactor.listenTCP(0, server.Site(Page()), interface="127.0.0.1")
    a = yield Agent(r).request(b"GET", b"http://127.0.0.1:%d/z" % w.getHost().port); b = yield readBody(a); print(a.code, b, a.headers.getRawHeaders("x-a"))
    d = defer.Deferred(); r.callLater(0.01, d.callback, 5); print((yield d))
    try: yield defer.fail(ValueError("v"))
    except ValueError as e: print("err", e)
    yield p.stopListening(); yield w.stopListening()
task.react(main)

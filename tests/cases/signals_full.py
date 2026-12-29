import signal, sys, threading, time, os
def t(f):
    try: print(repr(f()))
    except BaseException as e: print(type(e).__name__, e)
def h(n, frame): print("got", n, signal.Signals(n).name)
print(signal.getsignal(signal.SIGINT) is signal.default_int_handler, signal.getsignal(signal.SIGTERM), signal.SIGINT, int(signal.SIGTERM), signal.strsignal(signal.SIGINT), signal.SIGTERM in signal.valid_signals())
t(lambda: signal.raise_signal(signal.SIGINT))
t(lambda: signal.signal(signal.SIGINT, h) is signal.default_int_handler); print(signal.getsignal(signal.SIGINT) is h)
signal.raise_signal(signal.SIGINT); signal.raise_signal(signal.SIGINT); print("after")
t(lambda: signal.signal(signal.SIGTERM, h)); signal.raise_signal(signal.SIGTERM); t(lambda: signal.signal(signal.SIGTERM, signal.SIG_IGN) is h); signal.raise_signal(signal.SIGTERM); print("ignored", signal.getsignal(signal.SIGTERM))
t(lambda: signal.signal(signal.SIGINT, 5)); t(lambda: signal.signal(9999, h)); t(lambda: signal.signal("a", h)); t(lambda: signal.getsignal(9999))
def bad(n, f): raise ValueError("from handler")
signal.signal(signal.SIGINT, bad); t(lambda: signal.raise_signal(signal.SIGINT))
signal.signal(signal.SIGINT, signal.default_int_handler)
def later():
    time.sleep(0.2); signal.raise_signal(signal.SIGINT)
def busy():
    threading.Thread(target=later).start(); n = 0; end = time.time() + 5
    while time.time() < end: n += 1
    return "not interrupted"
t(busy)
def sleeping():
    threading.Thread(target=later).start(); a = time.time()
    try: time.sleep(3)
    finally: print("finally", time.time() - a < 2 or sys.platform != "win32")      # CPython elsewhere wakes up only at the end
t(sleeping)
signal.signal(signal.SIGINT, h)
def resumed():
    threading.Thread(target=later).start(); a = time.time(); time.sleep(0.6); return time.time() - a >= 0.55
t(resumed)
def in_thread():
    r = []
    def f():
        try: signal.signal(signal.SIGINT, h)
        except ValueError as e: r.append(str(e))
    x = threading.Thread(target=f); x.start(); x.join(); return r
t(in_thread)
with_exit = signal.signal(signal.SIGTERM, lambda n, f: sys.exit(7))
try: signal.raise_signal(signal.SIGTERM)
except SystemExit as e: print("exit", e.code)

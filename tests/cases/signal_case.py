import signal
print(signal.SIGINT, repr(signal.SIGINT), int(signal.SIGTERM), signal.Signals(2).name, signal.SIG_DFL == 0, repr(signal.SIG_IGN), signal.getsignal(signal.SIGTERM) == signal.SIG_DFL)
print(signal.signal(signal.SIGTERM, signal.SIG_DFL) == signal.SIG_DFL)

"""Event loops for Windows. The original needs the C module _overlapped; here both loops use select(),
and threads read and write the pipes of child processes."""
import subprocess
import threading
import queue

from . import base_subprocess
from . import events
from . import selector_events
from . import transports


__all__ = (
    'SelectorEventLoop', 'ProactorEventLoop',
    'DefaultEventLoopPolicy', 'WindowsSelectorEventLoopPolicy',
    'WindowsProactorEventLoopPolicy', 'EventLoop',
)


class _WindowsSelectorEventLoop(selector_events.BaseSelectorEventLoop):
    """Windows version of selector event loop."""


class _Pipe:
    """What reading and writing transports share: `_post` runs a call on the loop, or drops it once that is closed."""

    def _open(self, loop, pipe, protocol, waiter):
        self._loop, self._pipe, self._protocol, self._closing, self._lost = loop, pipe, protocol, False, False
        self._extra = {'pipe': pipe}
        loop.call_soon(protocol.connection_made, self)
        loop.call_soon(self._opened, waiter)

    def _opened(self, waiter):
        self._start()
        if not waiter.cancelled():
            waiter.set_result(None)

    def _post(self, f, *args):
        try:
            self._loop.call_soon_threadsafe(f, *args)
        except RuntimeError:
            pass

    def _connection_lost(self, exc):
        if self._lost:
            return
        self._closing = self._lost = True
        try:
            self._protocol.connection_lost(exc)
        finally:
            self._dispose()

    def set_protocol(self, protocol): self._protocol = protocol
    def get_protocol(self): return self._protocol
    def is_closing(self): return self._closing


class _ReadPipeTransport(_Pipe, transports.ReadTransport):
    def __init__(self, loop, pipe, protocol, waiter):
        self._go = threading.Event()
        self._go.set()
        self._open(loop, pipe, protocol, waiter)

    def _start(self): threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        exc = None
        try:
            while data := self._pipe.read1(65536) if hasattr(self._pipe, 'read1') else self._pipe.read(65536):
                self._go.wait()
                if self._closing:
                    break
                self._post(self._data, data)
        except (OSError, ValueError) as e:
            exc = None if self._closing else e
        self._post(self._eof, exc)

    def _data(self, data):
        if not self._closing:
            self._protocol.data_received(data)

    def _eof(self, exc):
        if not self._closing and exc is None:
            self._protocol.eof_received()
        self._connection_lost(exc)
        self._pipe.close()

    def _dispose(self): pass
    def is_reading(self): return not self._closing and self._go.is_set()
    def pause_reading(self): self._go.clear()
    def resume_reading(self): self._go.set()

    def close(self):
        """The thread may still be reading: it closes the pipe when the other side ends."""
        if not self._closing:
            self._closing = True
            self._go.set()
            self._loop.call_soon(self._connection_lost, None)


class _WritePipeTransport(_Pipe, transports.WriteTransport):
    def __init__(self, loop, pipe, protocol, waiter):
        self._queue, self._size, self._paused, self._high, self._low = queue.SimpleQueue(), 0, False, 65536, 16384
        self._open(loop, pipe, protocol, waiter)

    def _start(self): threading.Thread(target=self._write, daemon=True).start()

    def _write(self):
        exc = None
        try:
            while (data := self._queue.get()) is not None:
                self._pipe.write(data)
                self._pipe.flush()
                self._post(self._written, len(data))
        except OSError as e:
            exc = e
        try:
            self._pipe.close()
        except OSError:
            pass
        self._post(self._connection_lost, exc)

    def write(self, data):
        if not isinstance(data, (bytes, bytearray, memoryview)):
            raise TypeError(f"data argument must be a bytes-like object, not {type(data).__name__!r}")
        if self._closing or not data:
            return
        self._size += len(data)
        self._queue.put(bytes(data))
        if self._size > self._high and not self._paused:
            self._paused = True
            self._protocol.pause_writing()

    def _written(self, n):
        self._size -= n
        if self._paused and self._size <= self._low and not self._lost:
            self._paused = False
            self._protocol.resume_writing()

    def _dispose(self): self._queue.put(None)

    def close(self):
        if not self._closing:
            self._closing = True
            self._queue.put(None)

    def abort(self): self.close()
    def can_write_eof(self): return True
    def write_eof(self): self.close()
    def get_write_buffer_size(self): return self._size
    def get_write_buffer_limits(self): return self._low, self._high

    def set_write_buffer_limits(self, high=None, low=None):
        if high is None:
            high = 65536 if low is None else 4 * low
        if low is None:
            low = high // 4
        if not high >= low >= 0:
            raise ValueError(f'high ({high!r}) must be >= low ({low!r}) must be >= 0')
        self._high, self._low = high, low


class _WindowsSubprocessTransport(base_subprocess.BaseSubprocessTransport):
    def _start(self, args, shell, stdin, stdout, stderr, bufsize, **kwargs):
        self._proc = subprocess.Popen(args, shell=shell, stdin=stdin, stdout=stdout, stderr=stderr,
                                      bufsize=bufsize, **kwargs)
        threading.Thread(target=self._watch, args=(self._proc, self._loop), daemon=True).start()

    def _watch(self, proc, loop):
        code = proc.wait()
        try:
            loop.call_soon_threadsafe(self._process_exited, code)
        except RuntimeError:
            pass


class ProactorEventLoop(_WindowsSelectorEventLoop):
    """The default loop: it can also run child processes."""

    def _make_read_pipe_transport(self, pipe, protocol, waiter=None, extra=None):
        return _ReadPipeTransport(self, pipe, protocol, waiter)

    def _make_write_pipe_transport(self, pipe, protocol, waiter=None, extra=None):
        return _WritePipeTransport(self, pipe, protocol, waiter)

    async def _make_subprocess_transport(self, protocol, args, shell, stdin, stdout, stderr, bufsize,
                                         extra=None, **kwargs):
        waiter = self.create_future()
        transp = _WindowsSubprocessTransport(self, protocol, args, shell, stdin, stdout, stderr, bufsize,
                                             waiter=waiter, extra=extra, **kwargs)
        try:
            await waiter
        except (SystemExit, KeyboardInterrupt):
            raise
        except BaseException:
            transp.close()
            await transp._wait()
            raise
        return transp


SelectorEventLoop = _WindowsSelectorEventLoop


class WindowsSelectorEventLoopPolicy(events.BaseDefaultEventLoopPolicy):
    _loop_factory = SelectorEventLoop


class WindowsProactorEventLoopPolicy(events.BaseDefaultEventLoopPolicy):
    _loop_factory = ProactorEventLoop


DefaultEventLoopPolicy = WindowsProactorEventLoopPolicy
EventLoop = ProactorEventLoop

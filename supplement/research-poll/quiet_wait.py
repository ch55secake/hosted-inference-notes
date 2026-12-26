"""Single-owner, opt-in wait for a foreground noninteractive POSIX subprocess.

Start your own trusted child with stdin=DEVNULL and binary stdout/stderr pipes.
No other reader may use either stream. The caller owns termination and cleanup.
A timeout or cancellation returns control without signalling the child.
"""

import os
import selectors
import time
from dataclasses import dataclass
from subprocess import Popen
from threading import Event


@dataclass(frozen=True)
class Observation:
    reason: str
    stdout: bytes
    stderr: bytes
    returncode: int | None
    extended: bool
    elapsed_ns: int


class Waiter:
    """A single non-concurrent caller consumes each stream exactly once."""

    def __init__(self, process: Popen):
        if os.name != "posix" or process.text_mode or process.stdin is not None:
            raise ValueError("Expect noninteractive POSIX child with binary pipes")
        if not process.stdout or not process.stderr or process.stdout is process.stderr:
            raise ValueError("Need two independent binary output pipes")
        self.process = process
        self.finished = False
        self.open = {process.stdout: 0, process.stderr: 1}
        for pipe in self.open:
            os.set_blocking(pipe.fileno(), False)

    def collect(
        self,
        yield_ms: int,
        *,
        extra_if_empty_ms: int = 0,
        max_bytes: int = 1024 * 1024,
        cancel: Event | None = None,
    ) -> Observation:
        """Return output on exit, deadline, byte limit or caller cancellation.

        If both pipes are still silent at yield_ms, only a positive explicit
        extra_if_empty_ms authorizes further waiting. Hard deadline is measured
        from entry to this call. Newly arriving progress may wait until then.
        Use the same object to collect additional output after an early return.
        """
        if self.finished:
            raise RuntimeError("Status already delivered")
        if (
            any(type(a) is not int for a in (yield_ms, extra_if_empty_ms, max_bytes))
            or yield_ms <= 0
            or extra_if_empty_ms < 0
            or max_bytes <= 0
        ):
            raise ValueError("Invalid wait or output bound")
        start = time.monotonic_ns()
        end = start + yield_ms * 1_000_000
        extended = False
        remaining = max_bytes
        data = [bytearray(), bytearray()]

        def emit(reason):
            self.finished = reason == "exit"
            code = self.process.returncode if self.finished else None
            return Observation(
                reason,
                bytes(data[0]),
                bytes(data[1]),
                code,
                extended,
                time.monotonic_ns() - start,
            )

        with selectors.DefaultSelector() as sel:
            for pipe, idx in self.open.items():
                sel.register(pipe, selectors.EVENT_READ, idx)
            while True:
                if not self.open and self.process.poll() is not None:
                    return emit("exit")
                if cancel is not None and cancel.is_set():
                    return emit("cancel")
                if not remaining:
                    return emit("limit")
                now = time.monotonic_ns()
                if now >= end:
                    if not extended and extra_if_empty_ms and remaining == max_bytes:
                        end += extra_if_empty_ms * 1_000_000
                        extended = True
                        continue
                    return emit("timeout")
                wait = (end - now) / 1e9
                if cancel is not None:
                    wait = min(0.005, wait)
                if not self.open:
                    # A live child can close both streams before exiting.
                    time.sleep(min(wait, 0.001))
                    continue
                for key, _ in sel.select(min(wait, 60)):
                    try:
                        block = os.read(key.fd, min(remaining, 65536))
                    except BlockingIOError:
                        continue
                    if not block:
                        sel.unregister(key.fileobj)
                        del self.open[key.fileobj]
                    else:
                        data[key.data].extend(block)
                        remaining -= len(block)
                        if not remaining:
                            break

"""Lossless local transport experiment on bounded, non-secret transcript records.

This is an offline simulator. It has no network, tool or filesystem callbacks.
It requires a reliable total order, a common codec build, and fresh state
for each episode. Never share state between trust domains or tenants.
"""

import struct
import zlib

LIMIT = 16 << 20
HEADER = struct.Struct("!I")
CLOSE = 1 << 31
FINISH = 1 << 30
LENGTH = FINISH - 1


def equal(actual, expected):
    if actual != expected:
        raise ValueError("record mismatch")


def frame(payload):
    if len(payload) > 2 * LIMIT:
        raise ValueError("oversized packet")
    return HEADER.pack(len(payload)) + payload


def payload(packet):
    if len(packet) < HEADER.size or len(packet) > 2 * LIMIT + HEADER.size:
        raise ValueError("invalid packet size")
    n = HEADER.unpack_from(packet)[0]
    equal(n, len(packet) - HEADER.size)
    return packet[HEADER.size:]


def header(packet, close, finish):
    """Reserve two length bits for a direction close and an episode close."""
    if finish and not close:
        raise ValueError("missing direction close")
    size = HEADER.unpack_from(packet)[0]
    if size > LENGTH:
        raise ValueError("invalid length")
    bits = (CLOSE if close else 0) | (FINISH if finish else 0)
    return HEADER.pack(size | bits) + packet[HEADER.size:]


def unpack(packet):
    bits = HEADER.unpack_from(packet)[0]
    n = bits & LENGTH
    equal(n, len(packet) - HEADER.size)
    if bits & FINISH and not bits & CLOSE:
        raise ValueError("invalid flags")
    block = HEADER.pack(n) + packet[HEADER.size:]
    return block, bool(bits & CLOSE), bool(bits & FINISH)


class Sender:
    def __init__(self, kind, level=3):
        self.kind = kind
        if kind == "zstd":
            from compression import zstd
            self.enc = zstd.ZstdCompressor(level=level)
        elif kind == "deflate":
            self.enc = zlib.compressobj(6)
        else:
            raise ValueError("unknown encoder")
        self.done = False

    def emit(self, plain, end=False):
        if self.done or type(plain) is not bytes or not (0 < len(plain) <= LIMIT):
            raise ValueError("invalid plain record")
        if self.kind == "zstd":
            mode = self.enc.FLUSH_FRAME if end else self.enc.FLUSH_BLOCK
        else:
            mode = zlib.Z_FINISH if end else zlib.Z_SYNC_FLUSH
        self.done = end
        return frame(self.enc.compress(plain) + self.enc.flush(mode))


class Receiver:
    def __init__(self, kind):
        self.kind = kind
        if kind == "zstd":
            from compression import zstd
            self.dec = zstd.ZstdDecompressor()
        elif kind == "deflate":
            self.dec = zlib.decompressobj()
        else:
            raise ValueError("unknown decoder")

    def accept(self, packet, end=False):
        if self.dec.eof:
            raise ValueError("closed stream")
        result = self.dec.decompress(payload(packet), LIMIT + 1)
        if not (0 < len(result) <= LIMIT):
            raise ValueError("invalid expanded size")
        equal(self.dec.eof, end)
        equal(self.dec.unused_data, b"")
        if self.kind == "deflate":
            equal(self.dec.unconsumed_tail, b"")
        elif not end:
            equal(self.dec.needs_input, True)
        return result


class Peer:
    """Advance both local states on every record in the same total order."""

    def __init__(self, kind, level=3):
        self.writer = Sender(kind, level)
        self.reader = Receiver(kind)

    def send(self, plain, end=False):
        packet = self.writer.emit(plain, end)
        equal(self.reader.accept(packet, end), plain)
        return packet

    def receive(self, packet, end=False):
        plain = self.reader.accept(packet, end)
        equal(self.writer.emit(plain, end), packet)
        return plain


def exchange(records, policy, kind="zstd", level=3):
    """Yield the number of transmitted bytes per record incl. the four-byte header.

    records are tuples of (direction, body, end-of-direction, end-of-episode).
    The flags travel in the high bits of the length field. Each direction
    has a separate final marker charged as one byte of plain text. No
    early block knows it is the last response. The ordered application
    already identifies the sender. No direction bit is transmitted.
    """
    if policy == "joint":
        peers = (Peer(kind, level), Peer(kind, level))
    elif policy == "split":
        writers = (Sender(kind, level), Sender(kind, level))
        readers = (Receiver(kind), Receiver(kind))
    elif policy not in ("raw", "fresh"):
        raise ValueError("unknown policy")
    closed = set()
    for direction, data, final, end in records:
        if direction not in (0, 1) or direction in closed:
            raise ValueError("invalid direction")
        if final:
            closed.add(direction)
        equal(end, len(closed) == 2)
        if policy == "joint":
            packet = peers[direction].send(data, end)
        elif policy == "split":
            packet = writers[direction].emit(data, final)
        elif policy == "fresh":
            packet = Sender(kind, level).emit(data, True)
        else:
            packet = frame(data)
        transmitted = header(packet, final, end)
        block, final_flag, end_flag = unpack(transmitted)
        equal((final_flag, end_flag), (final, end))
        if policy == "joint":
            decoded = peers[1 - direction].receive(block, end_flag)
        elif policy == "split":
            decoded = readers[direction].accept(block, final_flag)
        elif policy == "fresh":
            decoded = Receiver(kind).accept(block, True)
        else:
            decoded = payload(block)
        equal(decoded, data)
        if final_flag:
            equal(decoded, b"\0")
        yield len(transmitted)
    equal(closed, {0, 1})


def chunks(turns, width=0):
    """Request and reply bytes. Include explicit, typed closing records."""
    if width < 0:
        raise ValueError("invalid reply chunk size")
    for prompt, reply in turns:
        if not prompt or not reply:
            raise ValueError("missing message")
        yield (0, prompt, False, False)
        step = width or len(reply)
        for start in range(0, len(reply), step):
            yield (1, reply[start:start + step], False, False)
    yield (0, b"\0", True, False)
    yield (1, b"\0", True, True)

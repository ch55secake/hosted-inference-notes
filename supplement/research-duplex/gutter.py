"""Byte reference implementation. Reproduce the display, never infer file addresses."""

import re
from struct import Struct

HEAD = Struct("!BIII")
NUM = re.compile(rb"^ {0,5}([1-9][0-9]{0,8})\t")
LIMIT = 16 << 20


def pack(raw):
    if type(raw) is not bytes or not 0 < len(raw) < LIMIT:
        raise ValueError("invalid original")
    best = (0, 0, 0)
    start = size = first = offset = 0
    for body in raw.split(b"\n")[:-1]:
        match = NUM.match(body)
        if match and match.end() == max(6, len(match[1])) + 1:
            number = int(match[1])
            if not size or first + size != number:
                start, first, size = offset, number, 0
            size += 1
            if size > best[0]:
                best = size, start, first
        else:
            size = 0
        offset += len(body) + 1
    count, begin, number = best
    if count < 4:
        return b"\0" + raw
    parts = raw[begin:].split(b"\n", count)
    folded = [line.split(b"\t", 1)[1] for line in parts[:-1]] + parts[-1:]
    return HEAD.pack(1, begin, number, count) + raw[:begin] + b"\n".join(folded)


def unpack(data):
    if type(data) is not bytes or not 1 < len(data) <= LIMIT:
        raise ValueError("invalid record")
    if data[0] == 0:
        return data[1:]
    if data[0] != 1 or len(data) < HEAD.size:
        raise ValueError("invalid prefix")
    _, begin, first, count = HEAD.unpack_from(data)
    body = data[HEAD.size :]
    if (
        begin > len(body)
        or (begin and body[begin - 1] != 10)
        or not (0 < first <= 1_000_000_000 - count)
        or count < 4
        or count > len(body) - begin
        or len(body) + 7 * count >= LIMIT
    ):
        raise ValueError("invalid run")
    rows = body[begin:].split(b"\n", count)
    if len(rows) != count + 1:
        raise ValueError("incomplete run")
    original = [b"%6d\t" % (first + i) + s for i, s in enumerate(rows[:-1])]
    result = body[:begin] + b"\n".join(original + rows[-1:])
    if len(result) >= LIMIT:
        raise ValueError("oversized output")
    return result

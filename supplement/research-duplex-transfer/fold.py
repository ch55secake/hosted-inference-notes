"""Post hoc response-side transform. Recheck the original replay in the same pass."""

import argparse
import hashlib
import json
import struct
import sys
import zlib
from pathlib import Path

import replay
import report

GUTTER = replay.LIB / "gutter.py"
EXPECTED = "f50ebd8e2f8792f41766d0f7b6143e467fc56f7fa6c42c3d982fec2c11ccf4e8"
if hashlib.sha256(GUTTER.read_bytes()).hexdigest() != EXPECTED:
    raise RuntimeError("Response transform changed")
import gutter

EXTENSION = (
    ("raw", 3, True),
    ("split", 3, True),
    ("joint", 3, True),
    ("split", 9, False),
    ("split", 9, True),
)


def independent(raw):
    """Use byte positions and lexical canonicality instead of a label regexp."""
    start = 0
    current = []
    best = []
    previous = 0
    while (end := raw.find(b"\n", start)) >= 0:
        tab = raw.find(b"\t", start, min(end, start + 10))
        label = raw[start:tab] if tab >= 0 else b""
        digits = label.lstrip(b" ")
        if (
            1 <= len(digits) <= 9
            and digits.isdigit()
            and digits[:1] != b"0"
            and label == digits.rjust(6, b" ")
        ):
            number = int(digits)
            if previous + 1 != number:
                if len(current) > len(best):
                    best = current
                current = []
            current.append((start, tab + 1, number))
            previous = number
        else:
            if len(current) > len(best):
                best = current
            current = []
            previous = 0
        start = end + 1
    if len(current) > len(best):
        best = current
    if len(best) < 4:
        return b"\0" + raw, 0
    begin, _, first = best[0]
    rebuilt = bytearray(struct.pack(">BIII", 1, begin, first, len(best)))
    last = 0
    for left, right, _ in best:
        rebuilt.extend(raw[last:left])
        last = right
    rebuilt.extend(raw[last:])
    return bytes(rebuilt), len(best)


def measure(triples, packed, policy, level, folded):
    """Restore each response after exchange verifies the received record."""
    totals = [0] * 8
    if not triples:
        return totals
    sent = []

    def records():
        for i, (tag, x, y) in enumerate(triples):
            for direction, source in enumerate((x, y)):
                data = packed[i] if folded and direction else source
                sent.append((tag, direction, data, source))
                yield direction, data, False, False
                assert not sent
        for d in range(2):
            sent.append((3, d, b"\0", b"\0"))
            yield d, b"\0", True, bool(d)
            assert not sent

    count = 0
    for charge in replay.duplex.exchange(records(), policy, "zstd", level):
        # exchange yields a cost only after decoded == data and all peer checks.
        assert len(sent) == 1
        tag, direction, data, source = sent.pop()
        delivered = gutter.unpack(data) if folded and tag != 3 and direction else data
        assert delivered == source
        totals[2 * tag + direction] += charge
        count += 1
    assert count == 2 * len(triples) + 2 and not sent
    return totals


def followup(row, expected):
    assert replay.replay(row) == list(expected)
    triples = [(t, x.encode(), y.encode()) for t, x, y in row[-1]]
    packed = []
    runs = [0] * 3
    lines = [0] * 3
    for t, _, y in triples:
        p = gutter.pack(y)
        check, n = independent(y)
        assert p == check
        runs[t] += n != 0
        lines[t] += n
        packed.append(p)
    arms = [measure(triples, packed, *arm) for arm in EXTENSION]
    return [expected.cohort, expected.ordinal, runs, lines, *arms]


def main(output):
    from compression import zstd

    if (
        sys.version_info[:3] != (3, 15, 3)
        or zstd.zstd_version != "1.6.0"
        or zlib.ZLIB_RUNTIME_VERSION != "1.2.12"
    ):
        raise SystemExit("Expected CPython 3.15.3, Zstandard 1.6.0 and zlib 1.2.12")
    original = {
        (r.cohort, r.ordinal): r for r in report.load(report.HERE / "ledger.jsonl")
    }
    extra = []
    for line in sys.stdin.buffer:
        row = json.loads(line)
        previous = original.pop(tuple(row[:2]))
        extra.append(followup(row, previous))
    assert not original
    with output.open("x", encoding="ascii") as out:
        for item in sorted(extra):
            out.write(json.dumps(item, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    if not __debug__:
        raise SystemExit("Enable assertions")
    main(parser.parse_args().output)

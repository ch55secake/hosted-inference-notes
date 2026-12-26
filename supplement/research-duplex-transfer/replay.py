"""Replay one episode at a time and retain only small integer tables."""

import argparse
import hashlib
import json
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIB = HERE.parent / "research-duplex"
DIGEST = "2d4f49d3d8e82d650209b11e5f1ac5ffb7670b486f358f755a140b3560f2d865"
if hashlib.sha256((LIB / "duplex.py").read_bytes()).hexdigest() != DIGEST:
    raise RuntimeError("Transport source changed")
sys.path.insert(0, str(LIB))
import duplex

ARMS = (
    ("raw", "zstd"),
    ("split", "zstd"),
    ("joint", "zstd"),
    ("split", "deflate"),
    ("joint", "deflate"),
)


def charge(pairs, tags, policy, kind):
    """Require one emitted packet per consumed input. The last two close the episode."""
    paid = [0] * 8
    if not pairs:
        return paid, None
    read = 0
    written = 0
    first = None

    def gated():
        nonlocal read
        for record in duplex.chunks(pairs):
            assert written == read
            read += 1
            yield record

    for size in duplex.exchange(gated(), policy, kind):
        i, direction = divmod(written, 2)
        if written == 0:
            first = size
        tag = tags[i] if i < len(tags) else 3
        paid[2 * tag + direction] += size
        written += 1
        assert written == read
    assert read == 2 * len(tags) + 2
    return paid, first


def replay(row):
    *indices, raw_pairs = row
    tags = [t for t, _, _ in raw_pairs]
    pairs = [(x.encode(), y.encode()) for _, x, y in raw_pairs]
    assert all(t in (0, 1, 2) for t in tags)
    counts = [tags.count(k) for k in range(3)]
    measured = [charge(pairs, tags, *arm) for arm in ARMS]
    assert measured[1][1] == measured[2][1] and measured[3][1] == measured[4][1]
    body = [0] * 8
    for tag, (x, y) in zip(tags, pairs, strict=True):
        body[2 * tag] += len(x) + 4
        body[2 * tag + 1] += len(y) + 4
    if pairs:
        body[6:] = [5, 5]
    assert measured[0][0] == body
    return [*indices, *counts, *(charges for charges, _ in measured)]


def main(dest, pilot):
    from compression import zstd

    if (
        sys.version_info[:3] != (3, 15, 3)
        or zstd.zstd_version != "1.6.0"
        or zlib.ZLIB_RUNTIME_VERSION != "1.2.12"
    ):
        raise SystemExit("Expected CPython 3.15.3, Zstandard 1.6.0 and zlib 1.2.12")
    data = [replay(json.loads(line)) for line in sys.stdin.buffer]
    per_file = 120 if pilot else 2500
    data.sort()
    assert [(r[0], r[1]) for r in data] == [
        (h, i) for h in range(2) for i in range(per_file)
    ]
    with dest.open("x", encoding="ascii") as output:
        for row in data:
            output.write(json.dumps(row, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger", type=Path)
    parser.add_argument("--pilot", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Enable assertions")
    main(args.ledger, args.pilot)

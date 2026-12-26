"""An exploratory setting and a single-writer check of the shared stream."""

import argparse
import json
import random
import sys
from time import perf_counter_ns

from duplex import chunks, exchange
from experiment import ARMS
from score import HERE, cluster, rows

AGAIN = {
    k: ARMS[k]
    for k in ("split", "split5", "split9", "fold_split", "fold_split9", "fold_joint")
}
AGAIN["fold_split5"] = (0, "split", "zstd", 5)
CHECK = HERE / "middle.jsonl"


def oracle(records):
    """Treat both directions as one ordered file. Check all bytes and packet lengths."""
    from compression import zstd

    enc = zstd.ZstdCompressor(level=3)
    dec = zstd.ZstdDecompressor()
    sizes = []
    for _, data, _, end in records:
        mode = enc.FLUSH_FRAME if end else enc.FLUSH_BLOCK
        wire = enc.compress(data) + enc.flush(mode)
        assert dec.decompress(wire) == data and dec.eof == end
        sizes.append(len(wire) + 4)
    return sizes


def trial(records, name):
    import gutter_native as native

    _, policy, kind, level = AGAIN[name]
    start = perf_counter_ns()
    if name.startswith("fold_"):
        compressed = [
            (d, native.pack(msg) if d == 0 and not f else msg, f, e)
            for d, msg, f, e in records
        ]
        sizes = list(exchange(compressed, policy, kind, level))
        for (d, msg, f, _), original in zip(compressed, records, strict=True):
            if not d and not f:
                assert native.unpack(msg) == original[1]
    else:
        sizes = list(exchange(records, policy, kind, level))
    elapsed = perf_counter_ns() - start
    if name == "fold_joint":
        assert sizes == oracle(compressed)
    return [sum(sizes[::2]), sum(sizes[1::2]), elapsed]


def acquire():
    for key in AGAIN:
        trial(list(chunks([(b"out", b"back")])), key)
    known = rows("test")
    for i, (line, item) in enumerate(zip(sys.stdin.buffer, known, strict=True)):
        repo, turns = json.loads(line)
        assert repo == item[0] and len(turns) == item[1]
        data = list(chunks([(x.encode(), y.encode()) for x, y in turns]))
        order = list(AGAIN)
        random.Random(f"261225/check/{i}").shuffle(order)
        measurements = {key: trial(data, key) for key in order}
        for key, val in measurements.items():
            if key in ARMS:
                assert val[:2] == item[-1][key][:2]
        print(
            json.dumps([measurements[key] for key in AGAIN], separators=(",", ":")),
            flush=True,
        )
        if (i + 1) % 500 == 0:
            print(i + 1, file=sys.stderr)


def score():
    known = rows("test")
    actual = list(map(json.loads, CHECK.read_bytes().splitlines()))
    totals = {key: [0, 0, 0] for key in AGAIN}
    pairs = {}
    for record, item in zip(actual, known, strict=True):
        credit = {}
        for key, costs in zip(AGAIN, record, strict=True):
            assert len(costs) == 3 and all(type(v) is int and v > 0 for v in costs)
            if key in ARMS:
                assert item[-1][key][:2] == costs[:2]
            else:
                assert costs[1] == item[-1]["split5"][1]
            totals[key] = [a + b for a, b in zip(totals[key], costs, strict=True)]
            credit[key] = sum(costs[:2])
        for a, b in (
            ("fold_joint", "fold_split5"),
            ("fold_split5", "split5"),
            ("fold_split", "split"),
            ("fold_split9", "split9"),
        ):
            p = pairs.setdefault(a + "-vs-" + b, {}).setdefault(item[0], [0, 0])
            p[0] += credit[a]
            p[1] += credit[b]
    return {
        "totals": totals,
        "paired": {key: cluster(list(x.values())) for key, x in pairs.items()},
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--measure", action="store_true")
    a = p.parse_args()
    if not __debug__:
        p.error("Enable assertions")
    if a.measure:
        acquire()
    else:
        print(json.dumps(score(), sort_keys=True, indent=2))

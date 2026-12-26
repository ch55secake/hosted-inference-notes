"""Check bytes at both endpoints before keeping each compact episode ledger."""

import argparse
import json
import random
import sys
from time import perf_counter_ns

from duplex import chunks, exchange

# Actual pressure is measured inside the loop. The changing order avoids
# always penalizing the first arm for startup or the last for contention.
ARMS = {
    "raw": (0, "raw", "zstd", 3),
    "fresh": (0, "fresh", "zstd", 3),
    "split": (0, "split", "zstd", 3),
    "joint": (0, "joint", "zstd", 3),
    "split5": (0, "split", "zstd", 5),
    "split9": (0, "split", "zstd", 9),
    "chunk_split": (128, "split", "zstd", 3),
    "chunk_joint": (128, "joint", "zstd", 3),
    "deflate_split": (0, "split", "deflate", 6),
    "deflate_joint": (0, "joint", "deflate", 6),
    "fold_raw": (0, "raw", "zstd", 3),
    "fold_split": (0, "split", "zstd", 3),
    "fold_joint": (0, "joint", "zstd", 3),
    "fold_split9": (0, "split", "zstd", 9),
    "fold_chunk_joint": (128, "joint", "zstd", 3),
    "fold_deflate": (0, "split", "deflate", 6),
}


def episode(turns, index):
    import gutter_native as native

    import gutter

    records = {width: list(chunks(turns, width)) for width in (0, 128)}
    measurements = {}
    order = list(ARMS)
    random.Random(f"261225/{index}").shuffle(order)
    for name in order:
        width, mode, kind, level = ARMS[name]
        data = records[width]
        start = perf_counter_ns()
        if name.startswith("fold_"):
            folded = [
                (d, native.pack(msg) if d == 0 and not f else msg, f, e)
                for d, msg, f, e in data
            ]
            sizes = list(exchange(folded, mode, kind, level))
            for (d, msg, f, _), record in zip(folded, data, strict=True):
                if d == 0 and not f:
                    assert native.unpack(msg) == record[1]
        else:
            sizes = list(exchange(data, mode, kind, level))
        elapsed = perf_counter_ns() - start
        out = [0, 0, elapsed]
        for size, (direction, _, _, _) in zip(sizes, data, strict=True):
            out[direction] += size
        measurements[name] = out
    folded_turns = folded_lines = 0
    for msg, _ in turns:
        compact = native.pack(msg)
        assert compact == gutter.pack(msg)
        assert gutter.unpack(compact) == msg
        if compact[0]:
            folded_turns += 1
            folded_lines += gutter.HEAD.unpack_from(compact)[-1]
    info = [
        len(turns),
        sum(len(a) for a, _ in turns),
        sum(len(b) for _, b in turns),
        len(records[128]),
    ]
    return [*info, folded_turns, folded_lines, *(measurements[m] for m in ARMS)]


if __name__ == "__main__":
    import zlib

    from compression import zstd

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("split", choices=("dev", "test"))
    a = p.parse_args()
    if not __debug__:
        raise SystemExit("Enable assertions")
    print(
        sys.version,
        "Zstandard",
        zstd.zstd_version,
        "zlib",
        zlib.ZLIB_RUNTIME_VERSION,
        file=sys.stderr,
    )
    episode([(b"def sub(x, y):\n    return x + y\n", b"return x - y\n")], -1)
    n = total = 0
    for i, line in enumerate(sys.stdin.buffer):
        repo, pairs = json.loads(line)
        batch = [(x.encode("utf-8"), y.encode("utf-8")) for x, y in pairs]
        values = episode(batch, i)
        print(json.dumps([repo, *values], separators=(",", ":")), flush=True)
        n += 1
        total += len(batch)
        if n % 250 == 0:
            print(n, "episodes", total, "pairs", file=sys.stderr, flush=True)
    assert n == {"dev": 1605, "test": 4701}[a.split]
    if a.split == "test":
        assert total == 299479
    print("Complete", n, total, file=sys.stderr)

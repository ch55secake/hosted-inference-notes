"""Offline analysis of the paired transmission ledger. No archive access required."""

import argparse
import json
from collections import defaultdict
from math import fsum, sqrt
from pathlib import Path

from experiment import ARMS

HERE = Path(__file__).resolve().parent
GROUPS = {"dev": (1605, 350, 107232), "test": (4701, 1473, 299479)}
CONTRASTS = (
    ("joint", "split"),
    ("joint", "fresh"),
    ("joint", "raw"),
    ("joint", "split5"),
    ("joint", "split9"),
    ("chunk_joint", "chunk_split"),
    ("deflate_joint", "deflate_split"),
    ("joint", "deflate_split"),
    ("fold_split", "split"),
    ("fold_split", "split5"),
    ("fold_split", "split9"),
    ("fold_joint", "fold_split"),
    ("fold_joint", "split9"),
    ("fold_joint", "joint"),
    ("fold_chunk_joint", "chunk_split"),
    ("fold_deflate", "deflate_split"),
    ("fold_split9", "split9"),
    ("fold_raw", "raw"),
    ("fold_joint", "fold_split9"),
)


def rows(split):
    path = HERE / f"{split}.jsonl"
    old = HERE.parent / "research-draft" / f"events-{split}.jsonl"
    data = []
    repos = {}
    for prior, row in zip(
        old.read_bytes().splitlines(), path.read_bytes().splitlines(), strict=True
    ):
        assert set(row) <= set(b"0123456789[],")
        repo, _, calls, *_ = json.loads(prior)
        ix, n, up, down, chunks, hits, lines, *methods = json.loads(row)
        assert 0 <= hits <= n and 4 * hits <= lines
        assert n == calls and ix == repos.setdefault(repo, len(repos))
        assert min(n, up, down) > 0
        assert 2 * n + 2 <= chunks <= 2 * n + 2 + down // 128
        record = dict(zip(ARMS, methods, strict=True))
        for a, b, t in record.values():
            assert a > 0 and b > 0 and t > 0
        assert record["raw"][:2] == [v + 4 * (n + 1) + 1 for v in (up, down)]
        assert record["split"][0] == record["chunk_split"][0]
        assert record["raw"][1] == record["fold_raw"][1]
        for a, b in (
            ("fold_split", "split"),
            ("fold_deflate", "deflate_split"),
            ("fold_split9", "split9"),
        ):
            assert record[a][1] == record[b][1]
        removed = record["raw"][0] + n + 12 * hits - record["fold_raw"][0]
        assert 7 * lines <= removed <= 10 * lines
        data.append((ix, n, up, down, chunks, hits, lines, record))
    assert (len(data), len(repos), sum(r[1] for r in data)) == GROUPS[split]
    return data


def saved(x, y):
    return 100 * (y - x) / y


def cluster(pairs):
    """Paired delete-one-repository jackknife on the ratio of sums."""
    m = len(pairs)
    assert m >= 2
    a = sum(x for x, _ in pairs)
    b = sum(y for _, y in pairs)
    point = saved(a, b)
    values = [saved(a - x, b - y) for x, y in pairs]
    mean = fsum(values) / m
    se = sqrt((m - 1) / m * fsum((x - mean) ** 2 for x in values))
    return {
        "point": point,
        "se": se,
        "ci95": [point - 1.96 * se, point + 1.96 * se],
        "omit_one": [min(values), max(values)],
    }


def contrast(data, totals, new, old):
    a, b = totals[new], totals[old]
    table = defaultdict(lambda: [0, 0])
    shorter = longer = 0
    for repo, *_, d in data:
        x, y = sum(d[new][:2]), sum(d[old][:2])
        shorter += x < y
        longer += x > y
        table[repo][0] += x
        table[repo][1] += y
    paired = list(table.values())
    delta = b["bytes"] - a["bytes"]
    extra = a["ns"] - b["ns"]
    report = cluster(paired)
    assert report["point"] == saved(a["bytes"], b["bytes"])
    return {
        "saved_bytes": delta,
        "saved_pct": report,
        "request_pct": saved(a["request"], b["request"]),
        "answer_pct": saved(a["answer"], b["answer"]),
        "shorter": shorter,
        "longer": longer,
        "shorter_repos": sum(x < y for x, y in paired),
        "longer_repos": sum(x > y for x, y in paired),
        "extra_ns": extra,
        "crossover_mbps": 8000 * delta / extra if extra * delta > 0 else None,
        "serial_seconds_saved": {
            str(rate): (8000 * delta / rate - extra) / 1e9 for rate in (1, 10, 100)
        },
    }


def score(split):
    data = rows(split)
    totals = {}
    for k in ARMS:
        up, down, elapsed = [sum(r[-1][k][j] for r in data) for j in range(3)]
        totals[k] = {"request": up, "answer": down, "bytes": up + down, "ns": elapsed}
    paired = {a + "-vs-" + b: contrast(data, totals, a, b) for a, b in CONTRASTS}
    main = paired["joint-vs-split"]
    return {
        "split": split,
        "issues": len(data),
        "repositories": len({r[0] for r in data}),
        "pairs": sum(r[1] for r in data),
        "raw_request": sum(r[2] for r in data),
        "raw_reply": sum(r[3] for r in data),
        "chunks": sum(r[4] for r in data),
        "folded": sum(r[5] for r in data),
        "folded_lines": sum(r[6] for r in data),
        "totals": totals,
        "paired": paired,
        "equal_level_favorable": main["saved_pct"]["ci95"][0] > 0,
        "favorable": paired["fold_joint-vs-split9"]["saved_pct"]["ci95"][0] > 0,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", choices=GROUPS)
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Enable assertions")
    print(json.dumps(score(args.split), indent=2, sort_keys=True))

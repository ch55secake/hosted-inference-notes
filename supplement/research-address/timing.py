"""Exploratory paired time ratios. Same 96 files and raw calls as score.py."""

import json
import random
import sys
from pathlib import Path
from statistics import median

from score import ARMS, DRAWS, manifest


def compare(records, names):
    first, second = names
    fields = ("ms", "input", "output")
    a, b = ([r[arm]["ms"] for r in records] for arm in names)
    pairs = [(x, y) for x, y in zip(a, b, strict=True)]

    def change(rows):
        x, y = zip(*rows)
        return 100 * (1 - sum(x) / sum(y))

    rng = random.Random(122596)
    dist = sorted(change(rng.choices(pairs, k=len(pairs))) for _ in range(DRAWS))
    return {
        "faster": sum(x < y for x, y in pairs),
        "slower": sum(x > y for x, y in pairs),
        "duration_reduction_pct": change(pairs),
        "interval95_pct": [dist[249], dist[9749]],
        "median_pair_reduction_ms": median(y - x for x, y in pairs),
        "totals": {
            arm: {
                field: round(sum(row[arm][field] for row in records), 3)
                for field in fields
            }
            for arm in (first, second)
        },
    }


def audit(source):
    data = {k: {} for k in manifest()}
    order = {}
    for ix, line in enumerate(source.read_text().splitlines()):
        row = json.loads(line)
        key, mode = row["key"], row["mode"]
        assert mode not in data[key] and mode in ARMS and row["ms"] > 0
        order.setdefault(key, ix // 3)
        assert order[key] == ix // 3
        data[key][mode] = row
    assert len(set(order.values())) == len(data)
    assert all(set(d) == set(ARMS) for d in data.values())
    report = {}
    for pair in (("after", "before"), ("compact", "before"), ("compact", "after")):
        report["-".join(pair)] = compare(list(data.values()), pair)
    return report


if __name__ == "__main__":
    print(json.dumps(audit(Path(sys.argv[1])), indent=2))

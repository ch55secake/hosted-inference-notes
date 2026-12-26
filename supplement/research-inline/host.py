"""Verify the balanced synthetic benchmark and summarize paired results."""

import json
from pathlib import Path
from random import Random
from statistics import median

from bench import CONDITIONS, MODES, SEED, WARM, N

HERE = Path(__file__).resolve().parent


def summarize(timing):
    rng = Random(SEED)
    result = {}
    assert set(timing) == set(CONDITIONS)
    for c in CONDITIONS:
        blocks = timing[c]
        assert len(blocks) == N
        for number in range(-WARM, N):
            order = list(range(len(MODES)))
            rng.shuffle(order)
            if number >= 0:
                assert blocks[number][0] == order
        measurements = {}
        comparisons = {}
        for idx, m in enumerate(MODES):
            rows = [row[idx] for _, row in blocks]
            assert all(0 < first <= ordered <= end for first, ordered, end, *_ in rows)
            calls, loads, traffic = rows[0][3:]
            assert all(row[3:] == [calls, loads, traffic] for row in rows)
            if m in ("direct", "resident"):
                assert calls == traffic == 0
            else:
                assert traffic > 0
                if m in ("vector", "shared", "fanout"):
                    assert calls == 1
                if m in ("parallel", "pipeline", "serial"):
                    assert calls == 8
                if m == "path":
                    assert calls == (2 if c == "mixed" else 1)
                if m == "whole":
                    assert calls == {"slices": 8, "mixed": 5}.get(c, 1)
            expected = 8
            if m in ("resident", "path", "shared", "fanout"):
                expected = {"slices": 1, "mixed": 5}.get(c, 8)
            assert loads == expected
            by_method = {
                "transport_requests": calls,
                "file_loads": loads,
                "bytes": traffic,
            }
            paired = {}
            for j, key in enumerate(("first", "in_order", "all")):
                samples = [row[j] for row in rows]
                deltas = sorted(
                    row[idx][j] - row[MODES.index("shared")][j] for _, row in blocks
                )
                by_method[key + "_ns"] = median(samples)
                by_method[key + "_p95_ns"] = sorted(samples)[45]
                paired[key] = {
                    "median_ns": median(deltas),
                    "p05_ns": deltas[2],
                    "p95_ns": deltas[45],
                    "shared_faster": sum(x > 0 for x in deltas),
                }
            measurements[m] = by_method
            comparisons[m] = paired
        result[c] = {"methods": measurements, "relative_to_shared": comparisons}
    return result


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    print(
        json.dumps(
            summarize(json.loads((HERE / "timing.json").read_bytes())),
            sort_keys=True,
            indent=2,
        )
    )

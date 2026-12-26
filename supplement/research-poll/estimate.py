"""Clustered uncertainty summaries for the fixed waiting rules."""

import argparse
import json
from collections import Counter
from random import Random

from measure import HERE, PANELS, TIMES


def percent(a, b):
    return 100 * a / b if b else None


def interval(rows, num, den):
    x = [(v[num], v[den]) for v in rows]
    sums = list(map(sum, zip(*x, strict=True)))

    def point(draw):
        return percent(*map(sum, zip(*draw, strict=True)))

    rng = Random(312026)
    values = [point(rng.choices(x, k=len(x))) for _ in range(10000)]
    ranked = sorted(q for q in values if q is not None)
    loo = [percent(sums[0] - a, sums[1] - b) for a, b in x]
    return {
        "value": point(x),
        "undefined": len(values) - len(ranked),
        "ci95": None if None in values else [ranked[249], ranked[9749]],
        "delete_one": None if None in loo else [min(loo), max(loo)],
    }


def analyze(panel, observations):
    nat = panel.startswith("native-")
    expected = {"dev": 11, "test": 40, "native-dev": 3, "native-test": 47}
    assert len(observations) == expected[panel]
    for row in observations:
        assert row["sessions"] == (3 if nat else 5)
        assert all(type(v) is int and v >= 0 for v in row.values())
    rows = list(map(Counter, observations))
    totals = sum(rows, Counter())
    valid = not nat or (
        totals["calls"] == totals["usage_records"] == totals["usage_distinct"]
        and totals["irregular"] == totals["bad_usage_id"] == totals["leftover"] == 0
    )
    if not nat:
        assert totals["calls"] == {"test": 9612, "dev": 3509}[panel]
    result = {"tasks": len(rows), "counts": dict(totals), "valid_calls": valid}
    for prefix in ["relaxed"] if nat else ["sole", "relaxed", "speaking"]:
        stats = {}
        for obs in [*rows, totals]:
            assert obs["empty"] <= obs["writes"]
            assert obs["solo_poll"] <= obs["empty"]
            assert (
                obs["relaxed_eligible"] == obs["silent_launch"] <= obs["running_launch"]
            )
            assert obs["sole_exit"] <= obs["relaxed_exit"]
            assert obs["sole_eligible"] <= obs["silent_launch"]
            assert (
                obs["sole_eligible"] + obs["speaking_eligible"] <= obs["running_launch"]
            )
            base = prefix + "_"
            assert obs[base + "hit_sessions"] <= obs["sessions"]
            assert (
                obs[base + "eligible"]
                >= obs[base + "aligned"]
                >= obs[base + "compatible"]
            )
            assert obs[base + "compatible"] == sum(
                obs[base + k] for k in ("exit", "active", "unknown")
            )
            assert (
                obs[base + "exit"]
                <= obs[base + "chain_exits"]
                <= obs[base + "chain_exit_polls"]
                <= obs[base + "chain_polls"]
            )
            hist = [obs[base + f"within_{s}"] for s in TIMES] + [obs[base + "exit"]]
            assert hist == sorted(hist)
        for key in (
            "eligible",
            "aligned",
            "compatible",
            "exit",
            "active",
            "unknown",
            "zero",
            "same_yield",
            "clock_missing",
            "hit_sessions",
            "chain_polls",
            "chain_exits",
            "chain_exit_polls",
        ):
            stats[key] = totals[prefix + "_" + key]
        stats["hit_tasks"] = sum(bool(row[prefix + "_exit"]) for row in rows)
        stats["maximum_task"] = max(row[prefix + "_exit"] for row in rows)
        stats["horizons"] = {
            str(t): totals[prefix + "_within_" + str(t)] for t in TIMES
        }
        stats["seconds_at_risk_10"] = 10 * (stats["eligible"] - stats["horizons"]["10"])
        stats["exit_per_eligible"] = interval(
            rows, prefix + "_exit", prefix + "_eligible"
        )
        if valid:
            stats["per_call"] = interval(rows, prefix + "_exit", "calls")
            stats["ten_per_call"] = interval(rows, prefix + "_within_10", "calls")
        result[prefix] = stats
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=PANELS)
    parser.add_argument("--input", type=str)
    args = parser.parse_args()
    if not __debug__:
        parser.error("Enable assertions")
    path = args.input or (HERE / (args.panel + ".json"))
    with open(path) as f:
        rows = json.load(f)
    print(
        json.dumps(analyze(args.panel, rows), sort_keys=True, indent=2, allow_nan=False)
    )

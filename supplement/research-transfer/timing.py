"""Reproduce the time and gate amendment without a monetary conversion."""

import argparse
import json
from collections import Counter
from decimal import Decimal
from itertools import product
from pathlib import Path
from random import Random

from project import HERE, digest, encode, frozen, require

PIN = "f850ece58804dc7838df09d1caf132942426d9a7d56bbed38cb39ea8089b07ff"
MEASURES = ("time_cs", "output_tokens", "total_tokens")
COUNT = 10_000
SEED = 261230


def read(path):
    raw = (path / "timing-selected.jsonl").read_bytes()
    require(digest(raw) == PIN, "numeric source differs")
    grouped = {c: {"S": [], "A": []} for c in frozen()}
    for record in map(json.loads, raw.splitlines()):
        choices = grouped[record["case"]][record["code"]]
        require(record["attempt"] == len(choices) + 1, "wrong slot order")
        seconds = record["solve_seconds_decimal"]
        if seconds is not None:
            raw_time = Decimal(seconds) * 100
            require(raw_time == int(raw_time), "unexpected sub-centisecond timestamp")
            record["time_cs"] = int(raw_time)
        else:
            record["time_cs"] = None
        choices.append(record)
    require(
        all(len(group) == 3 for case in grouped.values() for group in case.values()),
        "missing attempts",
    )
    return list(grouped.values())


def product_policy(x, y, flag, fields):
    """Independent calculation from marginal counts on one case, with replacement across systems."""
    stop = sum(a[flag] for a in x)
    more = len(x) - stop
    k = len(x) * len(y)
    wins = sum(a["reward"] for a in x if a[flag]) * len(y) + more * sum(
        b["reward"] for b in y
    )
    available = k - sum(1 - a["reward"] for a in x) * sum(1 - b["reward"] for b in y)
    return {
        "pairs": k,
        "wins": wins,
        "misses": available - wins,
        "attempts": k + more * len(y),
        **{
            f: sum(a[f] for a in x) * len(y) + more * sum(b[f] for b in y)
            for f in fields
        },
    }


def by_case(case, order, flag, fields=MEASURES, aligned=False):
    first = case[order[0]]
    second = case[order[1]] if len(order) > 1 else [None]
    same = first is second
    require(not aligned or (not same and len(order) == 2), "bad alignment")
    result = {
        "pairs": 0,
        "wins": 0,
        "misses": 0,
        "attempts": 0,
        **dict.fromkeys(fields, 0),
    }
    for (i, x), (j, y) in product(enumerate(first), enumerate(second)):
        if (same and i == j) or (aligned and i != j):
            continue
        stop = y is None or x[flag]
        chosen = x if stop else y
        win = chosen["reward"]
        possible = max(x["reward"], y["reward"] if y else 0)
        result["pairs"] += 1
        result["wins"] += win
        result["misses"] += possible - win
        result["attempts"] += 1 if stop else 2
        for col in fields:
            result[col] += x[col] + (0 if stop else y[col])
        if flag == "reward":
            require(win == possible, "incorrect pass union")
    if len(order) == 2 and not same and not aligned:
        require(
            result == product_policy(first, second, flag, fields),
            "marginal formula failed",
        )
    return result


def aggregate(values):
    require(len({v["pairs"] for v in values}) == 1, "case weighting")
    sums = {key: sum(row[key] for row in values) for key in values[0]}
    n = sums["pairs"]
    return {
        "raw_sums": sums,
        "pass_fraction": sums["wins"] / n,
        "missed_fraction": sums["misses"] / n,
        "mean_attempts": sums["attempts"] / n,
        "mean_solve_seconds": sums["time_cs"] / (n * 100)
        if "time_cs" in sums
        else None,
        "seconds_per_success": sums["time_cs"] / (100 * sums["wins"])
        if sums["wins"] and "time_cs" in sums
        else None,
        **{
            "mean_" + key: sums[key] / n if key in sums else None
            for key in ("output_tokens", "total_tokens")
        },
    }


def reduction(x, y):
    return 100 * (y - x) / y if y else None


def interval(name, data):
    values = sorted(x for x in data if x is not None)
    bad = len(data) - len(values)
    require(len(data) == COUNT, "bad resampling")
    return {
        name: {
            "ci95": [values[249], values[9749]] if not bad else None,
            "undefined": bad,
        }
    }


def timing_contrast(left, right):
    if "time_cs" not in left:
        return None
    ltime, rtime = left["time_cs"], right["time_cs"]
    return {
        "mean_time_reduction_percent": reduction(ltime, rtime),
        "reverse_mean_time_reduction_percent": reduction(rtime, ltime),
        "time_per_success_reduction_percent": reduction(
            ltime * right["wins"], rtime * left["wins"]
        )
        if right["wins"]
        else None,
    }


def uncertainty(values):
    require(
        all(
            a["wins"] == b["wins"] and a["misses"] == b["misses"] == 0
            for a, b in values
        ),
        "inconsistent success",
    )
    if not all("time_cs" in a and "time_cs" in b for a, b in values):
        return None
    rows = [(a["time_cs"], b["time_cs"], a["wins"]) for a, b in values]
    a = sum(row[0] for row in rows)
    b = sum(row[1] for row in rows)
    leave = [reduction(a - x, b - y) for x, y, _ in rows]
    rev_leave = [reduction(b - y, a - x) for x, y, _ in rows]
    signs = Counter(
        "lower" if x < y else "higher" if x > y else "equal" for x, y, _ in rows
    )
    forward, back, per_success = [], [], []
    random = Random(SEED)
    for _ in range(COUNT):
        samples = random.choices(rows, k=len(rows))
        sa, other, wins = [sum(col) for col in zip(*samples, strict=True)]
        forward.append(reduction(sa, other))
        back.append(reduction(other, sa))
        per_success.append(reduction(sa, other) if wins else None)
    ci = {
        **interval("primary", forward),
        **interval("reverse", back),
        **interval("per_success", per_success),
    }
    limits = ci["primary"]["ci95"]
    return {
        "paired_draws": COUNT,
        "seed": SEED,
        "intervals_percent": ci,
        "interval_excludes_zero": bool(limits and (limits[0] > 0 or limits[1] < 0)),
        "leave_one_out_percent_range": [min(leave), max(leave)]
        if None not in leave
        else None,
        "reverse_leave_one_out_percent_range": [min(rev_leave), max(rev_leave)]
        if None not in rev_leave
        else None,
        "undefined_leave_one_out": leave.count(None),
        "case_time_signs_sonnet_first": dict(signs),
        "pairwise_success_mismatches": 0,
    }


def evaluate(cases):
    rows = {s: [x for g in cases for x in g[s]] for s in ("S", "A")}
    coverage = {
        s: {k: sum(x[k] is not None for x in rows[s]) for k in (*MEASURES, "submitted")}
        for s in ("S", "A")
    }
    names = {
        s: [
            json.loads(v)
            for v in sorted(
                {
                    encode(
                        {
                            k: x[k]
                            for k in (
                                "model",
                                "requested_model",
                                "resolved_model",
                                "harness",
                                "harness_version",
                            )
                        }
                    )
                    for x in records
                }
            )
        ]
        for s, records in rows.items()
    }
    fields = [k for k in MEASURES if all(coverage[s][k] == len(rows[s]) for s in rows)]
    summary = {
        "case_count": len(cases),
        "slots": sum(map(len, rows.values())),
        "selected_sha256": PIN,
        "coverage": coverage,
        "identities": names,
    }
    for gate in ("reward", "submitted"):
        if gate == "submitted" and any(coverage[s][gate] != len(rows[s]) for s in rows):
            summary[gate] = None
            continue
        orders = {
            order: [by_case(g, order, gate, fields) for g in cases]
            for order in ("S", "A", "SA", "AS", "SS", "AA")
        }
        result = {k: aggregate(values) for k, values in orders.items()}
        result["contrast"] = timing_contrast(
            result["SA"]["raw_sums"], result["AS"]["raw_sums"]
        )
        result["aligned"] = {
            k: aggregate([by_case(g, k, gate, fields, True) for g in cases])
            for k in ("SA", "AS")
        }
        result["aligned"]["contrast"] = timing_contrast(
            result["aligned"]["SA"]["raw_sums"], result["aligned"]["AS"]["raw_sums"]
        )
        if gate == "reward":
            result["uncertainty"] = uncertainty(
                list(zip(orders["SA"], orders["AS"], strict=True))
            )
        summary[gate] = result
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("local", type=Path)
    args = parser.parse_args()
    result = evaluate(read(args.local))
    payload = (
        json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"
    ).encode()
    (args.local / "timing.json").write_bytes(payload)
    if (HERE / "timing.json").exists():
        require(payload == (HERE / "timing.json").read_bytes(), "timing result differs")
    print(encode(result["reward"]["uncertainty"]))
    print(encode(result["reward"]["contrast"]))


if __name__ == "__main__":
    main()

"""Evaluate the frozen Zero2Repo two-attempt transfer on a local numeric projection."""

import argparse
import json
from collections import Counter
from decimal import Decimal
from itertools import permutations, product
from pathlib import Path
from random import Random

from project import HERE, digest, frozen, require

ROWS_SHA256 = "acee0ebecb5d8179e898de63c370189f4b437abf2071a7a2bed3c9c6ca327ff6"
DRAWS = 10_000
SEED = 261230
COSTS = ("spend", "long", "time_cs", "output_tokens")
METRICS = (*COSTS, "wins", "attempts", "misses")
ORDERS = ("S", "O", "SS", "OO", "SO", "OS")


def read(root):
    body = (root / "selected.jsonl").read_bytes()
    require(digest(body) == ROWS_SHA256, "wrong local projection")
    grouped = {name: {"S": [], "O": []} for name in frozen()}
    for x in map(json.loads, body.splitlines()):
        choices = grouped[x["case"]][x["code"]]
        require(x["attempt"] == len(choices) + 1, "slot order")
        raw = Decimal(x["solve_seconds_decimal"]) * 100
        require(raw == int(raw), "time finer than centiseconds")
        x["time_cs"] = int(raw)
        choices.append(x)
    require(
        all(len(g[s]) == 3 for g in grouped.values() for s in ("S", "O")),
        "case missing slots",
    )
    return grouped


def pair(a, b=None, flag="reward"):
    fallback = b is not None and not a[flag]
    success = b["reward"] if fallback else a["reward"]
    attainable = max(a["reward"], b["reward"] if b else 0)
    return {
        "wins": success,
        "misses": attainable - success,
        "attempts": 1 + int(fallback),
        **{k: a[k] + (b[k] if fallback else 0) for k in COSTS},
    }


def formula(first, second, flag, same):
    """Aggregate by the number of rejections. Subtract diagonal terms for repeats."""
    # This path has no pair enumeration.
    rejected = [a for a in first if not a[flag]]
    copies = len(second) - int(same)
    total = len(first) * copies

    def next_sum(key):
        return len(rejected) * sum(b[key] for b in second) - (
            sum(a[key] for a in rejected) if same else 0
        )

    wins = copies * sum(a["reward"] for a in first if a[flag]) + next_sum("reward")
    both_fail = sum(not x["reward"] for x in first) * (
        sum(not x["reward"] for x in second) - int(same)
    )
    return {
        "pairs": total,
        "wins": wins,
        "misses": total - both_fail - wins,
        "attempts": total + len(rejected) * copies,
        **{k: copies * sum(a[k] for a in first) + next_sum(k) for k in COSTS},
    }


def sequence(case, order, flag="reward", aligned=False):
    first = case[order[0]]
    if len(order) == 1:
        choices = [pair(a) for a in first]
    else:
        second = case[order[1]]
        same = order[0] == order[1]
        if aligned:
            require(not same, "undefined diagonal repeat")
            pairs = zip(first, second, strict=True)
        elif same:
            pairs = permutations(first, 2)
        else:
            pairs = product(first, second)
        choices = []
        for a, b in pairs:
            trial = pair(a, b, flag)
            if flag == "reward":
                require(
                    trial["wins"]
                    == pair(b, a, flag)["wins"]
                    == max(a["reward"], b["reward"]),
                    "pairwise grade mismatch",
                )
            choices.append(trial)
    totals = {"pairs": len(choices), **{k: sum(p[k] for p in choices) for k in METRICS}}
    if len(order) > 1 and not aligned:
        require(
            totals == formula(first, second, flag, same),
            "product arithmetic disagreement",
        )
    return totals


def ratio(n, d):
    return n / d if d else None


def decrease(a, b):
    return 100 * (b - a) / b if b else None


def aggregate(items):
    sums = {k: sum(c[k] for c in items) for k in ("pairs", *METRICS)}
    require(len({c["pairs"] for c in items}) == 1, "uneven case weights")
    pairs = sums["pairs"]
    wins = sums["wins"]
    return {
        "raw_sums": sums,
        "pass_fraction": wins / pairs,
        "missed_fraction": sums["misses"] / pairs,
        "mean_attempts": sums["attempts"] / pairs,
        "mean_usd": sums["spend"] / (10**9 * pairs),
        "mean_long_usd": sums["long"] / (10**9 * pairs),
        "mean_solve_seconds": sums["time_cs"] / (100 * pairs),
        "mean_output_tokens": sums["output_tokens"] / pairs,
        "usd_per_success": ratio(sums["spend"], 10**9 * wins),
        "long_usd_per_success": ratio(sums["long"], 10**9 * wins),
        "seconds_per_success": ratio(sums["time_cs"], 100 * wins),
    }


def ci(values):
    missing = sum(v is None for v in values)
    require(len(values) == DRAWS, "bootstrap length")
    if missing:
        return {"undefined": missing, "ci95": None}
    ordered = sorted(values)
    return {"undefined": 0, "ci95": [ordered[249], ordered[9749]]}


def contrast(a, b):
    return {
        k: decrease(a[k] * b["wins"], b[k] * a["wins"]) if b["wins"] else None
        for k in COSTS
    }


def reliable_intervals(pairs):
    """Resample complete cases. Use the common pass denominator only if nonzero."""
    raw = [(a["wins"], *(v[k] for k in COSTS for v in (a, b))) for a, b in pairs]
    require(all(a["wins"] == b["wins"] for a, b in pairs), "unequal oracle passes")
    bands = {k: [] for k in COSTS}
    rng = Random(SEED)
    for _ in range(DRAWS):
        draws = rng.choices(raw, k=len(raw))
        totals = list(map(sum, zip(*draws, strict=True)))
        for i, key in enumerate(COSTS):
            delta = (
                decrease(totals[1 + 2 * i], totals[2 + 2 * i]) if totals[0] else None
            )
            bands[key].append(delta)
    return {k: ci(values) for k, values in bands.items()}


def primary(case_groups):
    pairs = [(sequence(c, "SO"), sequence(c, "OS")) for c in case_groups]
    gross = {k: sum(x[k] for x, _ in pairs) for k in ("wins", *COSTS)}
    reverse = {k: sum(x[k] for _, x in pairs) for k in ("wins", *COSTS)}
    require(gross["wins"] == reverse["wins"], "different aggregate pass count")
    observed = contrast(gross, reverse)
    bands = reliable_intervals(pairs)
    counts = Counter(
        "lower"
        if a["spend"] < b["spend"]
        else "higher"
        if a["spend"] > b["spend"]
        else "equal"
        for a, b in pairs
    )
    leave = [
        decrease(gross["spend"] - a["spend"], reverse["spend"] - b["spend"])
        if gross["wins"] > a["wins"]
        else None
        for a, b in pairs
    ]
    interval = bands["spend"]["ci95"]
    return {
        "percent_reduction_per_success": observed,
        "percent_intervals": bands,
        "leave_one_out_percent_range": [min(leave), max(leave)]
        if None not in leave
        else None,
        "undefined_leave_one_out": leave.count(None),
        "case_cost_signs_sonnet_first": dict(counts),
        "pairwise_outcome_disagreements": 0,
        "strictly_positive_lower_endpoint": bool(interval and interval[0] > 0),
        "point_above_ten_percent": observed["spend"] is not None
        and observed["spend"] > 10,
        "lower_above_ten_percent": bool(interval and interval[0] > 10),
    }


def evaluate(grouped):
    groups = list(grouped.values())
    result = {
        "case_count": len(groups),
        "records": len(groups) * 6,
        "selected_sha256": ROWS_SHA256,
        "bootstrap_draws": DRAWS,
        "bootstrap_seed": SEED,
        "primary": primary(groups),
    }
    for key in ("reward", "submitted"):
        if key == "submitted" and any(
            type(a.get(key)) is not bool
            for c in groups
            for attempts in c.values()
            for a in attempts
        ):
            result[key] = None
            continue
        result[key] = {
            order: aggregate([sequence(c, order, key) for c in groups])
            for order in ORDERS
        }
        result[key]["cross_reduction_per_success_percent"] = contrast(
            result[key]["SO"]["raw_sums"], result[key]["OS"]["raw_sums"]
        )
        result[key]["index_pairing"] = {
            order: aggregate([sequence(c, order, key, True) for c in groups])
            for order in ("SO", "OS")
        }
        result[key]["cross_index_reduction_per_success_percent"] = contrast(
            result[key]["index_pairing"]["SO"]["raw_sums"],
            result[key]["index_pairing"]["OS"]["raw_sums"],
        )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("local", type=Path)
    args = parser.parse_args()
    output = evaluate(read(args.local))
    payload = (
        json.dumps(output, indent=2, sort_keys=True, allow_nan=False) + "\n"
    ).encode()
    (args.local / "summary.json").write_bytes(payload)
    if (HERE / "summary.json").exists():
        require(
            (HERE / "summary.json").read_bytes() == payload, "published summary differs"
        )
    print(json.dumps(output["primary"], sort_keys=True))


if __name__ == "__main__":
    main()

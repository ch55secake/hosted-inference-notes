"""Owner-level uncertainty, dollar errors, coverage and fault injection by panel."""

import argparse
import json
from collections import Counter, defaultdict
from math import ceil
from pathlib import Path
from random import Random

from replay import HERE, MODES, panel, verify

DRAWS = 10_000
SEED = 261236
PANEL = [
    ("codegen", "high", True),
    ("codegen", "high", False),
    ("codegen", "low", False),
    ("codegen", "medium", False),
    ("testgen", "low", False),
    ("testgen", "medium", False),
    ("testgen", "high", False),
]


def share(n, d):
    return n / d if d else None


def tail(rows):
    return sorted(rows, key=lambda r: (-r["target"], r["tie"]))[: ceil(len(rows) / 10)]


def metrics(rows, key):
    entries = [(r["target"], r["estimators"][key]) for r in rows]
    matched = [(actual, m) for actual, m in entries if "reported" in m]
    spent = sum(a for a, m in matched)
    diffs = [(m["reported"] - a, a) for a, m in matched]
    absolute = sorted(abs(d) for d, _ in diffs)

    def quantile(q):
        return absolute[ceil(q * len(absolute)) - 1] if absolute else None

    return {
        "priced": len(rows),
        "reported": len(matched),
        "accepted_reference_nusd": spent,
        "dollar_coverage": share(spent, sum(a for a, _ in entries)),
        "exact_price": sum(d == 0 for d, _ in diffs),
        "exact_counts": sum(m["counts"] for _, m in matched),
        "exact_both": sum(m["counts"] and a == m["reported"] for a, m in matched),
        "impossible_long_write_count": sum(m["impossible"] for _, m in matched),
        "within_1e_5_usd": sum(d <= 10000 for d in absolute),
        "within_one_cent": sum(d <= 10**7 for d in absolute),
        "at_least_one_usd": sum(d >= 10**9 for d in absolute),
        "at_least_5_percent": sum(20 * abs(d) >= a > 0 for d, a in diffs),
        "signed_error_nusd": sum(d for d, _ in diffs) if diffs else None,
        "absolute_error_nusd": sum(absolute) if diffs else None,
        "weighted_absolute_error": share(sum(absolute), spent),
        "median_absolute_nusd": (
            absolute[(len(absolute) - 1) // 2] + absolute[len(absolute) // 2]
        )
        / 2
        if absolute
        else None,
        "p90_absolute_nusd": quantile(0.90),
        "p95_absolute_nusd": quantile(0.95),
        "max_absolute_nusd": quantile(1),
        "long_writes": sum(m["long"] for _, m in matched) if matched else None,
        "abstention_reasons": dict(
            Counter(m["error"] for _, m in entries if "error" in m)
        ),
    }


def summary_group(rows, keys):
    measures = {k: metrics(rows, k) for k in keys}
    long = measures["requests"]["long_writes"]
    return {
        "n": len(rows),
        "with_children": sum(r["child"] for r in rows),
        "reference_nusd": sum(r["target"] for r in rows),
        "reported_long_write_charge_nusd": long * 8000 if long is not None else None,
        "reported_long_write_premium_nusd": long * 3000 if long is not None else None,
        "methods": measures,
    }


def intervals(rows, keys):
    # All eligible projects remain in the coverage denominator. A method's
    # error denominator includes only observations for which it returns a price.
    clusters = defaultdict(list)
    for r in rows:
        clusters[r["owner"]].append(r)
    distributions = defaultdict(list)
    matrix = []
    for owner in sorted(clusters):
        cohort = clusters[owner]
        row = [len(cohort)]
        for k in keys:
            selected = [
                (r["target"], r["estimators"][k])
                for r in cohort
                if r["priced"] and "reported" in r["estimators"][k]
            ]
            row.extend(
                (
                    len(selected),
                    sum(a == m["reported"] for a, m in selected),
                    sum(abs(a - m["reported"]) for a, m in selected),
                    sum(a for a, _ in selected),
                    sum(a == m["reported"] and m["counts"] for a, m in selected),
                )
            )
        matrix.append(row)
    rng = Random(SEED)
    for _ in range(DRAWS):
        sums = [
            sum(col) for col in zip(*rng.choices(matrix, k=len(matrix)), strict=True)
        ]
        for i, key in enumerate(keys):
            n, correct, error, amount, exact_both = sums[1 + 5 * i : 6 + 5 * i]
            distributions[key, "coverage"].append(n / sums[0])
            distributions[key, "exact_and_reported"].append(correct / sums[0])
            distributions[key, "exact_counts_and_price"].append(exact_both / sums[0])
            distributions[key, "accepted_price_error_rate"].append(
                share(n - correct, n)
            )
            distributions[key, "accepted_count_or_price_error_rate"].append(
                share(n - exact_both, n)
            )
            distributions[key, "weighted_absolute_error"].append(share(error, amount))
    results = {k: {} for k in keys}
    for (key, label), values in distributions.items():
        n = values.count(None)
        limits = None
        if not n:
            values.sort()
            limits = [values[249], values[9749]]
        results[key][label] = {"ci95": limits, "undefined": n}
    return {"owners": len(matrix), "draws": DRAWS, "seed": SEED, "methods": results}


def stress(rows):
    outcomes = {}
    for event in ("replay_stream", "duplicate_assistants", "conflict", "missing"):
        outcomes[event] = {}
        for mode in MODES:
            observed = [r["stress"][event][mode] for r in rows if event in r["stress"]]
            outcomes[event][mode] = {
                "applicable": len(observed),
                "exact_prices": sum(item[2] is True for item in observed),
                "incorrect_prices": sum(item[2] is False for item in observed),
                "dispositions": dict(Counter(item[0] for item in observed)),
                "abstentions": dict(Counter(item[1] for item in observed if item[1])),
            }
    return outcomes


def diagnostics(rows):
    """These two audits were motivated by observed held-out discrepancies."""
    regional = [(r["target"], r["diagnostic"]) for r in rows if "diagnostic" in r]
    geo = [(amount, v["reported"]) for amount, v in regional if "reported" in v]
    return {
        "unavailable_geography": len(regional),
        "diagnostic_reported": len(geo),
        "matches_global": sum(a == b for a, b in geo),
        "matches_us_only": sum(a * 10 == b * 11 for a, b in geo),
        "sum_hidden_minus_accepted_local_counts": [
            sum(r["mismatch"][i] for r in rows if "mismatch" in r) for i in range(4)
        ],
        "accepted_local_count_mismatches": sum("mismatch" in r for r in rows),
    }


def summarize(observations, metadata, primary):
    allowed = [r for r in observations if r["priced"]]
    verify(
        len(observations) == metadata["strict"] and allowed,
        "empty or inconsistent sample",
    )
    keys = sorted(allowed[0]["estimators"])
    output = {
        "screen": metadata,
        "eligible_owners": len({r["owner"] for r in observations}),
        "missing_reference": len(observations) - len(allowed),
        "missing_model_price": sum(r["per_model_difference"] is None for r in allowed),
        "inconsistent_model_price": sum(
            bool(r["per_model_difference"]) for r in allowed
        ),
        "geography": dict(Counter(r["geography"] for r in allowed)),
        "telemetry_totals": {
            k: sum(r[k] for r in allowed)
            for k in (
                "sessions",
                "results",
                "requests",
                "deliveries",
                "parent_requests",
                "write",
                "child_long",
            )
        },
        "all": summary_group(allowed, keys),
        "top_tenth": summary_group(tail(allowed), keys),
        "child": summary_group([r for r in allowed if r["child"]], keys),
        "no_child": summary_group([r for r in allowed if not r["child"]], keys),
        "faults": stress(allowed),
        "post_hoc": diagnostics(allowed),
    }
    if primary:
        output["bootstrap"] = intervals(observations, keys)
    return output


def run(root, online=False):
    totals = {}
    for task, effort, dev in PANEL:
        label = "development" if dev else task + "-" + effort
        values, screen = panel(root, effort, task, dev, online)
        totals[label] = summarize(values, screen, label == "codegen-high")
        group = totals[label]["all"]
        print(
            label,
            "eligible",
            screen["strict"],
            "exact",
            group["methods"]["requests"]["exact_price"],
            flush=True,
        )
    return totals


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument(
        "--fetch",
        action="store_true",
        help="obtain pinned public Opus records missing from the private cache",
    )
    parser.add_argument("--output", type=Path, help="write an optional comparison copy")
    args = parser.parse_args()
    if args.fetch:
        verify(
            args.root.resolve() != HERE and HERE not in args.root.resolve().parents,
            "cache must be outside the release",
        )
    results = run(args.root, args.fetch)
    out = (
        json.dumps(results, sort_keys=True, indent=2, allow_nan=False) + "\n"
    ).encode()
    if args.output is not None:
        verify(not args.output.exists(), "comparison output already exists")
        args.output.write_bytes(out)
    expected = HERE / "summary.json"
    if expected.exists():
        verify(expected.read_bytes() == out, "published summary differs")
    print("summary regenerated")


if __name__ == "__main__":
    main()

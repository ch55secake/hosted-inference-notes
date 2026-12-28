"""Numerical reporting functions used by the meter tests."""
from collections import Counter
from math import ceil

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

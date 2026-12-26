"""Exploratory scheduling controls using the already selected programs."""

import json
import sys
from pathlib import Path

from analysis import Result, comparison, path, summary
from experiment import rows

POLICIES = ("before-call", "before-call-unique", "early32", "late", "unique-then-late")


def apply(r, policy):
    zero = Result(False, False, 0, 0, 0, 0.0)
    w = path(r, "rewrite")
    retry = path(r, "retry")
    source = path(r, "source")
    local = path(r, "after-rewrite")
    center = "source" if policy.startswith("before-call") else "rewrite"
    details = r["local"][center]
    if center == "source":
        # The local attempt runs regardless of future model behavior.
        primary = source if policy == "before-call" or details["n"] == 1 else zero
        return (primary if primary.green else retry), details["ms"]
    if w.green:
        return w, 0
    if policy == "early32":
        first = details["labels"] and details["labels"][0]["trial"] <= 32
        return (local if first else retry), details["ms"]
    if policy == "unique-then-late" and details["n"] == 1:
        return local, details["ms"]
    if retry.green:
        return retry, (0 if policy == "late" else details["ms"])
    # Both real calls failed. Preserve both charges while trying the
    # deterministic fallback on the first rejected rewrite.
    return Result(
        local.green, local.good, retry.calls, retry.inp, retry.out, retry.generation
    ), details["ms"]


def paired(ledger):
    groups = [r["group"] for r in ledger]
    retry = [path(r, "retry") for r in ledger]
    base = summary(retry)
    out = {}
    for p in POLICIES + ("rewrite-retry", "source-retry", "rewrite1-retry"):
        if p in POLICIES:
            pairs = [apply(r, p) for r in ledger]
        else:
            key = "source" if p == "source-retry" else "rewrite"
            pairs = [
                (
                    path(r, p),
                    r["local"][key]["ms"] if not r["meta"]["rewrite"]["green"] else 0,
                )
                for r in ledger
            ]
        arm, work = zip(*pairs)
        summary1 = summary(arm)
        diff = comparison(groups, arm, retry)
        gain = summary1["solved"] - base["solved"]
        removed = base["calls"] - summary1["calls"]
        assert gain == diff["wins"] - diff["losses"]
        if p == "late":
            assert not removed and not diff["losses"]
        s, c = base["solved"], base["calls"]
        estimate = 100 * (removed * s + c * gain) / (c * (s + gain))
        assert abs(estimate - diff["calls_per_solve_saved_pct"]["value"]) < 1e-8
        ms = sum(x.generation for x in retry)
        skipped = ms - sum(x.generation for x in arm)
        out[p] = {
            "summary": summary1,
            "paired": diff,
            "full_search_seconds": round(sum(work) / 1000, 4),
            "break_even_local_seconds": round((skipped + ms * gain / s) / 1000, 4),
        }
    return {"baseline": base, "ordering": out}


if __name__ == "__main__":
    print(json.dumps(paired(rows(Path(sys.argv[1]))), indent=2))

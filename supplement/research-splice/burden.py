"""Exploratory break-even costs with original decisions kept fixed."""

import json
import sys
from math import isclose
from pathlib import Path

from analysis import path, summary
from experiment import rows
from ordering import POLICIES, apply


def limit(old, new):
    """Compare (calls + w * false acceptances) / solve for w >= 0."""
    s0, s1 = old["solved"], new["solved"]
    if not s0 or not s1:
        return {"case": "undefined"}
    a = old["calls"] * s1 - new["calls"] * s0
    b = new["false_green"] * s0 - old["false_green"] * s1
    # The strict comparison is a > w*b. Preserve the integer coefficients.
    x = a / b if b else None
    if b > 0 and a > 0:
        mode = "below"
    elif b < 0 and a <= 0:
        mode = "above"
    else:
        mode = "all" if a > 0 else "none"
    return {
        "case": mode,
        "intercept": a,
        "slope": b,
        "threshold": x if mode in ("above", "below") else None,
    }


def analyze(data):
    base = [path(r, "retry") for r in data]
    old = summary(base)
    total = sum(x.generation for x in base)
    work = {}
    for name in (
        "rewrite-retry",
        "rewrite1-retry",
        "source-retry",
        "source1-retry",
        *POLICIES,
    ):
        timing = wall = runs = count = outer = aborted = 0
        selected = []
        source = name in ("source-retry", "source1-retry") or name.startswith(
            "before-call"
        )
        for row in data:
            details = row["local"]["source" if source else "rewrite"]
            first = row["meta"]["rewrite"]["green"]
            required = name.startswith("before-call") or (
                not first and (name != "late" or not row["meta"]["retry"]["green"])
            )
            if required:
                count += 1
                timing += details["ms"]
                wall += details["wall_ms"]
                runs += details.get("runs", 0)
                outer += int(details.get("worker_timeout", False))
                aborted += int(details.get("aborted", False))
            if name in POLICIES:
                decision, cost = apply(row, name)
                assert cost == (details["ms"] if required else 0)
            else:
                decision = path(row, name)
            selected.append(decision)
        new = summary(selected)
        generated = sum(x.generation for x in selected)
        allowance = total * new["solved"] / old["solved"] - generated
        ratio = (generated + wall) * old["solved"] / (total * new["solved"])
        assert isclose(
            1 - ratio, (allowance - wall) / (allowance + generated), abs_tol=1e-12
        )
        assert timing <= wall
        work[name] = {
            "searches": count,
            "visible_runs": runs,
            "aborted": aborted,
            "outer_timeouts": outer,
            "inner_seconds": round(timing / 1000, 4),
            "worker_seconds": round(wall / 1000, 4),
            "generation_seconds": round(generated / 1000, 4),
            "allowance_seconds": round(allowance / 1000, 4),
            "generation_and_worker_time_per_solve_saved_pct": 100 * (1 - ratio),
            "acceptance_penalty_in_calls": limit(old, new),
        }
    return {"reference": old, "sensitivity": work}


if __name__ == "__main__":
    print(json.dumps(analyze(rows(Path(sys.argv[1]))), indent=2, sort_keys=True))

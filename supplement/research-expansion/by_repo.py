"""Post hoc fixed repository rule. Never mixes records across source files."""

import argparse
from collections import Counter
from fractions import Fraction as Q
from pathlib import Path
from random import Random

from analysis import DRAWS, SEED, encode, load, per_task, schedule
from recount import data, masks, select, subtotal
from sources import HERE, check, ids, sha

PLAN = "b7eb0fae7e3071e365b88d429899b0d05bcdd44beb016547655443a28c09a3a2"


def diff(row, n):
    y, c, p, d = row
    return {
        "pass_rate": Q(y - p, n),
        "calls": Q(c - d, n),
        "calls_per_pass": Q(c, y) - Q(d, p) if y and p else None,
    }


def contrast(rows, a, b, n, strata):
    cols = [[row[k][m] for row in rows] for k in (a, b) for m in ("wins", "calls")]
    direct = diff(list(map(sum, cols)), n)
    draw = Random(SEED)
    boot = {k: [] for k in direct}
    for _ in range(DRAWS):
        idx = [i for s in strata for i in draw.choices(s, k=len(s))]
        sample = [sum(map(c.__getitem__, idx)) for c in cols]
        for k, v in diff(sample, n).items():
            if v is not None:
                boot[k].append(v)
    results = {}
    for k, values in boot.items():
        values.sort()
        results[k] = {
            "point": direct[k],
            "interval": [values[249], values[9749]] if len(values) == DRAWS else None,
            "undefined": DRAWS - len(values),
        }
    return results


def check_panel(g, pairs, reference, main):
    keys = ids()
    rows = []
    strata = [[], []]
    totals = {}
    check(set(g) == set(reference), "inconsistent tasks")
    for t in sorted(g):
        i = int(keys[t].startswith("sympy"))
        strata[i].append(len(rows))
        scores = per_task(g[t], pairs)
        actions = {"A": "A", "B": "B", "single": "A" if i else "B"}
        if main:
            actions.update({"BA": "BA", "repeat_django": "A" if i else "BB"})
        row = {}
        for action, k in actions.items():
            independent = subtotal(
                reference[t], k, masks("streams" if main else "builder", 2 if main else 1), False
            )
            check(independent == scores[k], "inconsistent accounting")
            row[action] = {field: scores[k][field] for field in ("wins", "calls", "starts")}
            totals.setdefault(action, Counter()).update(row[action])
        rows.append(row)
    n = len(rows) * len(pairs)
    arms = [("single", "A"), ("single", "B")]
    if main:
        arms += [("single", "BA"), ("repeat_django", "BA")]
    return {
        "tasks": list(map(len, strata)),
        "denominator": n,
        "by_repo": [
            {k: {field: sum(rows[t][k][field] for t in idx) for field in totals[k]} for k in totals}
            for idx in strata
        ],
        "totals": {k: dict(v) for k, v in totals.items()},
        "contrasts": {f"{a}_minus_{b}": contrast(rows, a, b, n, strata) for a, b in arms},
    }


def run(root):
    check(sha((HERE / "by_repo.md").read_bytes()) == PLAN, "rule changed")
    panels = schedule(load(root))
    alt = data(root)
    return {
        k: check_panel(*panels[k], select(alt, k), k == "streams")
        for k in ("streams", "builder", "opus")
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cache", type=Path)
    p.add_argument("--write", action="store_true")
    opts = p.parse_args()
    target = HERE / "by_repo.json"
    text = encode(run(opts.cache))
    if not target.exists() and opts.write:
        target.write_text(text)
    check(target.read_text() == text, "repository transfer mismatch")
    print("Fixed exploratory choices and within-file transfer verified")

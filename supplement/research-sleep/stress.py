"""Exploratory simultaneous duration and pairing stress test after the main replay."""

import argparse
import json
import sys
from fractions import Fraction
from math import lcm
from pathlib import Path

from timers import HERE, SECOND, cohort

sys.path.insert(0, str(HERE.parent / "research-frontier"))
from recount import assignment

SCENARIOS = ("none", "compatible", "detected")


def bound(sonnet, opus, key):
    """Simple marginal lower bound and certified sharp lower bound in microseconds."""
    assert key in SCENARIOS and sonnet and opus
    n = lcm(len(sonnet), len(opus))
    sy = sonnet * (n // len(sonnet))
    oy = opus * (n // len(opus))
    s = [
        max(0, t.duration - (0 if key == "none" else t.counts[key + "_us"])) for t in sy
    ]
    o = [t.duration for t in oy]
    pass_s = sum(t.grade for t in sy)
    pass_o = sum(t.grade for t in oy)
    loose = sum(sorted(s)[:pass_o]) - sum(sorted(o, reverse=True)[:pass_s])
    matrix = [
        [b.grade * s[i] - a.grade * o[j] for j, b in enumerate(oy)]
        for i, a in enumerate(sy)
    ]
    exact = sum(matrix[i][j] for i, j in assignment(matrix))
    independent = Fraction(sum(map(sum, matrix)), n)
    assert loose <= exact <= independent
    return {
        "marginal": Fraction(loose, n),
        "assignment": Fraction(exact, n),
        "product": independent / n,
    }


def stress(selected):
    groups = {}
    for k, ts in selected.items():
        for t in ts:
            groups.setdefault(t.task, {"S": [], "O": []})[k].append(t)
    pairs = [(g["S"], g["O"]) for g in groups.values() if g["S"] and g["O"]]
    out = {
        "tasks": len(pairs),
        "unequal": sum(len(s) != len(o) for s, o in pairs),
        "clipped_s_trials": sum(
            t.counts["detected_us"] > t.duration for s, _ in pairs for t in s
        ),
        "credit_overflow_us": sum(
            max(t.counts["detected_us"] - t.duration, 0) for s, _ in pairs for t in s
        ),
    }
    for k in SCENARIOS:
        task = [bound(s, o, k) for s, o in pairs]
        out[k] = {}
        for field in ("marginal", "assignment", "product"):
            v = [z[field] / SECOND for z in task]
            out[k][field] = {
                "mean": float(sum(v) / len(v)),
                "delete_one": [
                    float((sum(v) - extreme(v)) / (len(v) - 1))
                    for extreme in (max, min)
                ],
            }
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    args = parser.parse_args()
    if not __debug__:
        parser.error("Run with assertions enabled")
    print(json.dumps(stress(cohort(args.root, "test")), sort_keys=True, indent=2))

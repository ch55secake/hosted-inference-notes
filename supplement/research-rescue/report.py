# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy==2.5.5"]
# ///
"""Reproduce aggregate tables, pessimistic estimates and paired uncertainty."""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

REPS = 10000
SEED = 26122503


def total(rows, name):
    data = Counter()
    for r in rows:
        data.update(r[name])
    return dict(data)


def estimators(c, d, p, s, u, l, n):
    # Baseline calls, repriced model USD, baseline passes, credited call and
    # dollar savings, worst-case lost passes, and number of attempts.
    return {
        "loss_pp": 100 * l / n,
        "calls_pct": 100 * s / c,
        "price_pct": 100 * u / d,
        "calls_per_pass_pct": 100 * (1 - ((c - s) / c) * (p / (p - l))),
        "price_per_pass_pct": 100 * (1 - ((d - u) / d) * (p / (p - l))),
    }


def vector(b, a):
    return [
        b["calls"],
        b["reprice"],
        b["passed"],
        a["calls"],
        a["reprice"],
        a["lost"],
        b["runs"],
    ]


def uncertainty(rows, policy, by):
    grouped = defaultdict(list)
    for r in rows:
        grouped[r[by]].append(r)
    data = np.array(
        [
            vector(total(grouped[i], "b"), total(grouped[i], policy))
            for i in sorted(grouped)
        ],
        dtype=np.float64,
    )
    # Paired draws with all repeated attempts for a task kept together.
    # Blocking avoids constructing a large dense three-dimensional array.
    rng = np.random.default_rng(SEED)
    k = len(data)
    draws = np.vstack(
        [
            rng.multinomial(k, np.full(k, 1 / k), size=500) @ data
            for _ in range(REPS // 500)
        ]
    )
    if (draws[:, 2] - draws[:, 5] <= 0).any():
        raise RuntimeError("bootstrap draw without a pass")
    return {
        name: np.quantile(values, [0.025, 0.975]).tolist()
        for name, values in estimators(*draws.T).items()
    }


def summarize(rows, intervals=False, diagnostics=False):
    b = total(rows, "b")
    out = {
        "tasks": len({r["n"] for r in rows}),
        "repositories": len({r["repo"] for r in rows}),
        "b": b,
        "policies": {},
    }
    for name in [k for k, v in rows[0].items() if k != "b" and isinstance(v, dict)]:
        a = total(rows, name)
        spec = estimators(*vector(b, a))
        spec.update(
            counts=a,
            passes_floor=b["passed"] - a["lost"],
            calls_cap=b["calls"] - a["calls"],
            repriced_cap=b["reprice"] - a["reprice"],
            incremental_budget=a["reprice"] - b["reprice"] * a["lost"] / b["passed"],
            input_pct=100 * a["input"] / b["input"],
            output_pct=100 * a["output"] / b["output"],
            observed_price_pct=100 * a["cost"] / b["cost"]
            if rows[0]["model"] != "G"
            else None,
        )
        if intervals and name in ("preflight", "preview", "inspected"):
            spec["issue_interval"] = uncertainty(rows, name, "n")
            spec["repo_interval"] = uncertainty(rows, name, "repo")
        if diagnostics:
            spec["runs"] = []
            for i in range(1, 4):
                subset = [r for r in rows if r["run"] == i]
                spec["runs"].append(
                    estimators(*vector(total(subset, "b"), total(subset, name)))
                )
            per_repo = []
            for repository in sorted({r["repo"] for r in rows}):
                subset = [r for r in rows if r["repo"] == repository]
                v = vector(total(subset, "b"), total(subset, name))
                per_repo.append({"repo": repository, "counts": v})
            spec["per_repo"] = per_repo
            loo = []
            for repo in per_repo:
                rest = [x - y for x, y in zip(vector(b, a), repo["counts"])]
                loo.append(estimators(*rest))
            spec["leave_one_repo_out"] = {
                key: [min(v[key] for v in loo), max(v[key] for v in loo)]
                for key in loo[0]
            }
        out["policies"][name] = spec
    return out


def rounded(obj):
    if isinstance(obj, float):
        return round(obj, 9)
    if isinstance(obj, dict):
        return {k: rounded(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [rounded(v) for v in obj]
    return obj


def main(root, subset):
    with (root / f"{subset}-scores.jsonl").open() as f:
        rows = [json.loads(line) for line in f]
    held = subset == "held"
    out = {"partition": subset, "seed": SEED, "draws": REPS, "models": {}}
    ids = set(range(141, 701) if held else range(1, 141))
    for model in ["T", "L", "G", "M"]:
        original = [r for r in rows if r["model"] == model]
        assert len(original) == len(ids) * 3
        assert {(r["n"], r["run"]) for r in original} == {
            (i, j) for i in ids for j in (1, 2, 3)
        }
        sample = [r for r in original if r["n"] != 378]
        out["models"][model] = summarize(
            sample, intervals=held, diagnostics=held and model == "T"
        )
        if held and model == "T":
            out["including_preview_row"] = summarize(original)
    return rounded(out)


if __name__ == "__main__":
    print(json.dumps(main(Path(sys.argv[1]), sys.argv[2]), indent=2, sort_keys=True))

"""Estimate headroom for reversing a pair of independent, verified attempts.

Read one CSV with header task,system,trial,passed,amount. Give candidate and
reference system in that order. Use a single positive unit (cost, calls or
seconds) consistently across the file. No commands, prompts or secrets.
"""

import argparse
import csv
import json
from decimal import Decimal, InvalidOperation
from math import lcm
from pathlib import Path

from recount import F, average, extremes, matrices, sample


def from_csv(path, first, second):
    if not first or not second or first == second:
        raise ValueError("Choose two different nonempty system labels")
    by_task = {}
    seen = set()
    with path.open("r", encoding="utf-8-sig", newline="") as inp:
        rows = csv.DictReader(inp)
        if rows.fieldnames != ["task", "system", "trial", "passed", "amount"]:
            raise ValueError("Expected task,system,trial,passed,amount")
        for j, r in enumerate(rows, 2):
            if None in r or not all(v and v.strip() for v in r.values()):
                raise ValueError(f"Line {j} is incomplete")
            key = r["task"], r["system"], r["trial"]
            if key in seen:
                raise ValueError(f"Duplicate trial on line {j}")
            seen.add(key)
            if r["passed"] not in ("0", "1") or r["system"] not in (first, second):
                raise ValueError(
                    f"Line {j} must use one of the two systems and a 0/1 grade"
                )
            try:
                q = Decimal(r["amount"])
            except InvalidOperation as e:
                raise ValueError(f"Non-numeric amount on line {j}") from e
            if not q.is_finite() or q <= 0:
                raise ValueError(f"Expected finite positive amount on line {j}")
            g = by_task.setdefault(r["task"], {first: [], second: []})
            g[r["system"]].append({"pass_": int(r["passed"]), "amount": F(q)})
    if not by_task or any(not g[first] or not g[second] for g in by_task.values()):
        raise ValueError("Every task needs observations from both systems")
    return list(by_task.values())


def report(gs, x, y, metric, limit=None):
    if limit is not None and any(lcm(len(g[x]), len(g[y])) > limit for g in gs):
        raise ValueError(
            "Large expanded matching. Increase --limit to allow cubic assignment work"
        )
    by_task = []
    for g, m in zip(gs, matrices(gs, x, y, metric), strict=True):

        def avg(f, m=m):
            return average(f(a, b, p) for row in m for a, b, p in row)

        forward = avg(lambda a, b, p: a)
        reverse = avg(lambda a, b, p: b)
        pair = avg(lambda a, b, p: min(a, b))
        win = avg(lambda a, b, p: p)
        failed = avg(lambda a, b, p: b * (1 - p))
        skip_y = average(r["pass_"] for r in g[x]) * average(v[metric] for v in g[y])
        skip_x = average(r["pass_"] for r in g[y]) * average(v[metric] for v in g[x])
        assert reverse - forward == skip_y - skip_x
        assert failed <= pair <= min(forward, reverse)
        by_task.append(
            {
                "first": forward,
                "reversed": reverse,
                "ideal_task": min(forward, reverse),
                "ideal_pair": pair,
                "pass": win,
                "failed": failed,
                "skip_y": skip_y,
                "skip_x": skip_x,
            }
        )
    ev = {key: average(d[key] for d in by_task) for key in by_task[0]}
    ref = ev["reversed"]
    assert ref > 0
    bounds = {
        key: extremes(gs, x, y, metric, objective=key)
        for key in ("order", "oracle", "both_fail")
    }
    estimates = {
        "order": 100 * (1 - ev["first"] / ref),
        "oracle": 100 * (1 - ev["ideal_pair"] / ref),
        "both_fail": 100 * ev["failed"] / ref,
    }
    assert estimates["oracle"] + estimates["both_fail"] <= 100
    for k, point in estimates.items():
        assert bounds[k]["minimum"]["pct"] <= point <= bounds[k]["maximum"]["pct"]
    return {
        "first": x,
        "second": y,
        "tasks": len(gs),
        "slots": {k: sum(len(g[k]) for g in gs) for k in (x, y)},
        "mean_amount": {"candidate_first": ev["first"], "reference_first": ref},
        "amount_per_pass": {
            k: ev[k] / ev["pass"] if ev["pass"] else None for k in ("first", "reversed")
        },
        "pass_fraction": ev["pass"],
        "pass_range": bounds["order"]["wins"],
        "percent": {
            "saved": estimates["order"],
            "task_oracle_ceiling": 100 * (1 - ev["ideal_task"] / ref),
            "pair_oracle_ceiling": estimates["oracle"],
            "both_failed_share": estimates["both_fail"],
            "skipped_reference": 100 * ev["skip_y"] / ref,
            "skipped_candidate": 100 * ev["skip_x"] / ref,
        },
        "all_pairings_percent": {
            k: [v["minimum"]["pct"], v["maximum"]["pct"]] for k, v in bounds.items()
        },
    }


def study(path, astra):
    tasks = list(sample("test").values())
    strict = [{k: [s for s in g[k] if s["strict"]] for k in ("S", "O")} for g in tasks]
    strict = [g for g in strict if g["O"] and g["S"]]
    out = {
        "claude": report(tasks, "S", "O", "spend"),
        "strict_claude": report(strict, "S", "O", "spend"),
        "timing": report(tasks, "A", "S", "execution"),
        "calls": report(tasks, "A", "S", "calls"),
    }
    if path:
        from transfer_bounds import extract

        out["zero2repo"] = report(extract(path), "S", "O", "spend")
    if astra:
        from transfer_bounds import timing

        out["zero2repo_timing"] = report(timing(astra), "A", "S", "execution")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    modes = ap.add_subparsers(dest="mode", required=True)
    replay = modes.add_parser("paper", help="recompute the published comparisons")
    replay.add_argument(
        "--transfer",
        type=Path,
        help="optional local projection of the second benchmark",
    )
    replay.add_argument(
        "--timing", type=Path, help="local projection with Astra time observations"
    )
    use = modes.add_parser("csv", help="pair two systems in a local CSV file")
    use.add_argument("file", type=Path)
    use.add_argument("candidate")
    use.add_argument("reference")
    use.add_argument(
        "--limit", type=int, default=100, help="maximum LCM of sample sizes on a task"
    )
    a = ap.parse_args()
    if not __debug__:
        ap.error("Enable assertions")
    try:
        if a.mode == "paper":
            result = study(a.transfer, a.timing)
        else:
            result = report(
                from_csv(a.file, a.candidate, a.reference),
                a.candidate,
                a.reference,
                "amount",
                a.limit,
            )
    except (ValueError, OSError) as e:
        ap.error(str(e))
    print(json.dumps(result, sort_keys=True, indent=2, default=float, allow_nan=False))


if __name__ == "__main__":
    main()

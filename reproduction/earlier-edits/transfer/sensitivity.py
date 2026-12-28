"""Additional order and selection checks with equal task weights."""

import json
import math
import random
import sys
from collections import Counter
from itertools import combinations
from pathlib import Path
from statistics import median_low

sys.path.insert(0, str(Path(__file__).resolve().parent))
from normalize import process
from paired import attempt, band, compare, contrasts
from roster import dataset, guard


def allpairs(groups):
    # Exactly weight a task by 1 regardless of how many of its pairs survived.
    scale = math.lcm(*range(1, max(len(list(combinations(g, 2))) for g in groups) + 1))
    c = Counter(tasks=0, pairs=0)
    totals = Counter()
    for group in groups:
        cases = [compare(group, ids) for ids in combinations(range(len(group)), 2)]
        accepted = [v for v in cases if v["pairs"]]
        if not accepted:
            continue
        c["tasks"] += 1
        c["pairs"] += len(accepted)
        c["scale"] = scale
        for d in accepted:
            for k, value in d.items():
                totals[k] += value * (scale // len(accepted))
    assert c["tasks"] * scale == totals["pairs"]
    return dict(
        scope=c,
        units=totals,
        change_ppm={
            k: round(1e6 * v) for k, v in contrasts(totals).items() if v is not None
        },
    )


def landmark(groups, cut):
    z = Counter(threshold=cut)
    for tri in groups:
        c = compare(tri, ties=True)
        if not c["pairs"]:
            continue
        a, b = sorted(tri[:2], key=lambda x: x.marks["probable"])
        z["eligible"] += 1
        if min(a.usage["calls"], b.usage["calls"]) <= cut:
            z["ended"] += 1
            continue
        x, y = a.marks["probable"] + 1, b.marks["probable"] + 1
        if x <= cut < y:
            z.update(
                n=1,
                early_pass=a.score,
                later_pass=b.score,
                early_after=a.usage["calls"] - cut,
                late_after=b.usage["calls"] - cut,
                early_all=a.usage["calls"],
                late_all=b.usage["calls"],
                both=a.score and b.score,
            )
        else:
            z["both_early" if y <= cut else "both_late"] += 1
    return z


def placebo(groups, reps=4096):
    # No intervention. Draw two unrelated positions strictly before the last call
    # and rank the *unchanged* attempts by these fake clocks. Keep ties in index order.
    pairs = [g[:2] for g in groups if compare(g, ties=True)["pairs"]]
    values = []
    raw = []
    rng = random.Random(5229)
    for _ in range(reps):
        ca = cb = ya = yb = 0
        for x, y in pairs:
            if rng.randrange(x.usage["calls"] - 1) > rng.randrange(
                y.usage["calls"] - 1
            ):
                x, y = y, x
            ca += x.usage["calls"]
            cb += y.usage["calls"]
            ya += x.score
            yb += y.score
        raw.append(1 - ca / cb)
        if ya and yb:
            values.append(1 - ca * yb / (cb * ya))
    return dict(
        pairs=len(pairs),
        reps=reps,
        valid=len(values),
        median_ppm=round(median_low(values) * 1e6),
        range_ppm=band(values),
        naive_median_ppm=round(median_low(raw) * 1e6),
        naive_range_ppm=band(raw),
    )


def run(base):
    studies = {}
    for arm in ("opus", "sol"):
        data = {}
        for fold in ("dev", "test"):
            rows = []
            for panel in dataset(base, fold):
                trials = process(panel)
                if trials:
                    rows.append(
                        [attempt(trials[arm, j], panel[arm, j]) for j in range(3)]
                    )
            data[fold] = rows
        cut = median_low(
            a.marks["probable"] + 1
            for g in data["dev"]
            for a in g
            if a.status == "ok" and a.marks["probable"] < a.usage["calls"] - 1
        )
        xs = data["test"]
        studies[arm] = dict(
            all=allpairs(xs), landmark=landmark(xs, cut), placebo=placebo(xs)
        )
    return studies


if __name__ == "__main__":
    guard()
    print(json.dumps(run(Path(sys.argv[1])), sort_keys=True, indent=1))

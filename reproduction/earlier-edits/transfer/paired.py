"""Within-issue comparisons of first apparent write position. This is observational."""

import json
import math
import random
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evidence import expanded, stops
from normalize import process, user
from roster import dataset, guard

UNITS = ("calls", "out", "ms", "input", "uncached", "pre", "rest")


@dataclass(frozen=True, slots=True)
class Attempt:
    project: str
    status: str
    user: str
    version: str
    score: int
    usage: dict
    marks: dict

    def mass(self, rule, side):
        pre = self.marks[rule]
        y = self.usage | dict(pre=pre, rest=self.usage["calls"] - pre)
        return {side + "_" + k: v for k, v in y.items()}


def attempt(t, row):
    ev = t["evaluation"]
    ver = ev.get("task_version")
    info = t["usage"]
    m = info["tokens"]
    seq = expanded(t)
    ok = all(
        type(m.get(k)) is int and m[k] >= 0
        for k in ("input", "output", "cached_input", "total", "reasoning")
    )
    ok = (
        ok
        and m["input"] + m["output"] == m["total"]
        and m["input"] >= (m.get("cache_creation") or 0) + m["cached_input"]
    )
    seconds = info.get("wall_time_seconds")
    ok = (
        ok
        and type(seconds) in (int, float)
        and 0 < seconds < 10**7
        and info["model_calls"] > 0
        and m["output"] > 0
    )
    status = next(
        (
            k
            for pred, k in [
                (seq is None, "structural"),
                (row["resolved"] not in (0, 1), "unknown_grade"),
                (ev.get("evaluation_matches_selected") is not True, "selection"),
                (not ver, "no_version"),
                (row["initial_statement_matches_release"] is not True, "release"),
                (not ok, "usage"),
            ]
            if pred
        ),
        "ok",
    )
    x = (
        dict(
            calls=info["model_calls"],
            out=m["output"],
            ms=round(1000 * seconds),
            input=m["input"],
            uncached=m["input"] - m["cached_input"],
        )
        if ok
        else {}
    )
    return Attempt(
        row["repo"], status, user(t), ver, row["resolved"], x, stops(seq) if seq else {}
    )


def compare(
    triple, idx=(0, 1), rule="probable", rank=True, ties=False, mindiff=1, both=False
):
    c = Counter(total=1)
    vals = [triple[j] for j in idx]

    def reject(reason):
        c["skip_" + reason] += 1
        return c

    for x in vals:
        if x.status != "ok":
            return reject(x.status)
    if len(set(x.version for x in vals)) != 1:
        return reject("version")
    if len(set(x.user for x in vals)) != 1:
        return reject("user")
    if not all(x.marks[rule] < x.usage["calls"] - 1 for x in vals):
        return reject("no_write")
    if rank:
        vals.sort(key=lambda x: x.marks[rule])
    a, b = vals[0], vals[-1]
    assert a.project == b.project
    m = a.marks[rule]
    n = b.marks[rule]
    if n == m and not ties:
        return reject("tie")
    if abs(n - m) < mindiff and n != m:
        return reject("small")
    if both and not (a.score and b.score):
        return reject("unresolved")
    c.update(
        pairs=1,
        both=a.score and b.score,
        neither=not (a.score or b.score),
        a_only=a.score and not b.score,
        b_only=b.score and not a.score,
        a_pass=a.score,
        b_pass=b.score,
        tied=m == n,
        pre_gap=n - m,
    )
    for side, x in [("a", a), ("b", b)]:
        c.update(x.mass(rule, side))
        if not x.score:
            c.update(x.mass(rule, side + "_fail"))
    for k in UNITS:
        av, bv = c["a_" + k], c["b_" + k]
        c[k + "_less"] = int(av < bv)
        c[k + "_equal"] = int(av == bv)
    return c


def contrasts(z):
    if not z["pairs"]:
        return {}
    out = {"pass": (z["a_pass"] - z["b_pass"]) / z["pairs"]}
    if not z["a_pass"] or not z["b_pass"]:
        return out
    for k in ("calls", "out", "ms", "uncached"):
        out[k] = (
            1 - z["a_" + k] * z["b_pass"] / (z["b_" + k] * z["a_pass"])
            if z["b_" + k]
            else None
        )
    return out


def band(values):
    y = sorted(x for x in values if x is not None)
    if not y:
        return [None, None]
    return [round(1e6 * y[math.ceil(p * len(y)) - 1]) for p in (0.025, 0.975)]


def distribution(groups, totals, reps=4096):
    costs = ["pairs", "a_pass", "b_pass"] + [
        s + "_" + m for m in ("calls", "out", "ms", "uncached") for s in ("a", "b")
    ]
    rows = [tuple(g[k] for k in costs) for g in groups]

    def metrics(z):
        return contrasts(Counter(dict(zip(costs, z, strict=True))))

    rng = random.Random(72301)
    boot = defaultdict(list)
    drop = defaultdict(list)
    for _ in range(reps):
        take = [rows[rng.randrange(len(rows))] for j in rows]
        for k, v in metrics(map(sum, zip(*take))).items():
            boot[k].append(v)
    for row in rows:
        for k, v in metrics(
            totals[k] - x for k, x in zip(costs, row, strict=True)
        ).items():
            drop[k].append(v)
    return {
        k: dict(
            cluster_ppm=band(boot[k]),
            omit_ppm=[round(1e6 * min(drop[k])), round(1e6 * max(drop[k]))],
            valid=len(boot[k]),
            samples=reps,
        )
        for k in sorted(boot)
    }


def aggregate(rows, rich=False, **options):
    groups = defaultdict(Counter)
    z = Counter()
    for v in rows:
        c = compare(v, **options)
        if c["pairs"]:
            groups[v[0].project].update(c)
        z.update(c)
    z["projects"] = len(groups)
    assert z["total"] == z["pairs"] + sum(
        n for k, n in z.items() if k.startswith("skip_")
    )
    assert z["a_only"] + z["b_only"] + z["both"] + z["neither"] == z["pairs"]
    for s in ("a", "b"):
        assert z[s + "_pre"] + z[s + "_rest"] == z[s + "_calls"]
    out = dict(
        counts=z,
        change_ppm={
            k: round(v * 1e6) for k, v in contrasts(z).items() if v is not None
        },
    )
    if rich:
        out["sensitivity"] = distribution(list(groups.values()), z)
    return out


def run(base, fold):
    rows = defaultdict(list)
    stats = defaultdict(Counter)
    for panel in dataset(base, fold):
        trials = process(panel)
        if not trials:
            continue
        for arm in ("opus", "sol"):
            group = []
            for j in range(3):
                t = trials[arm, j]
                row = panel[arm, j]
                x = attempt(t, row)
                group.append(x)
                m = t["usage"]["tokens"]
                stats[arm].update(
                    n=1,
                    graded=row["resolved"] in (0, 1),
                    calls=t["usage"]["model_calls"],
                    solved=row["resolved"] == 1,
                    selected=t["evaluation"].get("evaluation_matches_selected") is True,
                    time_valid=t["usage"]["wall_time_seconds"] > 0,
                    total_eq=m["total"] == m["input"] + m["output"],
                    cached_le=m["cached_input"] <= m["input"],
                    reasoning=m["reasoning"],
                    output=m["output"],
                    input=m["input"],
                    total=m["total"],
                    cache=m["cached_input"],
                    creation=m.get("cache_creation") or 0,
                )
            rows[arm].append(group)
    out = {}
    for k, r in rows.items():
        out[k] = dict(
            scope=stats[k],
            primary=aggregate(r, True),
            order=aggregate(r, rank=False, ties=True),
            ties=aggregate(r, ties=True),
            left=aggregate(r, idx=(0, 2)),
            right=aggregate(r, idx=(1, 2)),
            three=aggregate(r, idx=(0, 1, 2)),
            gap=aggregate(r, mindiff=3),
            success=aggregate(r, both=True),
            interpreter=aggregate(r, rule="interpreter"),
            explicit=aggregate(r, rule="explicit"),
        )
    return out


if __name__ == "__main__":
    guard()
    base = Path(sys.argv[1])
    print(
        json.dumps({k: run(base, k) for k in ("dev", "test")}, sort_keys=True, indent=1)
    )

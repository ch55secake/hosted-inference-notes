"""Selection from unequal numbers of opportunities. Compare exact and sampled moments."""

from __future__ import annotations

import argparse
import json
import math
import random
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from split import attempt, dataset, guard, process, unpack

START_LOOK = re.compile(
    r"^\s*(?:cd[ \t]+[-a-zA-Z0-9_./]+[ \t]*(?:&&|;|\n)[ \t]*)?(?:rg|grep|egrep|fgrep|cat|sed|head|tail|cut|find|ls|pwd|nl|wc|git[ \t]+(?:diff|status|show|grep|log|ls-files))\b"
)


@dataclass(frozen=True)
class Mark:
    length: int
    tests: int
    hits: int
    first: int

    def opportunities(self, kind):
        return self.tests if kind == "check" else self.length

    @property
    def tail(self):
        return max(0, self.length - 1 - self.first)

    @property
    def before(self):
        return self.length - self.tail


def tagged(v):
    marks = [i for i, x in enumerate(v) if x.test and (x.nz or x.red)]
    return Mark(len(v), sum(q.test for q in v), len(marks), min(marks, default=len(v)))


def selection(q):
    a, b = q
    return (
        "both"
        if a.hits and b.hits
        else "early"
        if a.hits
        else "late"
        if b.hits
        else "neither"
    )


def windows(groups):
    out = defaultdict(Counter)
    for a, b in groups:
        key = selection((a, b))
        gap = a.length - b.length
        for k in ("all", key, "marked" if key != "neither" else "unmarked"):
            out[k].update(
                n=1,
                gap=gap,
                before=a.before - b.before,
                tail=a.tail - b.tail,
                early=a.length,
                late=b.length,
                early_tags=a.hits,
                late_tags=b.hits,
                early_tests=a.tests,
                late_tests=b.tests,
                tail_a=a.tail,
                tail_b=b.tail,
            )
        if min(a.length, b.length) >= 8:
            pos = "tag" if min(a.first, b.first) < 8 else "none"
            out["common_" + pos].update(
                n=1, gap=gap, early=a.length - 8, late=b.length - 8
            )
    for p in out.values():
        if "tail" in p:
            assert p["before"] + p["tail"] == p["gap"]
    return dict(out)


def moments(groups, kind):
    nums = [(a.opportunities(kind), b.opportunities(kind)) for a, b in groups]
    counts = tuple(sum(pair[j].hits for pair in groups) for j in (0, 1))
    totals = tuple(sum(q[j] for q in nums) for j in (0, 1))
    denominators = [math.comb(n, k) for n, k in zip(totals, counts, strict=True)]

    @lru_cache(None)
    def empty(a, b):
        return math.prod(
            math.comb(n - u, k) / den
            for n, u, k, den in zip(totals, (a, b), counts, denominators, strict=True)
        )

    probs = [empty(*q) for q in nums]
    masses = [a.length - b.length for a, b in groups]
    out = {}
    for name, weights in (("pairs", [1] * len(groups)), ("gap", masses)):
        mu = math.fsum(w * (1 - p) for w, p in zip(weights, probs))
        var = math.fsum(w * w * p * (1 - p) for w, p in zip(weights, probs))
        var += 2 * math.fsum(
            weights[i]
            * weights[j]
            * (
                empty(nums[i][0] + nums[j][0], nums[i][1] + nums[j][1])
                - probs[i] * probs[j]
            )
            for i in range(len(nums))
            for j in range(i)
        )
        assert var >= -1e-6
        out[name] = (mu, max(0, var))
    return out


def simulate(groups, kind, reps=8192):
    model = moments(groups, kind)
    bags = [
        [i for i, pair in enumerate(groups) for _ in range(pair[j].opportunities(kind))]
        for j in (0, 1)
    ]
    n = [sum(pair[j].hits for pair in groups) for j in (0, 1)]
    obs = {i for i, (a, b) in enumerate(groups) if a.hits or b.hits}
    mass = [a.length - b.length for a, b in groups]
    obs_gap = sum(mass[i] for i in obs)
    freq = []
    delta = []
    rng = random.Random(902105)
    for _ in range(reps):
        taken = set(rng.sample(bags[0], n[0])) | set(rng.sample(bags[1], n[1]))
        freq.append(len(taken))
        delta.append(sum(mass[i] for i in taken))
    res = dict(samples=reps)
    for k, q, y in (("pairs", freq, len(obs)), ("gap", delta, obs_gap)):
        q.sort()
        mu, var = model[k]
        res[k] = dict(
            observed=y,
            expected_milli=round(mu * 1000),
            sd_milli=round(math.sqrt(var) * 1000),
            sample_milli=round(sum(q) * 1000 / reps),
            at_least=sum(v >= y for v in q),
            central=[q[math.ceil(p * reps) - 1] for p in (0.025, 0.975)],
        )
    return res


def run(base, fold):
    store = defaultdict(list)
    types = defaultdict(Counter)
    for panel in dataset(base, fold):
        trials = process(panel)
        if not trials:
            continue
        for arm in ("opus", "sol"):
            matches = []
            for i in range(3):
                t = trials[arm, i]
                row = panel[arm, i]
                a = attempt(t, row)
                if a.status != "ok":
                    matches.append(None)
                    continue
                seq = unpack(row, t)
                k = next((j for j, q in enumerate(seq) if q.family == "write"), None)
                assert (k if k is not None else len(seq) - 1) == a.marks["probable"]
                matches.append(
                    (k, a.user, a.version, seq[k:-1]) if k is not None else None
                )
            for label, i, j in (("primary", 0, 1), ("left", 0, 2), ("right", 1, 2)):
                x, y = matches[i], matches[j]
                if not x or not y or x[0] == y[0] or x[1:3] != y[1:3]:
                    continue
                first, last = sorted((x, y), key=lambda q: q[0])
                z = arm, label
                store[z].append((tagged(first[-1]), tagged(last[-1])))
                for side, record in (("a", first), ("b", last)):
                    other = [q for q in record[-1] if q.family == "other"]
                    c = types[z]
                    c[side + "_other"] += len(other)
                    c[side + "_verb"] += sum(
                        bool(START_LOOK.match(q.command)) for q in other
                    )
    results = {}
    for (arm, label), groups in store.items():
        panel = windows(groups)
        results.setdefault(arm, {})[label] = dict(
            counts=panel,
            other=types[arm, label],
            check=simulate(groups, "check"),
            all=simulate(groups, "all"),
        )
    return results


if __name__ == "__main__":
    guard()
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    a = p.parse_args()
    print(json.dumps(run(a.directory, "test"), sort_keys=True, indent=1))

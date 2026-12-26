"""Post hoc ungated contrasts. No hypothetical second attempt or verifier."""

import argparse
from collections import Counter
from fractions import Fraction as Q
from pathlib import Path
from random import Random

from analysis import DRAWS, SEED, encode, load, schedule
from sources import HERE, check, ids


def stats(x):
    n, a, b, c, d = x
    return {
        "pass_rate_B_minus_A": Q(b - a, n),
        "calls_B_minus_A": Q(d - c, n),
        "calls_per_pass_B_minus_A": Q(d, b) - Q(c, a) if a and b else None,
        "ratio_of_rates": Q(a * d, b * c) if a and b and c else None,
    }


def trial_group(g, rounds):
    def count(arm, key):
        return sum(getattr(g[r, arm].run, key) for r in rounds)

    return (len(rounds), count(0, "y"), count(1, "y"), count(0, "calls"), count(1, "calls"))


def describe(group, rounds):
    tasks = ids()
    order = sorted(group)
    rows = [trial_group(group[t], rounds) for t in order]
    values = list(zip(*rows, strict=True))
    total = tuple(map(sum, values))
    delta = stats(total)
    strata = [
        [i for i, t in enumerate(order) if tasks[t].startswith(repo)]
        for repo in ("django", "sympy")
    ]
    freq = Counter((group[t][r, 0].run.y, group[t][r, 1].run.y) for t in order for r in rounds)
    obs = {k: [] for k in delta}
    rnd = Random(SEED)
    for _ in range(DRAWS):
        take = [i for s in strata if s for i in rnd.choices(s, k=len(s))]
        sample = tuple(sum(map(x.__getitem__, take)) for x in values)
        for k, v in stats(sample).items():
            if v is not None:
                obs[k].append(v)
    ci = {}
    for k, v in obs.items():
        v.sort()
        ci[k] = {
            "undefined": DRAWS - len(v),
            "interval": [v[249], v[9749]] if len(v) == DRAWS else None,
        }
    n, a, b, c, d = total
    return {
        "tasks": len(rows),
        "attempts_per_setup": n,
        "A": {"passes": a, "calls": c, "calls_per_pass": Q(c, a)},
        "B": {"passes": b, "calls": d, "calls_per_pass": Q(d, b)},
        "grade_pairs": [[freq[i, j] for j in range(2)] for i in range(2)],
        "contrasts": delta,
        "bootstrap": ci,
    }


def compare(root):
    panel = load(root)
    s = schedule(panel)
    results = {
        name: describe(s[name][0], rounds)
        for name, rounds in {
            "streams": (1, 2),
            "streams_price": (1,),
            "builder": (1,),
            "opus": (1,),
            "opus_all": (1,),
            "concise": tuple(range(1, 11)),
        }.items()
    }
    check(
        len(
            {
                slot.run
                for groups in panel.values()
                for slots in groups.values()
                for slot in slots.values()
            }
        )
        == 758,
        "repeated measurement",
    )
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--write", action="store_true")
    opts = parser.parse_args()
    target = HERE / "standalone.json"
    data = encode(compare(opts.cache))
    if not target.exists() and opts.write:
        target.write_text(data)
    check(data == target.read_text(), "standalone summary mismatch")
    print("Ungated standalone comparison verified")

"""Independent small examples, exact enumeration and table identities for paper 84."""

import json
import sys
from collections import Counter
from dataclasses import replace
from fractions import Fraction
from itertools import product
from pathlib import Path

R = Path(__file__).resolve().parent
sys.path.insert(0, str(R / "transfer"))
from paired import Attempt, aggregate, compare
from sensitivity import allpairs, landmark, placebo


def load(k):
    return json.loads((R / "outcomes" / (k + ".json")).read_bytes())


def ranks(limit=32):
    total = 0
    for n in range(1, limit + 1):
        for m in range(1, n + 1):
            lt = eq = gt = 0
            for i, j in product(range(m), range(n)):
                lt += i < j
                gt += i > j
                eq += i == j
            total += m * n
            assert lt + eq + gt == n * m
            # Tied positions are given half weight on each side.
            p = Fraction(2 * lt + eq, 2 * m * n)
            assert p == 1 - Fraction(m, 2 * n)
            assert Fraction((lt - gt) * (n - m), m * n) == Fraction((n - m) ** 2, n)
            for first in (False, True):
                assert Fraction(lt + first * eq, m * n) == p + Fraction(
                    1 if first else -1, 2 * n
                )
    return total


def group(project, *xs):
    return [
        Attempt(
            project,
            "ok",
            "same query",
            "run",
            y,
            dict(calls=n, ms=n * 12, input=n * 100, uncached=n * 60, out=n * 5),
            dict(probable=j),
        )
        for n, j, y in xs
    ]


def examples():
    a = group("first", (10, 6, 1), (9, 4, 0), (8, 1, 1))
    b = group("second", (8, 1, 1), (6, 3, 1), (21, 20, 0))
    assert compare(a)["a_calls"] == 9 and compare(a)["a_only"] == 0
    assert compare(a, rank=False)["a_calls"] == 10
    assert compare(a, both=True)["skip_unresolved"] == 1
    assert compare(a, mindiff=3)["skip_small"] == 1
    assert compare(a, (0, 1, 2))["a_calls"] == 8
    assert compare(b, (1, 2))["skip_no_write"] == 1
    for reason, z in [
        ("version", replace(a[0], version="changed")),
        ("user", replace(a[0], user="other")),
        ("tie", a[1]),
        ("structural", replace(a[0], status="structural")),
    ]:
        assert compare([z, a[1]])["skip_" + reason] == 1
    assert compare([a[1], a[1]], ties=True)["tied"] == 1
    v = aggregate([a, b])
    assert v["counts"]["pairs"] == 2 and v["counts"]["pre_gap"] == 4
    assert v["counts"]["a_pass"] == 1 and v["counts"]["b_pass"] == 2
    assert v["change_ppm"]["calls"] == -1125000
    v = allpairs([a, b])
    assert v["scope"] == dict(pairs=4, tasks=2, scale=6)
    assert v["units"]["a_calls"] == (9 + 8 + 8) * 2 + 8 * 6
    assert v["units"]["b_calls"] == (10 + 10 + 9) * 2 + 6 * 6
    v = landmark([a, b], cut=3)
    assert (
        v["n"] == 1
        and v["early_after"] == 5
        and v["late_after"] == 3
        and v["both_late"] == 1
    )
    same = group("same", (11, 1, 1), (11, 3, 1))
    v = placebo([same], reps=51)
    assert v["valid"] == 51 and v["range_ppm"] == [0, 0]
    # Dropping failures would remove all unsuccessful work on the early side.
    assert compare(a)["a_fail_calls"] == 9 and not compare(a)["b_fail_calls"]


def check(z):
    c = Counter(z.get("counts", z.get("units")))
    assert c["total"] == c["pairs"] + sum(
        v for k, v in c.items() if k.startswith("skip_")
    )
    assert c["pairs"] == sum(c[k] for k in ("a_only", "b_only", "both", "neither"))
    for side in ("a", "b"):
        assert c[side + "_pass"] == c[side + "_only"] + c["both"]
        for prefix in (side + "_", side + "_fail_"):
            assert c[prefix + "pre"] + c[prefix + "rest"] == c[prefix + "calls"]
    assert c["pre_gap"] == c["b_pre"] - c["a_pre"]
    assert c["b_calls"] - c["a_calls"] == c["pre_gap"] - (c["a_rest"] - c["b_rest"])
    d = {"pass": Fraction(c["a_pass"] - c["b_pass"], c["pairs"])}
    if min(c["a_pass"], c["b_pass"]):
        for k in ("calls", "ms", "out", "uncached"):
            if c["b_" + k]:
                d[k] = 1 - Fraction(
                    c["a_" + k] * c["b_pass"], c["b_" + k] * c["a_pass"]
                )
    assert d.keys() == z["change_ppm"].keys()
    for k, value in d.items():
        assert abs(z["change_ppm"][k] - value * 1_000_000) <= Fraction(1, 2) + Fraction(
            1, 10**8
        )
    if "units" in z:
        assert z["scope"]["tasks"] * z["scope"]["scale"] == c["pairs"]
    if "sensitivity" in z:
        for k, v in z["sensitivity"].items():
            assert v["samples"] == 4096 and 0 < v["valid"] <= 4096
            for b in ("cluster_ppm", "omit_ppm"):
                assert v[b][0] <= v[b][1]
    return 1


def tables():
    n = 0
    for split, d in load("paired").items():
        for model, x in d.items():
            for key, a in x.items():
                if key != "scope":
                    n += check(a)
                    assert 3 * a["counts"]["total"] == x["scope"]["n"]
            assert (
                x["primary"]["counts"]["pairs"] + x["primary"]["counts"]["skip_tie"]
                == x["ties"]["counts"]["pairs"]
            )
            if split != "test":
                continue
            y = load("order")[model]
            n += check(y["all"])
            g = y["landmark"]
            assert (
                g["eligible"] == g["ended"] + g["both_early"] + g["both_late"] + g["n"]
            )
            assert (
                g["early_all"] - g["early_after"]
                == g["late_all"] - g["late_after"]
                == g["n"] * g["threshold"]
            )
            assert (
                y["placebo"]["pairs"] == g["eligible"] == x["ties"]["counts"]["pairs"]
            )
    for model, x in load("transfer_pairs").items():
        r = load("external")[model + "_all"]
        assert (r["n"], r["attempts"], r["out"]) == (
            x["scope"]["calls"],
            x["scope"]["attempts"],
            x["scope"]["out"],
        )
        for k in ("first", "second", "all"):
            n += check(x[k])
    return n


if __name__ == "__main__":
    examples()
    print("Verified", ranks(), "rank pairs and", tables(), "published contrasts.")

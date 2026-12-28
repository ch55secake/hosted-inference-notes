"""Recheck compiler observations and the client experiment using inert data only."""

import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import permutations, product
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parent))
from base import FORMS, LIBS, ROOT, SCRIPT, f, inputs, shape
from checker import Policy
from results import encoded, load, matrix, results
from series import ARMS, plan


def schedules():
    cases = 0
    for g, h, slow, fast in product(range(12), repeat=4):
        if fast > slow:
            continue

        def finish(d, early):
            return max(g + h, (0 if early else g) + d)

        def gain(d):
            return min(g, max(d - h, 0))

        assert gain(slow) == finish(slow, False) - finish(slow, True)
        assert 0 <= gain(slow) - gain(fast) <= slow - fast
        sum_both = finish(slow, False) - finish(fast, True)
        duplicate = gain(slow) + finish(slow, False) - finish(fast, False)
        assert duplicate - sum_both == gain(slow) - gain(fast)
        cases += 1
    return cases


def states():
    seen = set()
    for form in FORMS:
        shape(form)
        for lib in LIBS:
            versions = [inputs(lib, i) for i in range(6)]
            assert [f.accepts(x) for x in versions] == [
                False,
                False,
                True,
                False,
                False,
                True,
            ]
            for state in versions:
                assert f.identity(state) not in seen
                seen.add(f.identity(state))
            for case in (
                "direct",
                "reverse",
                "dependent",
                "rescue",
                "diagnostic",
                "drift",
                "rejected",
            ):
                patch, a, b, finish = f.fixture(case)
                initial = f.ORIGINAL | {f.CONFIG: versions[0][f.CONFIG]}
                finish[f.CONFIG] = versions[0][f.CONFIG]
                assert json.loads(a + b) == dict(patchText=patch)
                assert (f.preview(a, initial) is None) == (case == "reverse")
                assert (f.preview(a + b, initial) is None) == (case == "rejected")
                for m in ("early", "final"):

                    def fake(_, x):
                        return dict(ok=f.accepts(x), version=f.identity(x))

                    p = Policy(m, None, fn=fake, start=initial)
                    try:
                        for ch in a:
                            p.feed(ch)
                        assert len(p.jobs) == int(m == "early" and case != "reverse")
                        for ch in b:
                            p.feed(ch)
                        if case == "rejected":
                            assert not p.accepted and not p.reply
                        else:
                            p.on_apply(lambda: finish)
                            assert p.accepted == fake(None, finish)
                            assert len(p.jobs) == 1 + int(
                                case == "drift"
                                or (m == "early" and case in ("dependent", "rescue"))
                            )
                    finally:
                        p.close()
    shape("global")
    assert all(getattr(f, k) == v for k, v in SCRIPT.items())
    return len(seen)


def validation():
    records = load("matrix")
    table, labels = matrix(records)
    unique = set()
    failures = Counter()
    for r in records:
        i, j = r["start"], r["end"]
        group = (r["build"], r["library"], r["form"], r["context"])
        tag = group + (i, j)
        assert tag not in unique
        unique.add(tag)
        broken = (
            r["form"] == "global"
            and r["build"] in ("local", "7.0.2")
            and i != j
            and i % 2 == j % 2
        )
        assert r["matches"] != broken
        if broken:
            assert r["unchanged"]
            label = (
                "missed"
                if not r["status"]
                else ("retained" if not r["reference"] else "changed_error")
            )
            failures[r["build"], label] += 1
    assert failures == {
        ("7.0.2", "missed"): 8,
        ("7.0.2", "retained"): 8,
        ("7.0.2", "changed_error"): 8,
        ("local", "missed"): 4,
        ("local", "retained"): 4,
    }
    assert sum(c["n"] for c in table.values()) == len(unique) == 480
    assert sum(c["n"] for k, c in table.items() if k.startswith("7.1.2_")) == 288
    assert labels
    return len(unique)


def independent(z):
    # Re-form the pairs in reverse row order, independently of the planned schedule.
    ledger = defaultdict(dict)
    rows = load("client")
    assert len(list(plan())) == len(rows) == 424
    for r in reversed(rows):
        if r["case"] not in ("direct", "reverse"):
            continue
        key = f"{r['form']}_{r['lib']}_{r['case']}_{r['gap_ms']}"
        ledger[key].setdefault(r["block"], {})[r["arm"]] = r
    assert set(ledger) == set(z["cells"])
    pairs = 0
    for key, bs in ledger.items():
        v = z["cells"][key]
        assert len(bs) == v["blocks"]
        following = Counter()
        for block in bs.values():
            assert set(block) == set(ARMS)
            order = sorted(ARMS, key=lambda name: block[name]["order"])
            following.update(zip(order, order[1:]))
        assert following == dict.fromkeys(permutations(ARMS, 2), len(bs) // 4)
        for k, before, after in [
            ("early_ready", 2, 3),
            ("early_fresh", 0, 1),
            ("reuse_final", 0, 2),
            ("reuse_early", 1, 3),
            ("joint", 0, 3),
            ("early_vs_reuse", 2, 1),
        ]:
            for field in (
                "interval_us",
                "process_us",
                "residue_us",
                "job_us",
                "waiting_us",
            ):

                def val(b, i):
                    row = b[ARMS[i]]
                    if field == "job_us":
                        (job,) = row["trace"]
                        return job["end_us"] - job["begin_us"]
                    return row[field]

                x = v[k][field]
                change = [
                    val(group, before) - val(group, after) for group in bs.values()
                ]
                den = sum(val(group, before) for group in bs.values())
                assert x["baseline"] == den and sum(change) == x["saved"]
                assert (
                    median(change) == x["median"]
                    and sum(num > 0 for num in change) == x["wins"]
                )
                if den:
                    assert abs(
                        Fraction(sum(change) * 10**6, den) - x["ppm"]
                    ) <= Fraction(1, 2) + Fraction(1, 10**8)
                else:
                    assert x["ppm"] is None
                pairs += 1
    assert pairs == 480
    assert z["scope"] == dict(
        sessions=424,
        requests=848,
        jobs=436,
        passing=392,
        failing=24,
        refused=8,
        reports=416,
        discarded=20,
        replaced=16,
    )
    return pairs


def main():
    if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode):
        raise SystemExit("Use python3 -ISB")
    z = results()
    assert encoded(z).encode() == (ROOT / "outcomes/results.json").read_bytes()
    print(
        "Validated",
        schedules(),
        "schedules,",
        states(),
        "input states,",
        validation(),
        "compiler comparisons and",
        independent(z["client"]),
        "client contrasts.",
    )


if __name__ == "__main__":
    main()

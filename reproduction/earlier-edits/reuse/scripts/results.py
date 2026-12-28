"""Reduce the fixed compiler and client trials without launching either program."""

import json
import sys
from collections import Counter, defaultdict
from itertools import permutations
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parent))
from base import FORMS, LIBS, ROOT, VERSIONS, f, inputs, shape, transitions
from plan import one
from series import ARMS, CASES, CONTROL, SETTINGS, bench, plan


def load(name, folder=ROOT / "outcomes"):
    return [
        json.loads(s) for s in (folder / (name + ".jsonl")).read_bytes().splitlines()
    ]


def matrix(rows):
    by = defaultdict(Counter)
    keys = []
    labels = {}
    for ver in VERSIONS:
        for form in FORMS:
            for lib in LIBS:
                for i, j in transitions(ver):
                    for kind in (
                        ("inplace", "relocated") if ver == "7.1.2" else ("inplace",)
                    ):
                        keys.append((ver, form, lib, i, j, kind))
    assert len(keys) == 480
    for r, key in zip(rows, keys, strict=True):
        assert (
            tuple(r[k] for k in ("build", "form", "library", "start", "end", "context"))
            == key
        )
        ver, form, lib, i, j, kind = key
        shape(form)
        same_rates = i // 2 == j // 2
        same_contract = i % 2 == j % 2
        start, end = inputs(lib, i), inputs(lib, j)
        assert f.accepts(start) == (r["prior"] == 0) and f.accepts(end) == (
            r["reference"] == 0
        )
        for k, ref in [(i, r["old"]), (j, r["expected"])]:
            label = ver, form, lib, k
            assert labels.setdefault(label, ref) == ref
        assert all(
            (r[x] == 0) == (r[y] == f.digest(b""))
            for x, y in [
                ("status", "observed"),
                ("prior", "old"),
                ("reference", "expected"),
            ]
        )
        match = (r["status"], r["observed"]) == (r["reference"], r["expected"])
        old = (r["status"], r["observed"]) == (r["prior"], r["old"])
        assert match == r["matches"] and old == r["unchanged"]
        tag = (
            "both"
            if not (same_rates or same_contract)
            else (
                "rates"
                if not same_rates
                else "contract"
                if not same_contract
                else "identical"
            )
        )
        z = by[ver + "_" + kind + "_" + form]
        z.update(n=1, equal=match, mismatched=not match)
        z.update({tag: 1, tag + "_disagree": int(not match)})
        if not match:
            z.update(
                stale=old,
                missed=r["status"] == 0 and r["reference"] > 0,
                retained=r["reference"] == 0 and r["status"] > 0,
                changed_error=r["status"] > 0 and r["reference"] > 0,
            )
    for z in by.values():
        assert z["missed"] + z["retained"] + z["changed_error"] == z["mismatched"]
        assert sum(z[k] for k in ("both", "rates", "contract", "identical")) == z["n"]
    return by, labels


def diff(before, after):
    assert len(before) == len(after) > 0 and min(*before, *after) >= 0
    change = [x - y for x, y in zip(before, after, strict=True)]
    d = sum(before)
    assert sum(change) == d - sum(after)
    return dict(
        pairs=len(change),
        wins=sum(v > 0 for v in change),
        baseline=d,
        saved=sum(change),
        median=median(change),
        minimum=min(change),
        maximum=max(change),
        ppm=round(sum(change) * 1e6 / d) if d else None,
    )


def compute(rows, labels):
    groups = defaultdict(list)
    for r, key in zip(rows, bench(), strict=True):
        form, lib, b, order = key
        assert (r["form"], r["library"], r["block"], tuple(r["order"])) == key
        assert r["diagnostic"] == labels["7.1.2", form, lib, 2]
        assert set(r["us"]) == set(order) and all(v > 0 for v in r["us"].values())
        groups[form, lib].append(r)
    out = {}
    for (form, lib), group in groups.items():
        assert Counter(tuple(v["order"]) for v in group) == dict.fromkeys(
            permutations(("fresh", "empty", "ready")), 2
        )
        costs = {k: [r["us"][k] for r in group] for k in ("fresh", "empty", "ready")}
        seed = [r["seed_us"] for r in group]
        size = [r["seed_bytes"] for r in group]
        gain = diff(costs["fresh"], costs["ready"])
        breakeven = sum(seed) // gain["saved"] + 1 if gain["saved"] > 0 else None
        out[form + "_" + lib] = dict(
            trials=len(group),
            seed_size=[min(size), max(size)],
            seed_total=sum(seed),
            median_us={k: median(v) for k, v in (costs | dict(seed=seed)).items()},
            reuse=gain,
            prime=diff(costs["empty"], costs["ready"]),
            first=diff(
                costs["fresh"],
                [x + y for x, y in zip(seed, costs["ready"], strict=True)],
            ),
            breakeven=breakeven,
        )
    assert len(out) == 4
    return out


def compare(blocks):
    assert len(blocks) in (4, 12)
    n = len(blocks)

    def arm(name):
        return [b[name] for b in blocks]

    def vector(name, field):
        return [cost(r, field) for r in arm(name)]

    def cost(r, k):
        if k == "job_us":
            return r["trace"][0]["end_us"] - r["trace"][0]["begin_us"]
        return r[k]

    fields = ("interval_us", "process_us", "waiting_us", "residue_us", "job_us")
    c = {
        "blocks": n,
        "body_sizes_equal": sum(
            len({tuple(v["body_sizes"]) for v in d.values()}) == 1 for d in blocks
        ),
    }
    for name in ARMS:
        values = arm(name)
        assert Counter(r["order"] for r in values) == dict.fromkeys(range(4), n // 4)
        c[name] = {k: median(vector(name, k)) for k in (*fields, "gap_us")}
        c[name]["finished_during_gap"] = sum(
            r["trace"][0]["end_us"] < r["last_us"] for r in values
        )
    order = Counter((k, k2) for d in blocks for k, k2 in zip(list(d), list(d)[1:]))
    assert order == dict.fromkeys(permutations(ARMS, 2), n // 4)
    for tag, l, r in [
        ("early_ready", "ready_final", "ready_early"),
        ("early_fresh", "fresh_final", "fresh_early"),
        ("reuse_final", "fresh_final", "ready_final"),
        ("reuse_early", "fresh_early", "ready_early"),
        ("early_vs_reuse", "ready_final", "fresh_early"),
        ("joint", "fresh_final", "ready_early"),
    ]:
        c[tag] = {k: diff(vector(l, k), vector(r, k)) for k in fields}
    for k in fields:
        total = c["joint"][k]["saved"]
        assert total == c["reuse_final"][k]["saved"] + c["early_ready"][k]["saved"]
        assert total == c["early_fresh"][k]["saved"] + c["reuse_early"][k]["saved"]
    return c


def clients(rows, labels):
    scope = Counter()
    table = defaultdict(lambda: defaultdict(dict))
    by_case = defaultdict(Counter)
    for row, key in zip(rows, plan(), strict=True):
        form, lib, case, gap, block, place, arm = key
        assert (
            tuple(
                row[k]
                for k in ("form", "lib", "case", "gap_ms", "block", "order", "arm")
            )
            == key
        )
        assert row["mode"] == arm.split("_")[1] and (
            row["seed_bytes"] > 0
        ) == arm.startswith("ready_")
        shape(form)
        one(row)
        change, x, y, final = f.fixture(case)
        assert f.encode(dict(patchText=change)).decode() == x + y
        if lib == "default":
            final[f.CONFIG] = f.DEFAULTS
        assert row["expected"] == f.identity(final)
        assert (row["first_bytes"], row["remaining_bytes"]) == (
            len(x.encode()),
            len(y.encode()),
        )
        states = {f.identity(inputs(lib, i)): i for i in range(6)}
        assert len(states) == 6
        for job in row["trace"]:
            i = states[job["version"]]
            assert labels["7.1.2", form, lib, i] == job["diagnostic"]
            assert job["verdict"] == f.accepts(inputs(lib, i))
        target = table[form, lib, case, gap][block]
        assert arm not in target
        target[arm] = row
        for counter in (scope, by_case[case]):
            counter.update(
                sessions=1,
                requests=row["requests"],
                jobs=row["jobs"],
                passing=row["verdict"] is True,
                failing=row["verdict"] is False,
                refused=row["verdict"] is None,
                reports=row["used"] is not None,
                discarded=sum(not j["used"] for j in row["trace"]),
                replaced=row["jobs"] == 2,
            )
    cells = {}
    for (form, lib, case, gap), groups in table.items():
        for g in groups.values():
            assert set(g) == set(ARMS[2:] if case in CONTROL else ARMS)
            for k in (
                "expected",
                "used",
                "status",
                "diagnostic",
                "verdict",
                "first_bytes",
                "remaining_bytes",
            ):
                assert len({r[k] for r in g.values()}) == 1
        if case in CONTROL:
            continue
        assert len(groups) == (12 if (case, gap) == CASES[0] else 4)
        cells[f"{form}_{lib}_{case}_{gap}"] = compare(list(groups.values()))
    assert len(cells) == len(CASES) * len(SETTINGS)
    assert scope["sessions"] == 424 and scope["requests"] == 848
    assert scope["jobs"] == scope["discarded"] + scope["reports"]
    assert scope["reports"] == scope["passing"] + scope["failing"]
    return dict(scope=scope, by_case=by_case, cells=cells)


def results(path=ROOT / "outcomes"):
    transitions_report, labels = matrix(load("matrix", path))
    timings = compute(load("service", path), labels)
    observed = clients(load("client", path), labels)
    return dict(matrix=transitions_report, service=timings, client=observed)


def encoded(z):
    return json.dumps(z, indent=1, sort_keys=True, allow_nan=False) + "\n"


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Keep assertions enabled")
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "outcomes"
    print(encoded(results(folder)), end="")

"""A fully balanced three-arm comparison with separate invalidation controls."""

from collections import Counter, defaultdict
from itertools import permutations
from statistics import median

MODES = ("post", "final", "early")
ORDERS = list(permutations(MODES))
LIBRARIES = ("minimal", "default")


def plan():
    for b in range(12):
        for j, lib in enumerate(LIBRARIES if b % 2 == 0 else reversed(LIBRARIES)):
            for k, (case, gap) in enumerate(
                [("direct", 500), ("direct", 100), ("reverse", 500), ("direct", 0)]
            ):
                if b >= 6 and k:
                    continue
                for rank, mode in enumerate(ORDERS[(b + k + LIBRARIES.index(lib)) % 6]):
                    yield lib, case, gap, mode, b, rank
    for lib in LIBRARIES:
        for j, case in enumerate(
            ("diagnostic", "dependent", "rescue", "drift", "rejected")
        ):
            for rank, m in enumerate(ORDERS[j]):
                yield lib, case, 100, m, 0, rank


def one(r):
    x = r["trace"]
    assert r["requests"] == 2 and r["tools"] == 1 and len(r["body_sizes"]) == 2
    assert r["jobs"] == len(x)
    assert 0 < r["first_us"] <= r["last_us"] < r["interval_us"] < r["process_us"]
    assert r["last_us"] - r["first_us"] == r["gap_us"]
    assert r["interval_us"] - r["last_us"] == r["residue_us"]
    assert r["gap_us"] >= r["gap_ms"] * 1000 - 500
    for j in x:
        assert 0 <= j["launch_us"] <= j["begin_us"] <= j["end_us"]
        assert j["verdict"] is (
            j["diagnostic"]
            == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        )
        lo = dict(arguments=r["last_us"], section=r["first_us"], accepted=r["hook_us"])[
            j["reason"]
        ]
        assert j["launch_us"] >= lo
    case, mode = r["case"], r["mode"]
    if case == "rejected":
        assert not any(z["used"] for z in x)
        assert (
            r["status"] != "completed"
            and r["used"] is r["verdict"] is r["waiting_us"] is r["hook_us"] is None
        )
        assert len(x) == (mode == "early")
        return
    assert r["status"] == "completed" and r["used"] == r["expected"]
    assert r["verdict"] == (case in ("direct", "reverse", "rescue"))
    assert r["last_us"] <= r["hook_us"] <= r["interval_us"]
    assert r["waiting_us"] >= 0 and r["hook_us"] + r["waiting_us"] <= r["interval_us"]
    (used,) = [j for j in x if j["used"]]
    assert (used["version"], used["diagnostic"], used["verdict"]) == (
        r["used"],
        r["diagnostic"],
        r["verdict"],
    )
    assert used["end_us"] <= r["hook_us"] + r["waiting_us"]
    repeat = (case == "drift" and mode != "post") or (
        case in ("dependent", "rescue") and mode == "early"
    )
    assert len(x) == 1 + repeat
    first = (
        "accepted"
        if mode == "post"
        else "arguments"
        if mode == "final" or case == "reverse"
        else "section"
    )
    assert x[0]["reason"] == first
    if repeat:
        assert (
            not x[0]["used"]
            and x[0]["version"] != used["version"]
            and x[0]["verdict"] != used["verdict"]
        )


def summary(rows):
    assert len(rows) == len(list(plan()))
    blocks = defaultdict(lambda: defaultdict(dict))
    controls = Counter()
    for r, p in zip(rows, plan(), strict=True):
        assert (
            r["lib"],
            r["case"],
            r["gap_ms"],
            r["mode"],
            r["block"],
            r["order"],
        ) == p
        one(r)
        name = f"{p[0]}_{p[1]}_{p[2]}"
        blocks[name][p[4]][p[3]] = r
        controls.update(
            sessions=1,
            requests=r["requests"],
            jobs=r["jobs"],
            completed=r["status"] == "completed",
            refused=r["status"] != "completed",
            reports=r["used"] is not None,
            passing=r["verdict"] is True,
            failing=r["verdict"] is False,
            discarded=r["jobs"] - int(r["used"] is not None),
            superseded=r["jobs"] == 2,
            produced=len(r["trace"]),
        )
    out = {}
    for name, pairs in blocks.items():
        assert all(set(x) == set(MODES) for x in pairs.values())
        z = {"n": len(pairs)}
        for block in pairs.values():
            for k in [
                "expected",
                "verdict",
                "diagnostic",
                "status",
                "used",
                "remaining_bytes",
                "first_bytes",
            ]:
                assert len({v[k] for v in block.values()}) == 1
        if len(pairs) == 1:
            continue
        z["same_sizes"] = sum(
            len(set(tuple(r["body_sizes"]) for r in b.values())) == 1
            for b in pairs.values()
        )
        for mode in MODES:
            group = [p[mode] for p in pairs.values()]
            z[mode] = {
                k: median(x[k] for x in group)
                for k in (
                    "process_us",
                    "interval_us",
                    "waiting_us",
                    "residue_us",
                    "gap_us",
                )
            }
            z[mode]["job_us"] = median(
                x["trace"][0]["end_us"] - x["trace"][0]["begin_us"] for x in group
            )
            z[mode]["before_last"] = sum(
                x["trace"][0]["end_us"] < x["last_us"] for x in group
            )
            assert Counter(r["order"] for r in group) == dict.fromkeys(
                [0, 1, 2], len(group) // 3
            )
        for label, left, right in [
            ("gain", "final", "early"),
            ("vs_post", "post", "early"),
            ("dispatch", "post", "final"),
        ]:
            d = {}
            for key in ("interval_us", "process_us", "residue_us", "waiting_us"):
                delta = sorted(q[left][key] - q[right][key] for q in pairs.values())
                total = sum(q[left][key] for q in pairs.values())
                d[key] = dict(
                    positive=sum(v > 0 for v in delta),
                    median=median(delta),
                    low=delta[0],
                    high=delta[-1],
                    lower=delta[2] if len(delta) == 12 else delta[0],
                    upper=delta[-3] if len(delta) == 12 else delta[-1],
                    sum=sum(delta),
                    before=total,
                    ppm=round(1e6 * sum(delta) / total) if total else None,
                )
            z[label] = d
        out[name] = z
    return {"scope": dict(controls), "cells": out}

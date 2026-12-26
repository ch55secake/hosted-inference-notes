"""Reprice the paired retry requests from numeric decisions and separate grades."""

import argparse
import json
from collections import Counter
from math import isfinite
from random import Random
from statistics import median

from audit_retry import decisions, selected_hashes
from cohort import ARMS, SIZES
from repeat import HERE
from select_replies import RULES

# isort: split
from online import rows

SEED = 261220
DRAWS = 10000


def index(r):
    return {t["arm"]: t for t in r["trials"]}


def same(a, b):
    return all(a[k] == b[k] for k in ("token_sha", "answer_sha", "output", "stopped"))


def ns(ms):
    assert isfinite(ms) and ms > 0
    return round(ms * 1e6)


def attempts(row, grade, mode):
    assert grade["id"] == row["id"] and grade["n"] >= 8
    assert selected_hashes(row) == set(grade["reserved"]) == set(grade["recheck"])
    models = index(row)
    out = {}
    for policy in [*models, *RULES]:
        method = "verify" if policy in RULES else policy
        t = models[method]
        answer = row["visible"][method]
        extra = 0
        edited = False
        if policy == "token":
            extra = t["edit_ns"]
        if policy in row["edits"]:
            note = row["edits"][policy]
            extra += ns(note["wall_ms"])
            if note["confirm"]:
                extra += ns(note["confirm"]["check_ms"])
            if note["use"]:
                answer = note["confirm"]
                edited = True
        status = grade[mode][answer["sha"]]
        visible = answer["green"]
        checked = ns(row["visible"][method]["check_ms"])
        elapsed = t["total_ns"] + checked + ns(row["feedback_ms"]) + extra
        out[policy] = {
            "solved": int(visible and status["blind"]),
            "false": int(visible and not status["blind"]),
            "audit_timeouts": int(status["timed_out"]),
            "green": int(visible),
            "changed": int(edited),
            "reply_copy": int(t["answer_sha"] == row["before_sha"]),
            "input": t["input"],
            "output": t["output"],
            "stopped": int(t["stopped"]),
            "total_ns": t["total_ns"],
            "decode_ns": t["decode_ns"],
            "pre_ns": t["pre_ns"],
            "verify_ns": t["verify_ns"],
            "checks_ns": checked,
            "extra_ns": extra,
            "feedback_ns": ns(row["feedback_ms"]),
            "serial_ns": elapsed,
        }
        assert out[policy]["solved"] + out[policy]["false"] == int(visible)
    return out


def totals(records):
    total = Counter()
    for record in records:
        total.update(record)
    assert total["solved"] + total["false"] == total["green"]
    total["median_ms"] = median(r["total_ns"] for r in records) / 1e6
    total["requests"] = len(records)
    return dict(total)


def pct(a, b):
    return 100 * (1 - a / b)


def compare(cohort, p, q):
    data = [(trial[p], trial[q]) for trial in cohort]
    values = [
        (
            a["solved"] - b["solved"],
            a["false"] - b["false"],
            a["total_ns"],
            b["total_ns"],
            a["serial_ns"],
            b["serial_ns"],
        )
        for a, b in data
    ]
    n = len(data)

    def aggregate(v):
        wins, false, ta, tb, sa, sb = map(sum, zip(*v, strict=True))
        return 100 * wins / n, 100 * false / n, pct(ta, tb), pct(sa, sb)

    rng = Random(SEED)
    samples = [aggregate(rng.choices(values, k=n)) for _ in range(DRAWS)]
    names = ("solved_pp", "false_pp", "saved_inference_pct", "saved_serial_pct")
    report = {}
    for name, value, draws in zip(
        names, aggregate(values), zip(*samples, strict=True), strict=True
    ):
        ordered = sorted(draws)
        report[name] = {"value": value, "ci95": [ordered[249], ordered[9749]]}
    report.update(
        gains=sum(a["solved"] > b["solved"] for a, b in data),
        losses=sum(a["solved"] < b["solved"] for a, b in data),
        faster=sum(a["total_ns"] < b["total_ns"] for a, b in data),
        faster_serial=sum(a["serial_ns"] < b["serial_ns"] for a, b in data),
    )
    return report


def behavior(records):
    statuses = {}
    changes = []
    for row in records:
        a = index(row)
        t, ref = a["verify"], a["ordinary"]
        b = t["block"]
        name = (
            "accepted"
            if t["accepted"]
            else "ineligible"
            if not b
            else "low_margin"
            if b["match"]
            else "mismatch"
        )
        match = same(t, ref)
        if not match:
            changes.append(row["id"])
        stats = statuses.setdefault(name, Counter())
        stats.update(
            n=1,
            equal=int(match),
            copies=int(ref["answer_sha"] == row["before_sha"]),
            faster=int(t["total_ns"] < ref["total_ns"]),
            ordinary_ns=ref["total_ns"],
            verify_ns=t["total_ns"],
            block_ns=t["verify_ns"],
            out=ref["output"],
        )
    return {
        "cases": statuses,
        "differences": changes,
        "equal": len(records) - len(changes),
    }


def local(records, name):
    out = Counter()
    for r in records:
        if name == "token":
            out["generated"] += len(index(r)["verify"]["variants"])
        if e := r["edits"].get(name):
            out.update(
                considered=1,
                examined=e["examined"],
                valid_runs=e["runs"],
                timed_out=e["timeouts"],
                aborted=int(e["aborted"]),
                outer=int(e["worker_timeout"]),
                found=int(e["picked"] is not None),
                accepted=int(e["use"]),
            )
    return out


def estimate(records, grades, size):
    assert len(records) == len(grades) > 0
    assert len({r["id"] for r in records}) == len(records)
    expected = set(ARMS[size]) | set(RULES)

    def outcomes(mode):
        cohort = [attempts(r, g, mode) for r, g in zip(records, grades, strict=True)]
        assert all(set(t) == expected for t in cohort)
        for trial in cohort:
            for arm in RULES:
                assert trial[arm]["solved"] >= trial["verify"]["solved"]
        tables = {p: totals([r[p] for r in cohort]) for p in sorted(expected)}
        return cohort, tables

    data, report = outcomes("reserved")
    _, slow = outcomes("recheck")
    tests = [
        ("verify", "ordinary"),
        ("token", "ordinary"),
        ("tree", "ordinary"),
        ("token", "tree"),
    ]
    if "change" in expected:
        tests += [("change", "ordinary"), ("token", "change")]
    paired = {p + "-vs-" + q: compare(data, p, q) for p, q in tests}
    result = behavior(records)
    faster = paired["verify-vs-ordinary"]["saved_inference_pct"]
    equal = result["equal"] == len(records)
    timed = report["verify"]["total_ns"]
    return {
        "size": size,
        "starts": len(records),
        "shadow": sum(r["shadow"] for r in records),
        "budget_overlap": sum(r["overlap"] for r in records),
        "reserved": sum(g["n"] for g in grades),
        "threshold": records[0]["trials"][0]["threshold"],
        "measured_model_calls": sum(len(r["trials"]) for r in records),
        "launches": sum(t["attempts"] for r in records for t in r["trials"]),
        "main": report,
        "longer_audit": {
            p: {k: d[k] for k in ("solved", "false", "audit_timeouts")}
            for p, d in slow.items()
        },
        "paired": paired,
        "agreement": result,
        "local": {name: local(records, name) for name in RULES},
        "ratio": report["ordinary"]["total_ns"] / timed,
        "favorable": equal and faster["ci95"][0] > 0,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("size", choices=SIZES)
    a = p.parse_args()
    if not __debug__:
        p.error("Enable assertions")
    print(
        json.dumps(
            estimate(decisions(a.size), rows(HERE / f"grades-{a.size}.jsonl"), a.size),
            sort_keys=True,
            indent=2,
        )
    )

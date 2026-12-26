"""Audit newly confirmed ambiguous spellings after the visible commitment."""

import argparse
import sys
from pathlib import Path
from time import perf_counter_ns

from records import GATE, digest, encode, load_decisions, membership, rows, sha
from visible import inputs, match, run, unfence


def load_repeat():
    # The original dispatcher also adjusts sys.path. Keep that import
    # local so the two studies' identically named estimators never collide.
    before = sys.path[:]
    try:
        sys.path.insert(0, str(GATE))
        from audit import repeat

        return repeat
    finally:
        sys.path[:] = before


repeat = load_repeat()


def validate_cases(task, label, previous):
    assert label["id"] == task["id"] == previous["id"]
    shown = {tuple(x.split()) for x, _ in task["examples"]}
    reserved = {tuple(x.split()) for x, _ in label["tests"]}
    assert len(shown) == 4 and shown.isdisjoint(reserved)
    assert len(reserved) == len(label["tests"]) == previous["n"] >= 8
    assert previous["reserved"].keys() == previous["recheck"].keys()


def score_one(task, held, r, label, previous, *, judge=run, longer=repeat):
    match(task, held, r)
    validate_cases(task, label, previous)
    if "all" not in r["skip"] or "unique" in r["skip"]:
        return None
    assert r["search"]["n"] > 1
    value = r["confirm"]["sha"]
    text = unfence(held["event"]["source_pick"])
    assert sha(text) == value
    reused = value in previous["reserved"]
    if reused:
        short = previous["reserved"][value]
        relaxed = previous["recheck"][value]
        elapsed = second_us = 0
    else:
        proposed = {value: text}
        report = judge("audit", label, proposed)
        assert report["id"] == r["id"]
        assert report["blind_n"] == previous["n"]
        assert list(report["outcomes"]) == [value]
        short = report["outcomes"][value]
        elapsed = round(1000 * report["wall_ms"])
        start = perf_counter_ns()
        extra = longer(task, label, proposed)
        second_us = round((perf_counter_ns() - start) / 1000)
        assert list(extra) == [value]
        relaxed = extra[value]
    return {
        "id": r["id"],
        "n": previous["n"],
        "sha": value,
        "reused": reused,
        "reserved": short,
        "recheck": relaxed,
        "reserved_us": elapsed,
        "recheck_us": second_us,
    }


def audit(root, out, resume):
    if sys.platform != "darwin" or sys.version_info[:2] != (3, 13) or not __debug__:
        raise RuntimeError("Requires macOS, Python 3.13 and enabled assertions")
    fixed = load_decisions()
    data = inputs(root)
    for (task, held), r in zip(data, fixed, strict=True):
        match(task, held, r)
    if out.exists() != resume:
        raise FileExistsError("Use a new file or resume a partial ledger")
    manifest = membership()
    label_file = root / "labels.jsonl"
    assert digest(label_file) == manifest["labels_sha"]
    labels = rows(label_file)
    grades = rows(GATE / "grades.jsonl")
    assert sum(p["n"] for p in grades) == manifest["reserved"]
    done = rows(out) if resume else []
    if resume:
        assert out.read_bytes().endswith(b"\n")
    i = 0
    with out.open("a" if resume else "x") as stream:
        for (t, h), r, label, prior in zip(data, fixed, labels, grades, strict=True):
            if "all" in r["skip"] and "unique" not in r["skip"] and i < len(done):
                assert (
                    done[i]["id"] == t["id"] and done[i]["sha"] == r["confirm"]["sha"]
                )
                i += 1
                continue
            score = score_one(t, h, r, label, prior)
            if score is not None:
                print(encode(score), file=stream, flush=True)
                i += 1
    result = rows(out)
    assert i == len(result)
    print(
        "Audited",
        i,
        "proposals, reused",
        sum(r["reused"] for r in result),
        "prior grades",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--resume", action="store_true")
    a = p.parse_args()
    audit(a.root, a.out, a.resume)

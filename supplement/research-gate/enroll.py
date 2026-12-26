"""Freeze one eligible submission per new training problem, without developer fixes."""

import argparse
import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPLICE = HERE.parent / "research-splice"
sys.path.insert(0, str(SPLICE))

import tasks
from experiment import save
from membership import entry

TARGET = 384
PREFIX = 480


def fields(task):
    return (
        task["group"],
        task["id"],
        task["source"].strip(),
        " ".join(task["goal"].split()).casefold(),
    )


def prior(db):
    old = json.loads((SPLICE / "membership.json").read_text())
    for split in ("dev", "test"):
        for key, group, *_ in old[split]["items"]:
            yield packet(db, key, group, 0 if split == "dev" else 2, basic=True)


def packet(db, key, group, split, basic=False):
    src, pid = db.execute(
        "SELECT buggy_code, problem_id FROM bugs WHERE "
        "problem_id=? AND id=? AND active AND language=5 AND split=?",
        (group, key, split),
    ).fetchone()
    assert pid == group
    (text,) = db.execute(
        "SELECT text FROM problems WHERE problem_id=?", (group,)
    ).fetchone()
    goal = tasks.clean(text)
    if basic:
        return dict(id=key, group=group, source=src, goal=goal)
    assert not tasks.OMIT.search(text) and not tasks.OMIT.search(src)
    assert not tasks.RELAXED.search(text)
    shown, blind = tasks.cases(db, group)
    return (
        dict(id=key, group=group, source=src, examples=shown, goal=goal),
        dict(id=key, tests=blind),
    )


def enroll(db, out, rebuild):
    out.mkdir(exist_ok=True, parents=True)
    if rebuild:
        expected = json.loads((HERE / "membership.json").read_text())
        pool = [packet(db, i, g, 0) for i, g, *_ in expected["items"]]
    else:
        pool = list(zip(*tasks.prepare(db, 0, PREFIX, 1, 3), strict=True))
    bank = [set(z) for z in zip(*(fields(t) for t in prior(db)), strict=True)]
    chosen, skipped = [], Counter()
    for task, label in pool:
        values = fields(task)
        conflicts = [
            name
            for name, value, used in zip(
                ("problem", "record", "source", "statement"),
                values,
                bank,
                strict=True,
            )
            if value in used
        ]
        if conflicts:
            skipped[conflicts[0]] += 1
            continue
        for value, used in zip(values, bank, strict=True):
            used.add(value)
        chosen.append((task, label))
        if len(chosen) == TARGET:
            break
    assert len(chosen) == TARGET
    save(out / "tasks.jsonl", [t for t, _ in chosen])
    save(out / "labels.jsonl", [l for _, l in chosen])
    manifest = entry(out)
    manifest["reserved"] = sum(len(l["tests"]) for _, l in chosen)
    assert len({r[1] for r in manifest["items"]}) == TARGET
    print(len(chosen), "eligible starts,", manifest["reserved"], "reserved checks")
    if rebuild:
        assert manifest == expected
        print("Membership and input bytes reproduced")
    else:
        print("Excluded from prefix", dict(skipped))
        with (out / "membership.json").open("x") as f:
            print(json.dumps(manifest, separators=(",", ":")), file=f)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("database", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--rebuild", action="store_true")
    a = p.parse_args()
    tasks.db_file = a.database
    db = sqlite3.connect(a.database.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        enroll(db, a.out, a.rebuild)
    finally:
        db.close()

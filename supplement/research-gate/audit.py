"""Run reserved checks in separate processes only after all commitments exist."""

import argparse
import json
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from commitments import SIZES, assemble
from online import HERE, digest, file_digest, rows, run

RECHECK = HERE.parent / "research-splice" / "recheck.py"


def repeat(task, labels, picks):
    cmd = [sys.executable, "-I", "-B", str(RECHECK), "--worker"]
    worker = subprocess.run(
        cmd,
        input=json.dumps([task, labels, picks]).encode(),
        capture_output=True,
        timeout=120,
        env={},
        check=True,
    )
    data = json.loads(worker.stdout)
    assert data["id"] == task["id"]
    return data["scores"]


def grade(record):
    task, label, fixed, *variants = record
    key = task["id"]
    assert key == label["id"] and all(r["id"] == key for r in variants)
    shown = {tuple(x.split()) for x, _ in task["examples"]}
    held = {tuple(x.split()) for x, _ in label["tests"]}
    assert not shown & held and len(held) == len(label["tests"]) >= 8
    assert len(shown) == 4
    proposals = {}
    for row in variants:
        for k in ("confirm", "model", "shadow", "budget"):
            v = row[k]
            if v is not None and v["text"] is not None:
                assert v["sha"] == digest(v["text"])
                proposals[v["sha"]] = v["text"]
    # One check per distinct proposed spelling on each task. Do not grade
    # unselected search candidates or pass any hidden signal to the policy.
    audit = run("audit", label, proposals)
    assert audit["blind_n"] == len(held)
    relaxed = repeat(task, label, proposals)
    assert set(relaxed) == set(audit["outcomes"]) == set(proposals)
    reference = run("select", task, {"rewrite": fixed})
    check = reference["meta"]["rewrite"]
    assert check["sha"] == digest(fixed.strip("\n"))
    grade = run("audit", label, reference["picks"])["outcomes"]["rewrite"]
    return {
        "id": key,
        "n": len(held),
        "reserved": audit["outcomes"],
        "recheck": relaxed,
        "reference": dict(green=check["green"], **grade),
    }


def main(root, database, output):
    assert not output.exists()
    commits, full = assemble(root)
    assert commits == json.loads((HERE / "choices.json").read_text())
    manifest = json.loads((HERE / "membership.json").read_text())
    assert file_digest(root / "labels.jsonl") == manifest["labels_sha"]
    tasks, labels = rows(root / "tasks.jsonl"), rows(root / "labels.jsonl")
    db = sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        fixed = [
            db.execute(
                "SELECT fixed_code FROM bugs WHERE problem_id=? AND id=?",
                (t["group"], t["id"]),
            ).fetchone()[0]
            for t in tasks
        ]
    finally:
        db.close()
    jobs = zip(tasks, labels, fixed, *(full[s] for s in SIZES), strict=True)
    with ThreadPoolExecutor(3) as pool:
        records = list(pool.map(grade, jobs))
    assert sum(r["n"] for r in records) == manifest["reserved"]
    with output.open("x") as stream:
        for item in records:
            print(json.dumps(item, separators=(",", ":"), sort_keys=True), file=stream)
    print("Scored", len(records), "starts,", manifest["reserved"], "reserved inputs")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("database", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    main(args.root, args.database, args.output)

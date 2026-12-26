"""Run the publisher's fixed submissions only as an after-the-fact harness check."""

import argparse
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path

from experiment import rows, run, save


def calibrate(root, dump, pool):
    db = sqlite3.connect("file:" + str(dump.resolve()) + "?mode=ro", uri=True)
    tasks = rows(root / "tasks.jsonl")
    labels = rows(root / "labels.jsonl")
    assert [r["id"] for r in rows(root / "ledger.jsonl")] == [t["id"] for t in tasks]
    fixed = {
        t["id"]: db.execute(
            "SELECT fixed_code FROM bugs WHERE problem_id=? AND id=?",
            (t["group"], t["id"]),
        ).fetchone()[0]
        for t in tasks
    }

    def one(pair):
        t, l = pair
        assert t["id"] == l["id"]
        text = fixed[t["id"]]
        # Strip blank lines to mirror the rewrite parser. No code from the
        # repaired submission is added to the model prompt or the search.
        res = run("select", t, {"rewrite": text})
        info = res["meta"]["rewrite"]
        assert info["sha"] == sha256(text.strip("\n").encode()).hexdigest()
        info.update(run("audit", l, res["picks"])["outcomes"]["rewrite"])
        return dict(id=t["id"], **info)

    data = list(pool.map(one, zip(tasks, labels, strict=True)))
    save(root / "fixed.jsonl", data)
    print(
        "Supplied fixed programs",
        len(data),
        "valid",
        sum(r["valid"] for r in data),
        "visible",
        sum(r["green"] for r in data),
        "joint",
        sum(r["green"] and r["blind"] for r in data),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("db", type=Path)
    p.add_argument("--workers", type=int, default=3)
    args = p.parse_args()
    with ThreadPoolExecutor(args.workers) as pool:
        calibrate(args.root, args.db, pool)

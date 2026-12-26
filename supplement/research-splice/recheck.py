"""Post hoc checks on the archived selections. Never changes which candidate was picked."""

import argparse
import json
import subprocess
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from experiment import rows, save


def child():
    from judge import lab, seeds, visible

    lab.seal()
    task, labels, programs = json.load(sys.stdin)
    assert task["id"] == labels["id"]
    check = visible(task)
    # Double the limit for the separate blind check (2s/4s/16s).
    old = lab.verdict

    def slower(seconds, fn, *args, pack):
        return old(seconds * 2, fn, *args, pack=pack)

    lab.verdict = slower
    if task.get("entry"):
        grade, _ = lab.grade_he(labels, seeds(labels))
    else:
        grade, _ = lab.grade_apps(labels["tests"])
    results = {}
    for key, text in programs.items():
        code = lab.build(text)
        ok = bool(code) and lab.timed(1.0, check, code, default=False, phase="recheck")
        res = grade(code) if code and ok else {}
        results[key] = dict(valid=bool(code), green=ok, **res)
    return {"id": task["id"], "scores": results, "timeouts": dict(lab.COUNTS)}


def repeat(root, pool):
    neighbors = {r["id"]: r["picks"] for r in rows(root / "neighbors.jsonl")}
    second = (
        {r["id"]: r["text"] for r in rows(root / "second.jsonl")}
        if (root / "second.jsonl").exists()
        else {}
    )

    def one(record):
        task, label, row = record
        key = row["id"]
        assert task["id"] == label["id"] == key
        selections = dict(
            row["picks"], **{"local-" + k: v for k, v in neighbors[key].items()}
        )
        if key in second:
            selections["retry"] = second[key]
        unique = {
            sha256(code.encode()).hexdigest(): code
            for code in selections.values()
            if code is not None
        }
        child = subprocess.run(
            [sys.executable, "-B", "-I", str(Path(__file__).resolve()), "--worker"],
            input=json.dumps([task, label, unique]).encode(),
            capture_output=True,
            env={},
            timeout=120,
        )
        if child.returncode:
            raise RuntimeError((key, child.returncode, child.stderr.decode()[-320:]))
        return json.loads(child.stdout)

    jobs = zip(
        rows(root / "tasks.jsonl"),
        rows(root / "labels.jsonl"),
        rows(root / "chosen.jsonl"),
        strict=True,
    )
    return list(pool.map(one, jobs))


def check(ledger, again):
    stats = Counter()
    details = []
    for r, a in zip(ledger, again, strict=True):
        assert r["id"] == a["id"]
        stats["starts"] += 1
        by_hash = defaultdict(set)
        for name, m in list(r["meta"].items()) + [
            ("local-" + k, v) for k, v in r["local"].items()
        ]:
            if m["sha"] is None:
                continue
            by_hash[m["sha"]].add(
                (m.get("green", bool(m.get("n"))), m["pack"] and m["blind"])
            )
        assert set(a["scores"]) == set(by_hash)
        stats.update(a["timeouts"])
        for key, records in by_hash.items():
            auto = a["scores"][key]
            stats["distinct_per_start"] += 1
            stats["initial_disagreement"] += int(len(records) > 1)
            if len(records) > 1:
                details.append([r["id"], key, "initial-disagreement"])
            old_green = any(g for g, h in records)
            old_joint = any(g and h for g, h in records)
            new_joint = auto["green"] and auto["blind"] and auto["pack"]
            stats["green_original"] += old_green
            stats["green_recheck"] += auto["green"]
            stats["joint_original"] += old_joint
            stats["joint_recheck"] += new_joint
            if (old_green, old_joint) != (auto["green"], new_joint):
                details.append([r["id"], key, "changed"])
                stats["changed"] += 1
    return {"totals": dict(stats), "changed": details}


if __name__ == "__main__":
    if "--worker" in sys.argv:
        print(json.dumps(child()))
    else:
        p = argparse.ArgumentParser(description=__doc__)
        p.add_argument("ledger", type=Path)
        p.add_argument("results", type=Path)
        p.add_argument("--run", type=Path)
        p.add_argument("--workers", type=int, default=3)
        a = p.parse_args()
        if a.run:
            with ThreadPoolExecutor(a.workers) as pool:
                save(a.results, repeat(a.run, pool))
        print(
            json.dumps(check(rows(a.ledger), rows(a.results)), sort_keys=True, indent=2)
        )

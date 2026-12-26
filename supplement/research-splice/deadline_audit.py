"""Check the shorter worker deadline without replacing the main selections."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

import burden
import ordering
from analysis import path, summary
from collect import check_values
from experiment import rows, run, save

HERE = Path(__file__).resolve().parent
CENTERS = ("source", "rewrite")
GRADES = ("blind", "pack", "timed_out")


def project(records):
    visible = []
    for row in records:
        meta = {
            k: {name: value for name, value in v.items() if name not in GRADES}
            for k, v in row["meta"].items()
        }
        visible.append({"id": row["id"], "meta": meta})
    check_values(visible)
    text = json.dumps(visible, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(text.encode()).hexdigest()


def before(directory, part):
    root = directory / part
    original = rows(root / "neighbors.jsonl")
    fast = rows(root / "fast-neighbors.jsonl")
    for a, b in zip(original, fast, strict=True):
        assert a["id"] == b["id"]
        for k in CENTERS:
            text = b["picks"][k]
            assert (
                sha256(text.encode()).hexdigest() if text is not None else None
            ) == b["meta"][k]["sha"]
    return project(fast)


def grade(folder, part, ledger):
    root = folder / part
    labels = rows(root / "labels.jsonl")
    fast = rows(root / "fast-neighbors.jsonl")
    expected = json.loads((HERE / "deadlines.json").read_text())[part]
    assert expected == before(folder, part) == project(fast)
    results = []
    for main, alternative, tests in zip(ledger, fast, labels, strict=True):
        key = main["id"]
        assert key == alternative["id"] == tests["id"]
        numbers = alternative["meta"]
        changed = {}
        for k in CENTERS:
            candidate = alternative["picks"][k]
            assert (
                sha256(candidate.encode()).hexdigest()
                if candidate is not None
                else None
            ) == numbers[k]["sha"]
            if numbers[k]["sha"] == main["local"][k]["sha"]:
                numbers[k].update({name: main["local"][k][name] for name in GRADES})
            elif candidate is None:
                numbers[k].update({name: False for name in GRADES})
            else:
                changed[k] = candidate
        if changed:
            for k, outcome in run("audit", tests, changed)["outcomes"].items():
                numbers[k].update(outcome)
        check_values(numbers)
        results.append({"id": key, "meta": numbers})
    assert project(results) == expected
    save(HERE / (part + "-fast.jsonl"), results)


def measure(part, ledger, fast):
    expected = json.loads((HERE / "deadlines.json").read_text())[part]
    assert project(fast) == expected
    revised = []
    for a, b in zip(ledger, fast, strict=True):
        assert a["id"] == b["id"]
        for k in CENTERS:
            base, new = a["local"][k], b["meta"][k]
            assert len(new["labels"]) == new["n"] and bool(new["n"]) == bool(new["sha"])
            if base["sha"] == new["sha"]:
                assert all(base[field] == new[field] for field in GRADES)
        revised.append({**a, "local": b["meta"]})
    out = {}
    for k in CENTERS:
        x = [a["local"][k] for a in ledger]
        y = [a["local"][k] for a in revised]

        def cost(m):
            return {
                "searches": sum("wall_ms" in r for r in m),
                "aborts": sum(bool(r.get("aborted")) for r in m),
                "timeouts": sum(bool(r.get("worker_timeout")) for r in m),
                "worker_seconds": round(sum(r.get("wall_ms", 0) for r in m) / 1000, 4),
                "max_worker_seconds": max(r.get("wall_ms", 0) for r in m) / 1000,
            }

        out[k] = {
            "old": cost(x),
            "new": cost(y),
            "changed_sha": sum(a["sha"] != b["sha"] for a, b in zip(x, y, strict=True)),
            "changed_n": sum(a["n"] != b["n"] for a, b in zip(x, y, strict=True)),
            "changed_first_index": sum(
                (a["labels"][:1] or [{}])[0].get("trial")
                != (b["labels"][:1] or [{}])[0].get("trial")
                for a, b in zip(x, y, strict=True)
            ),
        }
    policies = {}
    for name in (
        "after-source",
        "after-rewrite",
        "source-first",
        "rewrite-retry",
        "source-retry",
        "source1-retry",
        "rewrite1-retry",
        *ordering.POLICIES,
    ):

        def records(data, name=name):
            if name in ordering.POLICIES:
                return [ordering.apply(r, name)[0] for r in data]
            return [path(r, name) for r in data]

        a, b = records(ledger), records(revised)
        old, new = summary(a), summary(b)
        policies[name] = {
            "changed_outcomes": sum(x != y for x, y in zip(a, b, strict=True)),
            **{k: new[k] - old[k] for k in ("solved", "calls", "false_green")},
        }
    out["delta"] = policies
    out["burden"] = burden.analyze(revised)
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("part", choices=["test", "he", "seal"])
    p.add_argument("--folder", type=Path)
    args = p.parse_args()
    if args.part == "seal":
        report = {k: before(args.folder, k) for k in ("test", "he")}
    else:
        which = args.part
        main = rows(HERE / (which + ".jsonl"))
        if args.folder is not None:
            grade(args.folder, which, main)
        report = measure(which, main, rows(HERE / (which + "-fast.jsonl")))
    print(json.dumps(report, indent=2, sort_keys=True))

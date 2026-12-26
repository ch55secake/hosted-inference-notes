"""Recount study 15 development evidence without using executable text."""

import json
from collections import Counter
from pathlib import Path

from rule import POLICIES, clean, plan

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "research-splice"


def rows(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def main():
    full = rows(PREVIOUS / "test.jsonl")
    fast = rows(PREVIOUS / "test-fast.jsonl")
    trials = rows(HERE / "dev-visible.jsonl")
    trace = {r["id"]: r for r in trials}
    assert len(trials) == len(trace)
    assert len(full) == len(fast) == 412
    selected = {name: Counter() for name in POLICIES}
    coverage = Counter()
    ambiguous = {name: Counter() for name in POLICIES[2:]}
    unique = Counter()
    observed = set()
    for r, s in zip(full, fast, strict=True):
        key = r["id"]
        assert key == s["id"] and key not in observed
        observed.add(key)
        search = s["meta"]["source"]
        q = {
            "n": search["n"],
            "sha": search["sha"],
            "timeouts": search.get("timeouts", 0),
            "aborted": search.get("aborted", False),
            "outer": search.get("worker_timeout", False),
        }
        visible = clean(q) and q["n"] > 0
        assert visible == (key in trace)
        measure = trace.get(key, {})
        deletions, probe = measure.get("drop", []), measure.get("probe")
        assert len(deletions) == (4 if visible else 0)
        assert bool(probe) == bool(visible and q["n"] > 1)
        rewrite = r["meta"]["rewrite"]
        solved = bool(rewrite["green"] and rewrite["blind"] and rewrite["pack"])
        local = bool(q["n"] and search["blind"] and search["pack"])
        group = (
            "dirty"
            if not clean(q)
            else "none"
            if not q["n"]
            else "unique"
            if q["n"] == 1
            else "ambiguous"
        )
        coverage[group] += 1
        if group == "unique":
            unique.update(correct=int(local), wrong=int(not local))
        for name in POLICIES:
            skip = plan(name, q, deletions, probe).confirm
            ok = local if skip else solved
            selected[name].update(
                calls=int(not skip),
                solved=int(ok),
                false=int(not ok and (skip or rewrite["green"])),
                gains=int(ok and not solved),
                losses=int(solved and not ok),
            )
            if group == "ambiguous" and skip:
                ambiguous[name].update(
                    added=1,
                    correct=int(local),
                    wrong=int(not local),
                    gains=int(local and not solved),
                    losses=int(solved and not local),
                    displaced_false=int(rewrite["green"] and not solved),
                )
    assert set(trace).issubset(observed)
    return {
        "starts": len(full),
        "groups": coverage,
        "unique": unique,
        "ambiguous": ambiguous,
        "all_starts_without_extra_confirmation": selected,
        "development_measurements": {
            "deletions": 4 * len(trials),
            "probes": sum(t["probe"] is not None for t in trials),
            "elapsed_us": sum(
                sum(v["wall_us"] for v in t["drop"])
                + (t["probe"] or {}).get("wall_us", 0)
                for t in trials
            ),
        },
    }


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    print(json.dumps(main(), indent=2, sort_keys=True))

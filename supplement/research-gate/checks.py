"""Descriptive timeout accounting by distinct program and final policy."""

import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read(name):
    return [json.loads(line) for line in (HERE / name).read_bytes().splitlines()]


def compare(grade, key):
    first = grade["reserved"][key]
    second = grade["recheck"][key]
    return Counter(
        n=1,
        passed=int(first["blind"]),
        timed_out=int(first["timed_out"]),
        recheck_timeout=int(second["timed_out"]),
        recheck_passed=int(second["blind"]),
        different=int(first["blind"] != second["blind"]),
    )


def details():
    grades = read("grades.jsonl")
    assert len(grades) == 384
    distinct = Counter()
    for g in grades:
        assert set(g["reserved"]) == set(g["recheck"])
        for key in g["reserved"]:
            distinct.update(compare(g, key))
    output = {
        "distinct": distinct,
        "reference_timeouts": sum(int(g["reference"]["timed_out"]) for g in grades),
    }
    for size in ("7", "4"):
        seen = read(f"decisions-{size}.jsonl")
        results = json.loads((HERE / f"results-{size}.json").read_text())
        counts = {k: Counter() for k in ("always", "first", "budget")}
        for r, g in zip(seen, grades, strict=True):
            assert r["id"] == g["id"]
            first = r["model"] or r["confirm"]
            for policy, pick in (
                ("always", r["model"] or r["shadow"]),
                ("first", first),
                ("budget", r["budget"] or first),
            ):
                if pick["green"]:
                    counts[policy].update(compare(g, pick["sha"]))
        for k, stats in counts.items():
            expected = results["policies"][k]
            assert stats["n"] == expected["solved"] + expected["false"]
            assert stats["passed"] == expected["solved"]
            assert stats["recheck_passed"] == results["long"][k]["solved"]
            assert stats["different"] == results["long"][k]["changes"]
        output[size] = counts
    return output


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    print(json.dumps(details(), indent=2, sort_keys=True))

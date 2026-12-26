"""Recount the pre-call gate without importing the router or its estimator.

Use the original skip manifest to construct a request table and compare
policies by splicing concrete completions. No task programs are read.
"""

import json
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent


def files(path):
    return list(map(json.loads, path.read_bytes().splitlines()))


def tally(records, labels, mode):
    calls = [a["call"] for _, log in records for a in log]
    result = {"calls": len(calls)}
    for key in ("input", "output"):
        result[key] = sum(r[key] for r in calls)
    result["weighted"] = result["input"] + 4 * result["output"]
    solved = set()
    false = set()
    for (pick, _), grade in zip(records, labels, strict=True):
        if pick["green"]:
            group = solved if grade[mode][pick["sha"]]["blind"] else false
            group.add(grade["id"])
    return result | {"solved": len(solved), "false": len(false)}, solved, false


def recount(size):
    plan = json.loads((HERE.parent / "research-colab" / "routing.json").read_text())
    labels = files(HERE / "grades.jsonl")
    seen = files(HERE / f"decisions-{size}.jsonl")
    results = json.loads((HERE / f"results-{size}.json").read_text())
    signature = json.loads((HERE / "choices.json").read_text())[size]["decisions"]
    assert (
        sha256(
            json.dumps(seen, separators=(",", ":"), sort_keys=True).encode()
        ).hexdigest()
        == signature
    )
    assert len({r["id"] for r in labels}) == 384
    assert sum(r["n"] for r in labels) == 34993
    queue = iter([r["id"] for r in seen if r["model"] and not r["model"]["green"]])
    left = 384 - plan["local"]["sent"]
    use = {item for _, item in zip(range(left), queue)}
    always, first, saved = [], [], []
    for pre, r, g in zip(plan["choices"], seen, labels, strict=True):
        assert pre["id"] == r["id"] == g["id"]
        request = pre["request"]
        assert request == bool(r["model"]) != bool(r["shadow"])
        assert bool(r["budget"]) == (r["id"] in use)
        model = r["model"] if request else r["shadow"]
        always.append((model, [model]))
        if request:
            first.append(always[-1])
        else:
            local = r["confirm"]
            assert (
                local["sha"] == pre["confirmed_sha"]
                and local["same"]
                and local["green"]
            )
            first.append((local, []))
        saved.append((r["budget"], [model, r["budget"]]) if r["budget"] else first[-1])
    totals = {}
    for name, plan in (("always", always), ("first", first), ("budget", saved)):
        actual, wins, bad = tally(plan, labels, "reserved")
        longer, more, errors = tally(plan, labels, "recheck")
        validate = results["policies"][name]
        assert all(validate[k] == v for k, v in actual.items())
        for k in ("solved", "false"):
            assert longer[k] == results["long"][name][k]
        assert results["long"][name]["changes"] == len(wins ^ more)
        assert wins ^ more == bad ^ errors
        if name == "always":
            reference = wins
            wrong = bad
            spend = actual["calls"]
        else:
            paired = results["paired"][name]
            assert len(wins - reference) == paired["wins"]
            assert len(reference - wins) == paired["losses"]
            gain = 1 - Fraction(actual["calls"] * len(reference), spend * len(wins))
            assert (
                abs(100 * float(gain) - paired["calls_per_solve_saved_pct"]["value"])
                < 1e-9
            )
            actual["saved_fraction"] = str(gain)
            actual["gained"] = sorted(wins - reference)
            actual["lost"] = sorted(reference - wins)
            actual["false_added"] = sorted(bad - wrong)
            actual["false_removed"] = sorted(wrong - bad)
        totals[name] = actual
    assert totals["first"]["calls"] == 384 - left
    assert totals["budget"]["calls"] == 384 - left + len(use)
    return totals


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Use assertions")
    print(
        json.dumps(
            {size: recount(size) for size in ("7", "4")}, indent=2, sort_keys=True
        )
    )

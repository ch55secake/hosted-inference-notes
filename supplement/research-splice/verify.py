"""Recompute the published repair comparisons offline using only numeric ledgers."""

import argparse
import json
from collections import Counter
from hashlib import sha256
from math import isclose
from pathlib import Path

import analysis
import burden
import deadline_audit
import ordering
import recheck
import robustness
import seal
from experiment import rows

HERE = Path(__file__).resolve().parent
SIZES = {"pilot": (48, 48), "test": (412, 154), "he": (164, 164)}


def recorded(name):
    return json.loads((HERE / (name + ".json")).read_bytes())


def close(a, b):
    # Python versions differ in how sums of floating-point times are rounded.
    if isinstance(a, dict):
        assert a.keys() == b.keys(), (a.keys(), b.keys())
        for key in a:
            close(a[key], b[key])
    elif isinstance(a, list):
        for x, y in zip(a, b, strict=True):
            close(x, y)
    elif isinstance(a, float):
        assert isclose(a, b, rel_tol=1e-12, abs_tol=1e-8), (a, b)
    else:
        assert a == b, (a, b)


def grade(d, accepted):
    """Three outcomes. Zero means the candidate never passed the examples."""
    if not accepted:
        return 0
    return 2 if d["pack"] and d["blind"] else 1


def independently_count(data, report, retry):
    # Do not use the policy interpreter or its accounting code. Work directly
    # with the example decision and the two reserved grades on each record.
    counts = Counter()
    for r in data:
        m = r["meta"]
        assert set(m) == set(analysis.DIRECT) | (
            {"retry"} if "retry" in r["calls"] else set()
        )
        for a in r["calls"].values():
            assert all(
                len(bytes.fromhex(a[f + "_sha"])) == 32 for f in ("prompt", "answer")
            )
            assert a["input"] > 0 and a["stop"] in ("length", "stop")
            assert a["ms"] >= a["first_ms"] > 0
            assert a["stop"] != "length" or a["output"] == a["cap"]
        direct = {name: grade(x, x["green"]) for name, x in m.items()}
        w, p = direct["rewrite"], direct["placed"]
        local = r["local"]["rewrite"]
        child = grade(local, local["n"] > 0)
        assert not w or not child
        assert not direct["range"] or direct["range"] == p
        for name, value in (
            ("range", direct["range"]),
            ("placed", p),
            ("rewrite", w),
            ("after-rewrite", w or child),
        ):
            counts[name, "solved"] += value == 2
            counts[name, "false_green"] += value == 1
            counts[name, "calls"] += 1
        if not retry:
            continue
        assert bool(w) != ("retry" in direct)
        last = direct.get("retry", 0)
        src = r["local"]["source"]
        choices = (
            ("retry", w),
            ("rewrite-retry", w or child),
            ("rewrite1-retry", w or grade(local, local["n"] == 1)),
            ("source-retry", w or grade(src, src["n"] > 0)),
            ("source1-retry", w or grade(src, src["n"] == 1)),
        )
        for name, picked in choices:
            value = picked or last
            counts[name, "solved"] += value == 2
            counts[name, "false_green"] += value == 1
            calls = ["rewrite"] if picked else ["rewrite", "retry"]
            counts[name, "calls"] += len(calls)
            for kind in ("input", "output"):
                counts[name, kind] += sum(r["calls"][k][kind] for k in calls)
        if child:
            counts["saved"] += 1
            counts["local"] += child == 2
            counts["foregone"] += last == 2
            counts["won"] += child == 2 and last != 2
            counts["lost"] += child != 2 and last == 2
    for key, total in counts.items():
        if isinstance(key, tuple):
            name, value = key
            assert report["policies"][name][value] == total, (name, value, total)
    if retry:
        old, new = (report["policies"][p] for p in ("retry", "rewrite-retry"))
        c, s = old["calls"], old["solved"]
        k, gain = counts["saved"], counts["local"] - counts["foregone"]
        pair = report["paired"]["rewrite-retry vs retry"]
        assert (k, gain) == (c - new["calls"], new["solved"] - s)
        assert (counts["won"], counts["lost"]) == (pair["wins"], pair["losses"])
        close(
            float(pair["calls_per_solve_saved_pct"]["value"]),
            100 * (k * s + c * gain) / (c * (s + gain)),
        )


def verify(name):
    data = rows(HERE / (name + ".jsonl"))
    audit = rows(HERE / (name + "-audit.jsonl"))
    report = recorded(name)
    assert (len(data), len({r["group"] for r in data})) == SIZES[name]
    if name != "pilot":
        close(seal.seal(name, data), recorded("choices")[name])
    independently_count(data, report, name != "pilot")
    if name == "test":
        assert sum(r["search"]["n"] > 0 for r in data) == 306
        assert sum(r["search"]["runs"] > 0 for r in data) == 305
        # Exploratory sensitivity added after the main report. Keep the
        # original worker and restore every retry displaced on incomplete
        # evidence from a timed-out mutant check.
        vetoes, trials = [], []
        for row in data:
            item = row["local"]["source"]
            initial = analysis.path(row, "source1-retry")
            veto = item.get("timeouts", 0) and not row["meta"]["rewrite"]["green"]
            candidate = analysis.path(row, "retry") if veto else initial
            if candidate.calls != initial.calls:
                assert item["examined"] == 192 and initial.good and not candidate.good
                vetoes.append(item["timeouts"])
            trials.append(candidate)
        assert sorted(vetoes) == [1, 2]
        stats = analysis.summary(trials)
        assert (stats["solved"], stats["calls"], stats["false_green"]) == (264, 565, 8)
    close(analysis.measure("dev" if name == "pilot" else name, data), report)
    close(recheck.check(data, audit), recorded(name + "-audit"))
    close(robustness.rescore(data, audit), recorded(name + "-robust"))
    if name != "pilot":
        close(ordering.paired(data), recorded(name + "-order"))
        close(burden.analyze(data), recorded(name + "-burden"))
        fast = rows(HERE / (name + "-fast.jsonl"))
        close(deadline_audit.measure(name, data, fast), recorded(name + "-fast"))
    print(
        name,
        len(data),
        "starts,",
        report["groups"],
        "groups,",
        report["model_calls"],
        "calls checked",
        flush=True,
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable Python assertions.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parts", nargs="*", metavar="COHORT")
    args = parser.parse_args()
    analysis.checks()
    for line in (
        (HERE / "recovery.sha256").read_text() + (HERE / "deadline.sha256").read_text()
    ).splitlines():
        expected, name = line.split()
        assert sha256((HERE / name).read_bytes()).hexdigest() == expected
    for part in args.parts or SIZES:
        if part not in SIZES:
            parser.error("Use pilot, test, or he.")
        verify(part)

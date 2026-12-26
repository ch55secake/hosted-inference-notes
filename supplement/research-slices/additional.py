"""Exploratory checks with probes written independently of the proposed repairs."""
import argparse
import json
from pathlib import Path
from hashlib import sha256
import re
import subprocess
import sys

import cases
import grade
import work

ROOT = Path(__file__).resolve().parent
SECTIONS = {
    "extra_a": ("fill", "width", "tiny", "mean", "power", "delimiter"),
    "extra_b": ("blank", "action", "align", "suppress", "closure", "slots"),
    "extra_c": ("flags", "wrapped", "equality", "binding", "type", "dispatch"),
}


def observe(key, source):
    section, = [s for s, names in SECTIONS.items() if key in names]
    probes = __import__(section)
    args = probes.cases(key)
    assert len(args) >= 12
    values = []
    for param in args:
        lib = cases.load(source)
        try:
            val = probes.probe(key, lib, param)
        except (Exception, SystemExit) as exc:
            val = f"{type(exc).__name__}: {exc}"
        else:
            val = repr(val)
        assert not re.search(r"\bat 0x[0-9a-fA-F]{8,}", val), (key, param)
        values.append(val)
    return [args, values]


def run(key, source):
    if sys.version_info[:3] != (3, 15, 3):
        raise ValueError("Replay requires Python 3.15.3")
    p = subprocess.run(
        [sys.executable, "-E", "-s", "-S", "-B", str(Path(__file__).resolve()),
         "--observe", key], input=source, text=True, stdout=subprocess.PIPE,
         stderr=subprocess.PIPE, cwd=ROOT, timeout=30,
         env={"LANG": "C", "LC_ALL": "C", "TZ": "UTC"})
    if p.returncode:
        raise RuntimeError(f"{key}\n{p.stderr[-900:]}")
    return json.loads(p.stdout)


def references():
    comparison = {}
    for key in cases.CASES:
        ref = run(key, cases.source(key, True))
        assert run(key, cases.source(key, True)) == ref, key
        bad = run(key, cases.source(key))
        assert run(key, cases.source(key)) == bad, key
        assert ref[0] == bad[0], key
        num = sum(a != b for a, b in zip(ref[1], bad[1], strict=True))
        print(key, num, "/", len(ref[1]), flush=True)
        assert 0 < num < len(ref[1]), key
        comparison[key] = {"examples": ref[0], "reference": ref[1], "original": bad[1]}
    return comparison


def subtotals(rows, extra):
    result = {}
    for arm in ("plain", "search", "path"):
        chosen = [t for t in rows if t["arm"] == arm]
        passes = [r for r in chosen if r["solved"] and not extra[r["id"]]]
        result[arm] = {"solved": len(passes), "first": sum(r["first"] for r in passes),
                       "per_solve": sum(r["interactions"] for r in chosen) / len(passes)
                       if passes else None,
                       "lost": sorted(r["task"] for r in chosen if r["solved"] and extra[r["id"]])}
    return result


def assess(refs, retest):
    events = (ROOT / "events.json").read_text()
    assert work.digest(events) == grade.load_json(ROOT / "review.json")["events_sha256"]
    outputs = grade.load_json(ROOT / "outcomes.json")
    trials = outputs["trials"]
    records = json.loads(events)
    if not retest:
        cached = grade.load_json(ROOT / "additional-results.json")["outputs"]
    results = {}
    diffs = {}
    for t in trials:
        ident, key = t["id"], t["task"]
        expected = refs[key]
        if retest:
            patch = json.loads(records[ident][-1]["attempt"])
            edits = work.apply_edits(cases.source(key), patch)
            labels, values = run(key, edits)
            assert labels == expected["examples"]
        else:
            values = cached[ident]
        results[ident] = values
        diffs[ident] = [i for i, (a, b) in enumerate(zip(values, expected["reference"], strict=True))
                        if a != b]
    return {"totals": subtotals(trials, diffs), "different": diffs, "outputs": results}


def verify(retest=False):
    for line in (ROOT / "additional.sha256").read_text().splitlines():
        h, file = line.split("  ", 1)
        assert Path(file).name == file and sha256((ROOT / file).read_bytes()).hexdigest() == h
    ref = grade.load_json(ROOT / "additional-basis.json")
    if retest:
        assert references() == ref
    assert assess(ref, retest) == grade.load_json(ROOT / "additional-results.json")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--observe", choices=cases.CASES, help=argparse.SUPPRESS)
    group.add_argument("--references", action="store_true", help="Prepare reference checks")
    group.add_argument("--score-reviewed", action="store_true", help="Save reviewed candidate results")
    group.add_argument("--retest", action="store_true")
    a = ap.parse_args()
    if not __debug__:
        ap.error("Use assertions")
    if a.observe:
        print(json.dumps(observe(a.observe, sys.stdin.read())))
    elif a.references:
        grade.write("additional-basis.json", references())
    elif a.score_reviewed:
        report = assess(grade.load_json(ROOT / "additional-basis.json"), True)
        grade.write("additional-results.json", report)
        print(report["totals"])
    else:
        verify(a.retest)
        print("Additional test comparisons checked.")

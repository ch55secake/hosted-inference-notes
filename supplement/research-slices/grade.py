"""Validate explicit repair-host receipts. Execute only reviewed study patches.

The default is a data check. Use --retest with CPython 3.15.3 to execute
the included, reviewed repairs against the program examples.
"""
import argparse
from collections import Counter
import json
import re
from pathlib import Path
import subprocess
import sys

import cases
import prepare
import work

HERE = Path(__file__).resolve().parent


def load_json(path):
    return json.loads(path.read_text())


def check_receipts(events, src, item, submitted=True):
    """Reconstruct every work.py response from selectors, position and source."""
    if not events and not submitted:
        return None
    assert events[0]["cmd"] == ["issue"], item["id"]
    answer = None
    for ev in events:
        assert answer is None
        cmd = ev["cmd"]
        if cmd == ["issue"]:
            assert ev["ok"] and ev["size"] == item["prompt_bytes"]
            assert ev["sha256"] == item["prompt_sha256"]
            continue
        try:
            if cmd[:1] == ["read"]:
                reply = work.read(src, cmd[1:])
            elif cmd == ["submit"]:
                proposed = json.loads(ev["attempt"])
                work.apply_edits(src, proposed)
                answer = proposed
                reply = "Recorded.\n"
            else:
                raise ValueError("expected issue, read or submit")
        except ValueError as exc:
            reply = str(exc) + "\n"
            assert not ev["ok"]
        else:
            assert ev["ok"]
        assert len(reply.encode()) == ev["size"] and work.digest(reply) == ev["sha256"]
    assert (answer is not None) == submitted
    return answer


def collect(root):
    plan = load_json(HERE / "schedule.json")
    assert prepare.make() == plan
    result = {}
    for item in plan:
        name, key = item["id"], item["task"]
        folder = root / name
        assert (folder / "work.py").read_bytes() == (HERE / "work.py").read_bytes()
        assert work.digest((folder / "task.txt").read_text()) == item["source_sha256"]
        assert work.digest((folder / "issue.txt").read_text()) == item["prompt_sha256"]
        assert (folder / "receipts.jsonl").exists(), f"missing issue {name}"
        events = [json.loads(s) for s in (folder / "receipts.jsonl").read_text().splitlines()]
        f = folder / "answer.json"
        answer = check_receipts(events, cases.source(key), item, f.exists())
        if answer:
            assert answer == load_json(f)
        result[name] = events
    return result


def score_one(key, text):
    """Run a single submission in a fresh child with a wall-clock limit."""
    if sys.version_info[:3] != (3, 15, 3):
        raise ValueError("Exact behavioral replay requires CPython 3.15.3")
    try:
        p = subprocess.run(
            [sys.executable, "-E", "-s", "-S", "-B", str(Path(__file__).resolve()),
             "--observe", key], cwd=HERE, text=True, timeout=12,
            input=text, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            env={"LANG": "C", "LC_ALL": "C", "TZ": "UTC"})
    except subprocess.TimeoutExpired:
        return {"error": "timeout"}
    if p.returncode:
        return {"error": "cannot evaluate"}
    try:
        values = json.loads(p.stdout)
    except ValueError:
        return {"error": "invalid result"}
    if not isinstance(values, list) or len(values) != cases.COUNT:
        return {"error": "invalid result"}
    return values


def basis():
    result = {}
    for key in cases.CASES:
        orig = score_one(key, cases.source(key))
        fixed = score_one(key, cases.source(key, repaired=True))
        assert isinstance(orig, list) and isinstance(fixed, list)
        assert orig[0] != fixed[0] and orig[1] == fixed[1]
        # Only these unpatched controls include process-specific addresses.
        # Neither string is in a ticket, reference grade or submission.
        control = {"equality": 2, "type": 6}.get(key)
        if control is not None:
            orig[control] = re.sub(r" at 0x[0-9a-fA-F]+>", " at <address>>", orig[control])
        result[key] = {"original": orig, "reference": fixed}
    return result


def grade(submissions, rejected, retest=False, cached=None):
    schedule = load_json(HERE / "schedule.json")
    assert len(schedule) == 54 and len(list(cases.CASES)) == 18
    assert set(submissions) == {x["id"] for x in schedule}
    assert set(rejected) <= set(submissions)
    assert not (retest and cached is not None)
    if retest:
        assert prepare.make() == schedule
        expected = basis()
    else:
        expected = cached["basis"]
    outcomes, rows = {}, []
    for item in schedule:
        ident, key = item["id"], item["task"]
        events = submissions[ident]
        src = cases.source(key)
        assert work.digest(src) == item["source_sha256"]
        submitted = bool(events and events[-1]["ok"] and events[-1]["cmd"] == ["submit"])
        edits = check_receipts(events, src, item, submitted)
        if ident in rejected:
            out = {"error": rejected[ident]}
        elif not edits:
            out = {"error": "abstained"}
        elif retest:
            out = score_one(key, work.apply_edits(src, edits))
        else:
            out = cached["outputs"][ident]
        outcomes[ident] = out
        oracle = expected[key]["reference"]
        assert len(oracle) == cases.COUNT
        n_ok = sum(a == b for a, b in zip(out, oracle, strict=True)) if type(out) is list else 0
        ok = int(n_ok == cases.COUNT)
        counts = Counter(e["cmd"][0] if e["cmd"] else "other" for e in events)
        rows.append(dict(id=ident, task=key, arm=item["arm"], block=item["block"],
                         module=cases.CASES[key]["file"], solved=ok, checks=n_ok,
                         first=int(ok and len(events) == 2 and submitted),
                         reads=counts["read"], interactions=len(events),
                         rejected=sum(not e["ok"] for e in events),
                         response_bytes=sum(e["size"] for e in events),
                         input_bytes=sum(len(e.get("attempt", "").encode()) for e in events),
                         excerpt_bytes=item["added_bytes"]))
    return {"basis": expected, "outputs": outcomes, "trials": rows}


def write(name, data):
    (HERE / name).write_text(json.dumps(data, sort_keys=True, indent=2, ensure_ascii=False) + "\n")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--observe", choices=cases.CASES, help=argparse.SUPPRESS)
    mode.add_argument("--collect", type=Path, help="save explicit host receipts without execution")
    mode.add_argument("--retest", action="store_true", help="run all reviewed edits and examples")
    mode.add_argument("--score-reviewed", action="store_true", help="initial scoring after review")
    args = p.parse_args()
    if not __debug__:
        p.error("assertions are required")
    if args.observe:
        test_source = sys.stdin.read()
        print(json.dumps([cases.observe(args.observe, test_source, i)[0] for i in range(cases.COUNT)]))
        return
    if args.collect:
        write("events.json", collect(args.collect))
        return
    events = (HERE / "events.json").read_text()
    review = load_json(HERE / "review.json")
    assert work.digest(events) == review["events_sha256"]
    cached = None if args.score_reviewed else load_json(HERE / "outcomes.json")
    generated = grade(json.loads(events), review["rejected"], args.retest or args.score_reviewed,
                      None if args.retest else cached)
    if args.score_reviewed:
        write("outcomes.json", generated)
    else:
        assert generated == cached
    print(len(generated["trials"]), "trial records checked")


if __name__ == "__main__":
    main()

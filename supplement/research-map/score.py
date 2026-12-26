"""Reconstruct the study from explicit task-host receipts. Execution is optional."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

import trial
from shared import PRIOR, ROOT, save, get, cases, work, text_sha
import grade

ARMS = trial.ARMS
READ = ("reads", "ops", "bytes", "solved", "immediate", "edits", "rejected")


def observe_one(key, text):
    import additional
    if key in trial.NEW:
        outs = [trial.observe(key, text, i)[0] for i in range(trial.NEW[key]["count"])]
    else:
        base = [trial.observe(key, text, i)[0] for i in range(cases.COUNT)]
        # Two original controls from paper 37 contain volatile object addresses.
        if key in {"equality","type"}:
            j = {"equality":2, "type":6}[key]
            base[j] = re.sub(r" at 0x[0-9a-fA-F]+>", " at <address>>", base[j])
        outs = base + additional.observe(key, text)[1]
    print(json.dumps(outs))


def run(key, text):
    assert sys.version_info[:3] == (3,15,3)
    p = subprocess.run([sys.executable, "-E", "-s", "-S", "-B", str(ROOT/"score.py"),
                        "--observe", key], input=text, capture_output=True, text=True, cwd=ROOT,
                       timeout=25, env={"LANG":"C","LC_ALL":"C","TZ":"UTC"})
    if p.returncode:
        raise RuntimeError(f"failed {key}\n{p.stderr[-1000:]}")
    return json.loads(p.stdout)


def basis():
    reference = {}
    for key in trial.NEW:
        original, corrected = (run(key, trial.src(key, good)) for good in (False, True))
        assert len(original) == len(corrected) == 12
        assert original[0] != corrected[0] and original[1] == corrected[1]
        assert not re.search(r" at 0x[0-9a-fA-F]{7,}", str(original)+str(corrected))
        reference[key] = {"original":original, "reference":corrected}
    return reference


def reference():
    primary = json.loads((PRIOR/"outcomes.json").read_text())["basis"]
    extra = json.loads((PRIOR/"additional-basis.json").read_text())
    return {**{k:r["reference"] for k,r in get("basis.json").items()},
            **{k:primary[k]["reference"]+extra[k]["reference"] for k in primary}}


def collect(dest):
    schedule = get("schedule.json")
    assert trial.build() == schedule
    reports = {}
    for row in schedule:
        ident = row["id"]
        path = dest / ident
        assert text_sha(path/"issue.txt") == row["prompt_sha256"]
        assert text_sha(path/"task.txt") == row["source_sha256"]
        assert text_sha(path/"work.py") == text_sha(PRIOR/"work.py")
        e = [json.loads(s) for s in (path/"receipts.jsonl").read_text().splitlines()]
        answer = path/"answer.json"
        received = grade.check_receipts(e, trial.src(row["task"]), row, answer.exists())
        if answer.exists():
            assert received == json.loads(answer.read_text())
        reports[ident] = e
    save("events.json", reports)


def evaluate(execute=False):
    plan = get("schedule.json")
    events = get("events.json")
    memo = get("review.json")
    assert text_sha(ROOT/"events.json") == memo["sha256"]
    assert {r["id"] for r in plan} == set(events)
    assert trial.order() == [{k:r[k] for k in ["id","task","arm","panel","block"]} for r in plan]
    if execute:
        assert trial.build() == plan
        assert basis() == get("basis.json")
    else:
        cache = get("outcomes.json")["outputs"]
    oracle = reference()
    outputs = {}
    results = []
    for row in plan:
        key = row["task"]
        ident = row["id"]
        source = trial.src(key)
        assert work.digest(source) == row["source_sha256"]
        e = events[ident]
        accepted = bool(e and e[-1]["cmd"]==["submit"] and e[-1]["ok"])
        answer = grade.check_receipts(e, source, row, accepted)
        if ident in memo["rejected"]:
            out = [memo["rejected"][ident]]
        elif answer is None:
            out = ["abstained"]
        elif execute:
            try:
                out = run(key, work.apply_edits(source, answer))
            except (subprocess.TimeoutExpired, RuntimeError, json.JSONDecodeError):
                out = ["execution error"]
        else:
            out = cache[ident]
        outputs[ident] = out
        expected = oracle[key]
        passed = int(out == expected)
        results.append(dict(task=key, id=ident, module=trial.ALL[key]["file"], panel=row["panel"],
                            arm=row["arm"], block=row["block"],
                            solved=passed, checks=sum(a == b for a,b in zip(out, expected)),
                            n_checks=len(expected), immediate=int(passed and len(e)==2),
                            reads=sum(r["cmd"][:1]==["read"] for r in e), ops=len(e),
                            bytes=sum(r["size"] for r in e), extra=row["added_bytes"],
                            edits=sum(len(r.get("attempt","").encode()) for r in e),
                            rejected=sum(not r["ok"] for r in e)))
    return {"trials":results,"outputs":outputs}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--observe", choices=trial.ALL, help=argparse.SUPPRESS)
    group.add_argument("--basis", action="store_true")
    group.add_argument("--collect", type=Path)
    group.add_argument("--score-reviewed", action="store_true")
    group.add_argument("--retest", action="store_true")
    args = cli.parse_args()
    if not __debug__:
        cli.error("Use assertions")
    if args.observe:
        observe_one(args.observe,sys.stdin.read())
    elif args.basis:
        refs = basis()
        assert refs == basis()
        save("basis.json",refs)
    elif args.collect:
        collect(args.collect)
    elif args.score_reviewed:
        save("outcomes.json",evaluate(True))
    else:
        assert evaluate(args.retest) == get("outcomes.json")
        print("Rechecked receipt and grade records")

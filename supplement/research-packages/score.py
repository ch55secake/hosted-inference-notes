"""Check host receipts and the exact observed grades for the transfer study."""
import argparse
import json
from pathlib import Path
import re
import subprocess

import common
from common import BASE, SLICES, work, grade, read, write, digest


def accepted(log):
    return bool(log and log[-1]["cmd"]==["submit"] and log[-1]["ok"])


def collect(folder):
    plan=read("schedule.json")
    data=common.cases()
    assert common.schedule(data)==plan
    result={}
    for row in plan:
        ident=row["id"]
        path=folder/ident
        assert digest(path/"task.txt")==row["source_sha256"]
        assert digest(path/"issue.txt")==row["prompt_sha256"]
        assert digest(path/"work.py")==digest(SLICES/"work.py")
        ledger=(path/"receipts.jsonl").read_text().splitlines()
        log=[json.loads(line) for line in ledger]
        answer=grade.check_receipts(log,data[row["task"]]["source"],row,accepted(log))
        assert log
        if answer is not None:
            assert answer==json.loads((path/"answer.json").read_bytes())
        else:
            assert not (path/"answer.json").exists()
        result[ident]=log
    write("events.json",result)


def measure(row,log,solved):
    reads=[r for r in log if r["cmd"][:1]==["read"]]
    def literal(args):
        return [not re.fullmatch(r"\d+(?:-\d+)?",arg) for arg in args]
    kinds=[literal(r["cmd"][1:]) for r in reads]
    return dict(**{k:row[k] for k in ("id","task","project","arm","block","pair")},
                ops=len(log),reads=len(reads),solved=int(solved),immediate=int(solved and not reads),
                rejected=sum(not r["ok"] for r in log),bytes=sum(r["size"] for r in log),
                first=reads[0]["size"] if reads else 0,
                later=sum(r["size"] for r in reads[1:]),
                initial_search=int(bool(kinds and kinds[0]) and all(kinds[0])),
                any_search=int(any(any(entry) for entry in kinds)),
                with_read=int(bool(reads)),added=row["added_bytes"])


def evaluate(retest=False):
    plan=read("schedule.json")
    cases=common.cases()
    events=read("events.json")
    review=read("review.json")
    assert review["sha256"]==digest(BASE/"events.json")
    assert common.schedule(cases)==plan
    assert set(events)=={r["id"] for r in plan}
    assert set(review["rejected"])<=set(events)
    if retest:
        import create
        create.check_python()
        assert create.generate()==cases
    else:
        observed=read("outcomes.json")["outputs"]
        assert observed.keys()==events.keys()
    rows=[]
    outputs={}
    for r in plan:
        case=cases[r["task"]]
        ident=r["id"]
        log=events[ident]
        assert log and sum(e["cmd"]==["issue"] for e in log)==1
        answer=grade.check_receipts(log,case["source"],r,accepted(log))
        target=[x["output"] for x in case["reference"]]
        if ident in review["rejected"]:
            values=[review["rejected"][ident]]
        elif answer is None:
            values=["abstained"]
        elif retest:
            try:
                src=work.apply_edits(case["source"],answer)
                out=create.observe(r["project"],r["task"],src)
                values=[e["output"] for e in out]
            except (RuntimeError,subprocess.TimeoutExpired,ValueError):
                values=["execution error"]
        else:
            values=observed[ident]
        outputs[ident]=values
        metrics=measure(r,log,values==target)
        metrics["agreement"]=sum(x==y for x,y in zip(values,target))
        metrics["public"]=int(bool(values) and values[0]==target[0])
        rows.append(metrics)
    return {"outputs":outputs,"trials":rows}


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    m=cli.add_mutually_exclusive_group()
    m.add_argument("--collect",type=Path)
    m.add_argument("--score-reviewed",action="store_true")
    m.add_argument("--retest",action="store_true")
    a=cli.parse_args()
    if not __debug__:
        cli.error("enable assertions")
    if a.collect:
        collect(a.collect)
    elif a.score_reviewed:
        write("outcomes.json",evaluate(True))
    else:
        assert read("outcomes.json")==evaluate(a.retest)
        print("Verified assignments, receipts and outcomes.")

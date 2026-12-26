"""Supplementary coverage audit. The ordinary verification path reads text only."""
import argparse
import importlib
import json
import re
import subprocess
import sys

import analysis
import common
import create
import score
from common import BASE, NAMES, work, read, write


def check_values(values):
    assert isinstance(values,list) and len(values)==24
    for text in values:
        assert isinstance(text,str) and not re.search(r" at 0x[0-9a-fA-F]{7,}",text),text
    return values


def run(project,task,source):
    args=[sys.executable,"-E","-s","-S","-B",str(BASE/"challenge.py"),
          "--observe",project,task]
    job=subprocess.run(args,cwd=BASE,env={"LANG":"C","LC_ALL":"C","TZ":"UTC"},
                       input=source,text=True,capture_output=True,timeout=25)
    if job.returncode:
        raise RuntimeError(job.stderr[-480:])
    return check_values(json.loads(job.stdout))


def controls():
    create.check_python()
    cases=common.cases()
    data={}
    for name in NAMES:
        module=importlib.import_module(name)
        for k in sorted(module.CASES):
            fixture=cases[k]
            trial=module.source(k,False)
            good=module.source(k,True)
            assert trial==fixture["source"]
            assert fixture["reference_sha256"]==work.digest(good)
            left=run(name,k,trial)
            right=run(name,k,good)
            assert 0<sum(a!=b for a,b in zip(left,right,strict=True))<24
            data[k]={"original":left,"reference":right}
    assert data.keys()==cases.keys()
    return data


def check_frozen():
    names=set()
    for line in (BASE/"extended.sha256").read_text().splitlines():
        digest,name=line.split(maxsplit=1)
        assert name not in names and common.digest(BASE/name)==digest
        names.add(name)
    assert names=={"challenge.py","extension.md","extended_basis.json",*(
                    "extended_"+p+".py" for p in NAMES)}


def replay():
    check_frozen()
    assert read("extended_basis.json")==controls()
    # Confirm all edited sources, receipts and the digest of the review.
    primary=score.evaluate(False)
    assert primary==read("outcomes.json")
    cases=common.cases()
    events=read("events.json")
    assert read("review.json")["rejected"]=={}
    data={}
    for r in primary["trials"]:
        ident=r["id"]
        assert score.accepted(events[ident])
        proposal=json.loads(events[ident][-1]["attempt"])
        src=work.apply_edits(cases[r["task"]]["source"],proposal)
        try:
            values=run(r["project"],r["task"],src)
        except (RuntimeError,subprocess.TimeoutExpired,ValueError,AssertionError):
            values=["execution error"]
        data[ident]=values
    return data


def analyze(data):
    basis=read("extended_basis.json")
    cases=common.cases()
    primary=read("outcomes.json")["trials"]
    assert set(data)=={r["id"] for r in primary}
    assert set(basis)==set(cases)
    edits={}
    changed={}
    for key,v in basis.items():
        a,b=map(check_values,(v["original"],v["reference"]))
        changed[key]=sum(x!=y for x,y in zip(a,b,strict=True))
        assert 0<changed[key]<24
    new=[]
    for r in primary:
        k=r["id"]
        out=data[k]
        goal=basis[r["task"]]["reference"]
        mask=list(range(24)) if out==["execution error"] else [
            j for j,(a,b) in enumerate(zip(check_values(out),goal,strict=True)) if a!=b]
        edits[k]=mask
        new.append(dict(r,solved=int(r["solved"] and not mask),
                        agreement=r["agreement"]+24-len(mask)))
    changes=[r["id"] for r,n in zip(primary,new,strict=True) if r["solved"]!=n["solved"]]
    by_issue={k:analysis.by_arm(v) for k,v in analysis.group(new,"task").items()}
    within={a:[k for k,counts in by_issue.items() if counts[a]["solved"]==1]
            for a in common.REPORTS}
    splits={p:analysis.by_arm(v) for p,v in analysis.group(new,"project").items()}
    return dict(reference_changes=changed,total_changed=sum(changed.values()),wrong_extra=edits,
                newly_failed=changes,totals=analysis.by_arm(new),projects=splits,issues=by_issue,
                mismatch=within,joint=analysis.common_successes(new),
                reversed_joint=analysis.common_successes(new,True),
                extended_intervals=analysis.bootstrap(new),
                descriptive_randomization=analysis.test(new))


def audit(retest):
    check_frozen()
    data=read("extended_observed.json")
    if retest:
        assert data==replay()
    result=analyze(data)
    assert result==read("extended_summary.json")
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--observe",nargs=2,help=argparse.SUPPRESS)
    mode.add_argument("--controls",action="store_true")
    mode.add_argument("--grade",action="store_true")
    mode.add_argument("--retest",action="store_true")
    args=parser.parse_args()
    if not __debug__:
        parser.error("enable assertions")
    if args.observe:
        create.check_python()
        name,k=args.observe
        assert name in NAMES
        m=importlib.import_module("extended_"+name)
        print(json.dumps(check_values(m.observe(k,sys.stdin.read()))))
    elif args.controls:
        assert not (BASE/"extended_basis.json").exists()
        a=controls()
        assert a==controls()
        write("extended_basis.json",a)
    elif args.grade:
        assert not (BASE/"extended_observed.json").exists()
        result=replay()
        write("extended_observed.json",result)
        write("extended_summary.json",analyze(result))
    else:
        print(audit(args.retest)["totals"])

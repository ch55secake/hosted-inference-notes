"""Replay paper 43 from the distributed observations. Check the exact test twice."""
import argparse
from collections import Counter
from itertools import combinations, product
from pathlib import Path
from zipfile import ZipFile

import analysis
import challenge
import sensitivity
import common
from common import BASE,MAP,SLICES,read
import score
import timing


def integrity():
    for m in ("frozen.sha256","prior.sha256","SHA256SUMS"):
        names=set()
        for line in (BASE/m).read_text().splitlines():
            sha,name=line.split(maxsplit=1)
            target=(BASE/name).resolve()
            allowed={SLICES,MAP} if m=="prior.sha256" else {BASE}
            assert target.parent in allowed and name not in names
            names.add(name)
            assert common.digest(target)==sha,name
        if m=="SHA256SUMS":
            assert names=={p.name for p in BASE.iterdir()
                           if p.is_file() and not p.name.startswith(".") and p.name!=m}
    for label in common.NAMES:
        with ZipFile(BASE/(label+".zip")) as z:
            assert z.testzip() is None
            assert all(not name.startswith("/") and ".." not in name for name in z.namelist())
            assert any("license" in name.lower() for name in z.namelist())
    with ZipFile(BASE/"inputs.zip") as z:
        assert z.testzip() is None
        assert len([f for f in z.namelist() if f.endswith(".py")])==18


def crosscheck(rows):
    """Alternative test by complementing complete observed issue pairs.

    For each project, choose any subset of original ABBA tasks and an equal
    number of BAAB tasks. Swapping the two arm labels for those tasks gives
    another balanced sequence. This maps one-to-one to all assignments.
    Assess the exact rate inequality with integer cross products.
    """
    units=analysis.group(rows,"task")
    base=[0,0,0,0]
    options=[]

    for name in sorted({r["project"] for r in rows}):
        types={"plain":[],"names":[]}
        for task,group in units.items():
            if group[0]["project"]!=name:
                continue
            seq=sorted(group,key=lambda v:v["block"])
            assert len(seq)==4 and seq[0]["arm"]==seq[3]["arm"]!=seq[2]["arm"]==seq[1]["arm"]
            subtotal=[0,0,0,0]
            for r in seq:
                idx=2 if r["arm"]=="names" else 0
                subtotal[idx]+=r["ops"]
                subtotal[idx+1]+=r["solved"]
            a,b,c,d=subtotal
            for i,v in enumerate(subtotal):
                base[i]+=v
            types[seq[0]["arm"]].append((c-a,d-b))
        left,right=types.values()
        assert len(left)==len(right)
        shifts=[]
        for k in range(len(left)+1):
            for group1,group2 in product(combinations(left,k),combinations(right,k)):
                changes=group1+group2
                shifts.append((sum(v[0] for v in changes),sum(v[1] for v in changes)))
        options.append(shifts)
    a,b,c,d=base
    extreme=invalid=n=0
    for allocation in product(*options):
        x,y=map(sum,zip(*allocation))
        n+=1
        if not (b+y)*(d-y):
            invalid+=1
            extreme+=1
        else:
            extreme+=abs((a+x)*(d-y)-(b+y)*(c-x))*b*d>=abs(a*d-b*c)*(b+y)*(d-y)
    if not b*d:
        extreme=n
    return dict(extreme=extreme,undefined=invalid,assignments=n,p=extreme/n if b*d else None)


def audit(retest=False,paper=None):
    integrity()
    cases=common.cases()
    assert Counter(v["project"] for v in cases.values())=={p:6 for p in common.NAMES}
    assert len({m["file"] for m in cases.values()})==9
    changes=0
    for obj in cases.values():
        a,b=obj["original"],obj["reference"]
        assert len(a)==len(b)==12
        assert a[0]["output"]!=b[0]["output"] and a[1]["output"]==b[1]["output"]
        changes+=sum(x["output"]!=y["output"] for x,y in zip(a,b))
        assert 0<=len(obj["locations"].encode())<=384
    assert changes==127
    assert sum(len(m["locations"].encode()) for m in cases.values())==4969
    trials=score.evaluate(retest)
    assert trials==read("outcomes.json")
    summary=analysis.describe(trials["trials"])
    assert summary==read("summary.json")
    sensitivity_results=sensitivity.compare(trials["trials"])
    assert sensitivity_results==read("sensitivity.json")
    assert sensitivity_results["count_test"]==crosscheck(
        [dict(r,solved=1) for r in trials["trials"]])
    extended=challenge.audit(retest)
    assert extended["total_changed"]==275
    assert summary["randomization"]==crosscheck(trials["trials"])
    assert summary["randomization"]["assignments"]==8000
    events=read("events.json")
    plan=read("schedule.json")
    assert len(events)==len(plan)==72
    for arm in common.REPORTS:
        v=summary["splits"]["total"][arm]
        reports=[r for r in plan if r["arm"]==arm]
        assert len(reports)==36
        logs=[events[r["id"]] for r in reports]
        flat=[entry for log in logs for entry in log]
        assert len(flat)==v["ops"]
        assert sum(e["cmd"][0]=="read" for e in flat)==v["reads"]
        assert sum(e["size"] for e in flat)==v["bytes"]
        assert sum(trials["outputs"][r["id"]]==[a["output"] for a in cases[r["task"]]["reference"]]
                   for r in reports)==v["solved"]
        print(arm,v["ops"],"operations and",v["solved"],"initial passes,",
              extended["totals"][arm]["solved"],"under expanded tests")
    print("Timing in milliseconds",timing.summarize(read("timing.json")))
    if paper:
        import tables
        manuscript=paper.read_text()
        for row in tables.lines(summary,extended):
            assert manuscript.count(row)==1,row
    print("Balanced allocation and both exact calculations agree.")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retest",action="store_true",help="execute approved participant edits")
    parser.add_argument("--paper",type=Path)
    args=parser.parse_args()
    if not __debug__:
        parser.error("enable assertions")
    audit(args.retest,args.paper)

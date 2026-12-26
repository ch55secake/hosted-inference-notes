"""Exploratory perturbations to the prespecified package endpoint."""
from collections import Counter
from itertools import product
from math import comb

import json

import analysis
import common


def contrast(rows):
    a,b=analysis.by_arm(rows).values()
    return {"ops":[a["ops"],b["ops"]],"solved":[a["solved"],b["solved"]],
            "rates":[a["rate"],b["rate"]],"bytes":[a["bytes"],b["bytes"]],
            "relative_rate":b["rate"]/a["rate"]-1,
            "relative_bytes":b["bytes"]/a["bytes"]-1,
            "relative_bytes_per_pass":(b["bytes"]*a["solved"])/(a["bytes"]*b["solved"])-1}


def joint_allocations(rows):
    """Count when the assignment with more passes also uses fewer operations."""
    groups=analysis.group(rows,"project")
    target=analysis.by_arm(rows)
    left,right=target.values()
    minimum=abs(left["ops"]-right["ops"])
    outcomes=Counter()
    for parts in product(*(analysis.patterns(v) for v in groups.values())):
        a,b,c,d=analysis.add(parts)
        winner="plain" if b>d else "names" if d>b else "tie"
        saving=c-a if b>d else a-c if d>b else 0
        outcomes[winner,abs(b-d),saving>=minimum]+=1
    return [{"more_passes":key,"absolute_pass_gap":diff,
             "saves_at_least_observed":saves,"allocations":n}
            for (key,diff,saves),n in sorted(outcomes.items())]


def diversity(rows):
    events=common.read("events.json")
    data=common.cases()
    texts={}
    for r in rows:
        entry=events[r["id"]][-1]
        assert entry["ok"] and entry["cmd"]==["submit"]
        source=data[r["task"]]["source"]
        body=common.work.apply_edits(source,json.loads(entry["attempt"]))
        texts[r["task"],r["arm"],r["pair"]]=common.work.digest(body)
    issues=analysis.group(rows,"task")
    same={a:sum(texts[t,a,1]==texts[t,a,2] for t in issues) for a in common.REPORTS}
    all_equal=[t for t in issues if len({v for (k,a,b),v in texts.items() if k==t})==1]
    return dict(repeat_matches=same,all_four_identical=all_equal,
                distinct_submitted_files=len(set(texts.values())),
                distinct_within_issue=sum(len({v for (k,a,b),v in texts.items() if k==t}) for t in issues))


def compare(rows):
    data=common.cases()
    files=sorted({m["file"] for m in data.values()})
    by_task=analysis.group(rows,"task")
    total=contrast(rows)
    uncommon=[]
    for k,v in by_task.items():
        a,b=analysis.by_arm(v).values()
        if a["solved"]!=b["solved"]:
            uncommon.append(k)
    without={file:contrast([r for r in rows if data[r["task"]]["file"]!=file])
             for file in files}
    reads=contrast([dict(r,ops=r["reads"]) for r in rows])
    kept=contrast([dict(r,ops=r["ops"]-r["rejected"]) for r in rows])
    op_test=analysis.test([dict(r,solved=1) for r in rows])
    # Independent check of the allocation counts by integer operation differences.
    freq=Counter()
    for parts in product(*(analysis.patterns(v) for v in analysis.group(rows,"project").values())):
        freq[sum(a-c for a,b,c,d in parts)]+=1
    threshold=abs(total["ops"][0]-total["ops"][1])
    assert sum(n for k,n in freq.items() if abs(k)>=threshold)==op_test["extreme"]
    assert sum(freq.values())==op_test["assignments"]==comb(6,3)**3
    one_read={a:sum(r["reads"]==1 for r in rows if r["arm"]==a) for a in common.REPORTS}
    return dict(total=total,omit_grade_changes=contrast([r for r in rows if r["task"] not in uncommon]),
                affected=uncommon,drop_file=without,reads_only=reads,successful_ops=kept,
                count_test=op_test,one_read=one_read,joint=joint_allocations(rows),
                diversity=diversity(rows))


if __name__=="__main__":
    result=compare(common.read("outcomes.json")["trials"])
    common.write("sensitivity.json",result)
    for k,v in result.items():
        if k=="drop_file":
            print(k,{a:round(100*b["relative_rate"],2) for a,b in v.items()})
        else:
            print(k,v)

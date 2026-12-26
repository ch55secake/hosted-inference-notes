"""Recompute the paper 44 tables and task-level sensitivity statistics."""
from collections import Counter
from fractions import Fraction
from itertools import product
import json
from random import Random

import collect
from design import HERE, PANELS

SEED=2026122644
DRAWS=20_000
CONTRASTS=[
    ("screen-style","slimskills","style"),
    ("screen-style","style","stylebare"),
    ("screen-style","slimskills","stylebare"),
    ("final-django","stock","concise"),
    ("screen-django","stock","concise"),
    ("screen-django","stock","stock2"),
    ("screen-django","stock2","concise"),
    ("screen-tools","slim","slimconcise"),
    ("final-small","stock","concise"),
    ("default-small","stock","slimskills"),
    ("language","turkish","turkishIn"),
    ("language","stock","turkish"),
    ("language","stock","turkishIn"),
    ("language","stock","chinese"),
]
METRICS=("requests","turns","price","output")
FIELDS=("rate","requests","turns","price","output","pass_fraction","absolute_rate")


def ratio(a,b):
    return a/b if b else None


def relative(a,b):
    return b/a-1 if a else None


def totals(rows):
    d={k:sum(r[k] for r in rows) for k in
       ("price","turns","output","input","cacheRead","cacheWrite","tokens","compactions")}
    for k in collect.CHARS:
        d[k]=None if any(r[k] is None for r in rows) else sum(r[k] for r in rows)
    d["n"]=len(rows)
    d["menus"]={str(k):n for k,n in sorted(Counter(r["tools"] for r in rows).items())}
    d["solved"]=sum(r["passed"]==r["of"] for r in rows)
    d["tools"]={tool:sum(r["calls"].get(tool,0) for r in rows) for tool in collect.NAMES}
    d["requests"]=sum(d["tools"].values())
    d["aligned"]=sum(sum(r["calls"].values())+1==r["turns"] for r in rows)
    d["rate"]=ratio(d["requests"],d["solved"])
    d["estimate_per_pass"]=ratio(d["price"],d["solved"])
    return d


def both(pairs):
    return [totals([p[j] for p in pairs]) for j in (0,1)]


def effects(a,b):
    # Entries are in METRICS order, then successes and assignment count.
    x,y=a[4],b[4]
    assert a[5]==b[5] and a[5]>0
    return (relative(a[0]*y,b[0]*x) if x and y else None,
            relative(a[0],b[0]),relative(a[1],b[1]),relative(a[2],b[2]),
            relative(a[3],b[3]),(y-x)/a[5],b[0]/y-a[0]/x if x and y else None)


def vector(stats):
    return tuple(d[k] for d in stats for k in (*METRICS,"solved","n"))


def change(t):
    return dict(zip(FIELDS,effects(t[:6],t[6:]),strict=True))


def pct_interval(series):
    valid=sorted(x for x in series if x is not None)
    def pct(p):
        h=p*(len(valid)-1)
        i=int(h)
        return valid[i]+(h-i)*(valid[min(i+1,len(valid)-1)]-valid[i])
    return {"limits":[pct(.025),pct(.975)] if valid else None,
            "undefined":len(series)-len(valid)}


def add(vectors):
    return tuple(map(sum,zip(*vectors,strict=True)))


def bootstrap(units,draws=DRAWS):
    rng=Random(SEED)
    sample=[]
    for _ in range(draws):
        v=add(rng.choice(units) for __ in units)
        sample.append(effects(v[:6],v[6:]))
    return {k:pct_interval(series) for k,series in zip(FIELDS,zip(*sample),strict=True)}


def exchanges(units):
    """Descriptive orientation sensitivity using exact rational rates."""
    def diff(v):
        return abs(Fraction(v[0],v[4])-Fraction(v[6],v[10])) if v[4]*v[10] else None
    observed=diff(add(units))
    n=undefined=extreme=ties=0
    for order in product((False,True),repeat=len(units)):
        flipped=add(unit[6:]+unit[:6] if swap else unit for unit,swap in zip(units,order))
        z=diff(flipped)
        n+=1
        undefined+=int(z is None)
        if observed is None or z is None or z>=observed:
            extreme+=1
        ties+=int(z is not None and z==observed)
    return dict(assignments=n,at_least=extreme,undefined=undefined,ties=ties,
                fraction=extreme/n if observed is not None else None)


def compare(rows,contrast,draws=DRAWS):
    panel,a,b=contrast
    tasks,rounds,arms=PANELS[panel]
    assert a!=b and {a,b}<=set(arms)
    block={(r["task"],r["round"],r["arm"]):r for r in rows if r["panel"]==panel}
    task_pairs=[]
    for i in range(len(tasks)):
        task_pairs.append([(block[i,j,a],block[i,j,b]) for j in range(1,rounds+1)])
    paired=[t for v in task_pairs for t in v]
    head=both(paired)
    task_stats=[both(t) for t in task_pairs]
    units=[vector(t) for t in task_stats]
    assert add(units)==vector(head)
    byround=[both(column) for column in map(list,zip(*task_pairs,strict=True))]
    cells={key:[] for key in ("00","01","10","11")}
    for pair in paired:
        cell="".join(str(int(r["passed"]==r["of"])) for r in pair)
        cells[cell].append(pair)
    cells={k:both(v) for k,v in cells.items()}
    dirs={}
    for k in ("requests","price","solved","turns","output"):
        diffs=[y[k]-x[k] for x,y in task_stats]
        dirs[k]={"down":sum(v<0 for v in diffs),"up":sum(v>0 for v in diffs),
                 "tied":diffs.count(0)}
    omission=[change(add(units[:j]+units[j+1:])) for j in range(len(units))]
    left,right=head
    gate=(left["rate"] is not None and right["rate"] is not None
          and right["rate"]<left["rate"] and right["requests"]<left["requests"]
          and right["turns"]<=left["turns"] and right["price"]<=left["price"]
          and right["solved"]>=left["solved"])
    text=None
    if left["finalChars"] is not None and right["finalChars"] is not None:
        full=[v["finalChars"]+v["interimChars"] for v in head]
        text={"total":full,"total_change":relative(*full),
              "last_change":relative(left["finalChars"],right["finalChars"]),
              "earlier_change":relative(left["interimChars"],right["interimChars"])}
    result=dict(totals=head,tasks=task_stats,rounds=byround,cells=cells,directions=dirs,
                changes=change(vector(head)),intervals=bootstrap(units,draws),
                drop=omission,gate=gate,text=text)
    if contrast==CONTRASTS[0]:
        result["exchange"]=exchanges(units)
    return result


def summarize(rows):
    collect.check(rows)
    summary={":".join(k):compare(rows,k) for k in CONTRASTS}
    return dict(contrasts=summary,overlap=collect.overlap(rows),
                duplicates=collect.duplicates(rows),all_records=totals(rows))


def save(path,obj):
    path.write_text(json.dumps(obj,sort_keys=True,indent=2,ensure_ascii=False)+"\n")


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("enable assertions")
    result=summarize(collect.load())
    save(HERE/"results.json",result)
    for label,d in result["contrasts"].items():
        print(label,"per pass",round(100*d["changes"]["rate"],2),
              "interval",*[round(100*v,2) for v in d["intervals"]["rate"]["limits"]],
              "pass cells",[p[0]["n"] for p in d["cells"].values()],"gate",d["gate"])
    print(next(iter(result["contrasts"].values()))["exchange"])

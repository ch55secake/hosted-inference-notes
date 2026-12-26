"""Task-stratified estimates and an exact test on balanced ABBA assignments."""
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import product, combinations
from random import Random

from common import read,write,NAMES,REPORTS,SEED

DRAWS=20_000
METRICS=("ops","solved","reads","bytes","initial_search","any_search","immediate",
         "rejected","first","later","with_read","added","agreement","public")


def divide(a,b):
    return a/b if b else None


def counts(rows):
    d={k:sum(r[k] for r in rows) for k in METRICS}
    d["sessions"]=len(rows)
    d["rate"]=divide(d["ops"],d["solved"])
    d["ops_per_case"]=divide(d["ops"],len(rows))
    d["first_search_fraction"]=divide(d["initial_search"],d["with_read"])
    return d


def by_arm(rows):
    return {a:counts([r for r in rows if r["arm"]==a]) for a in REPORTS}


def group(rows,field):
    grouped=defaultdict(list)
    for r in rows:
        grouped[r[field]].append(r)
    return {k:grouped[k] for k in sorted(grouped)}


def add(vs):
    return tuple(map(sum,zip(*vs,strict=True)))


def vector(rows):
    """Return balanced sufficient statistics from one issue."""
    a,b=by_arm(rows).values()
    assert a["sessions"]==b["sessions"]==2
    return (2,a["ops"],a["solved"],a["bytes"],b["ops"],b["solved"],b["bytes"])


def deltas(v):
    n,ca,pa,ba,cb,pb,bb=v
    return (cb/pb-ca/pa if pb and pa else None,
            (cb*pa)/(ca*pb)-1 if pb and pa and ca else None,
            (cb-ca)/n,(pb-pa)/n,bb/ba-1 if ba else None)



def interval(series):
    seq=sorted(v for v in series if v is not None)
    def quantile(p):
        x=(len(seq)-1)*p
        i=int(x)
        return seq[i]+(seq[min(i+1,len(seq)-1)]-seq[i])*(x-i)
    return {"undefined":len(series)-len(seq),
            "limits":[quantile(.025),quantile(.975)] if seq else None}


def bootstrap(rows):
    rng=Random(SEED)
    strata=[[vector(v) for v in group(group_rows,"task").values()]
            for group_rows in group(rows,"project").values()]
    observed=deltas(add(v for unit in strata for v in unit))
    samples=[deltas(add(rng.choice(unit) for unit in strata for _ in unit))
             for _ in range(DRAWS)]
    labels=["rate","relative_rate","ops_per_case","pass","relative_bytes"]
    return {k:{"value":x, **interval(sample)}
            for k,x,sample in zip(labels,observed,zip(*samples),strict=True)}


def patterns(rows):
    """All ABBA assignments with the prescribed balance for one package."""
    tasks=group(rows,"task")
    assert all(sorted(x["block"] for x in v)==[1,2,3,4] for v in tasks.values())
    for selected in combinations(sorted(tasks),len(tasks)//2):
        a,b=[0,0],[0,0]
        for r in rows:
            is_plain=(r["task"] in selected)==(r["block"] in (1,4))
            bucket=a if is_plain else b
            bucket[0]+=r["ops"]
            bucket[1]+=r["solved"]
        yield (*a,*b)



def test(rows):
    """Exact randomization inference conditional on case, project and period."""
    plain,names=by_arm(rows).values()
    def absolute(ca,pa,cb,pb):
        return abs(Fraction(cb,pb)-Fraction(ca,pa)) if pa and pb else None
    actual=absolute(plain["ops"],plain["solved"],names["ops"],names["solved"])
    distribution=Counter(add(items) for items in product(
        *(list(patterns(v)) for v in group(rows,"project").values())))
    assert (plain["ops"],plain["solved"],names["ops"],names["solved"]) in distribution
    extreme=undefined=0
    for v,freq in distribution.items():
        stat=absolute(*v)
        undefined += (stat is None)*freq
        if stat is None or actual is None or stat>=actual:
            extreme+=freq
    total=sum(distribution.values())
    return {"assignments":total,"extreme":extreme,"undefined":undefined,
            "p":extreme/total if actual is not None else None}


def common_successes(rows,flip=False):
    index={(r["task"],r["pair"],r["arm"]):r for r in rows}
    tasks=group(rows,"task")
    pairs=[]
    for task in tasks:
        for j in (1,2):
            left=index[task,j,"plain"]
            right=index[task,3-j if flip else j,"names"]
            pairs.append((left,right))
    d=Counter(str(a["solved"])+str(b["solved"]) for a,b in pairs)
    retained=[r for a,b in pairs if a["solved"] and b["solved"] for r in (a,b)]
    return {"cells":{k:d[k] for k in ("00","01","10","11")},
            "on_joint":by_arm(retained)}



def describe(rows):
    by_task={k:by_arm(v) for k,v in group(rows,"task").items()}
    splits={"total":by_arm(rows)}
    for name,sub in group(rows,"project").items():
        splits[name]=by_arm(sub)
        splits["without_"+name]=by_arm([r for r in rows if r["project"]!=name])
    for pair,sub in group(rows,"pair").items():
        splits["round_"+str(pair)]=by_arm(sub)
    directions={}
    for key in ("ops","solved","bytes"):
        delta=[c["names"][key]-c["plain"][key] for c in by_task.values()]
        directions[key]={"lower":sum(v<0 for v in delta),"higher":sum(v>0 for v in delta),
                         "tie":delta.count(0)}
    mismatch={a:sorted(k for k,v in by_task.items() if v[a]["solved"]==1) for a in REPORTS}
    return {"splits":splits,"bootstrap":bootstrap(rows),"randomization":test(rows),
            "directions":directions,"within_arm_mismatch":mismatch,
            "recorded_pairing":common_successes(rows),"other_pairing":common_successes(rows,True),
            "issues":by_task}


if __name__=="__main__":
    result=describe(read("outcomes.json")["trials"])
    write("summary.json",result)
    for key in ("bootstrap","randomization","directions","within_arm_mismatch"):
        print(key,result[key])
    for label,arms in result["splits"].items():
        print(label,tuple((k,info["ops"],info["solved"],info["bytes"]) for k,info in arms.items()))

"""Compare tool use on paired coding tasks without a provider connection.

One CSV row per (stratum, task, round). Use a consistent task set across
rounds. Pass only anonymized numeric data and opaque grouping labels.
Consult README.md for the supported design and scope.
"""
import argparse
import csv
from collections import Counter, defaultdict
import json
from math import comb
from pathlib import Path
from random import Random

FIELDS = ("group","task","round","before_calls","before_pass","after_calls","after_pass")
METRICS = ("calls_per_pass","relative_calls_per_pass","calls_per_run","pass_fraction")
SEED = 2026122642


def data(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise ValueError("expected header " + ",".join(FIELDS))
        for i, row in enumerate(reader, 2):
            if None in row or not all(row.get(k,"") and row[k].strip() for k in FIELDS):
                raise ValueError(f"missing value or extra field in row {i}")
            yield tuple(row[k].strip() for k in FIELDS[:3]) + tuple(int(row[k]) for k in FIELDS[3:])


def organize(rows):
    seen, rounds, groups = set(), defaultdict(set), defaultdict(list)
    for group, task, r, a, b, c, d in rows:
        if (group,task,r) in seen:
            raise ValueError("repeated block")
        if any(type(x) is not int for x in (a,b,c,d)) or min(a,c)<0 or {b,d}-{0,1}:
            raise ValueError("use nonnegative integer counts and binary grades")
        seen.add((group,task,r))
        rounds[group,task].add(r)
        groups[group,task].append((a,b,c,d))
    if not groups or len({frozenset(x) for x in rounds.values()})!=1:
        raise ValueError("all tasks must have the same nonempty set of rounds")
    return groups


def total(entries):
    return tuple(map(sum,zip(*entries,strict=True)))


def delta(n, a, b, c, d):
    return (c/d-a/b if b and d else None,
            c*b/(d*a)-1 if b and d and a else None,
            (c-a)/n, (d-b)/n)


def interval(values):
    data = sorted(v for v in values if v is not None)
    def at(p):
        f=p*(len(data)-1)
        i=int(f)
        return data[i]+(data[min(i+1,len(data)-1)]-data[i])*(f-i)
    return {"interval":[at(.025),at(.975)] if data else None,
            "defined":len(data), "undefined":len(values)-len(data)}


def choices(blocks):
    """Exact feasible change in tool count on joint passes, by joint count.

    All permutations within an issue are permitted. A zero-entry sum is 0.
    """
    pairs = {0:(0,0)}
    for cells in blocks.values():
        left=sorted(a for a,b,c,d in cells if b)
        right=sorted(c for a,b,c,d in cells if d)
        lo=max(0,len(left)+len(right)-len(cells))
        hi=min(len(left),len(right))
        nxt={}
        for k in range(lo,hi+1):
            small=sum(right[:k])-sum(left[len(left)-k:])
            large=sum(right[len(right)-k:])-sum(left[:k])
            for j,(a,b) in pairs.items():
                low,high=nxt.get(j+k,(a+small,b+large))
                nxt[j+k]=min(a+small,low),max(b+large,high)
        pairs=nxt
    return {str(k):list(v) for k,v in sorted(pairs.items())}


def analyze(rows, nboot=20_000):
    rows=list(rows)
    blocks=organize(rows)
    n=len(rows)
    units=defaultdict(list)
    for (g,t),runs in sorted(blocks.items()):
        units[g].append(total(runs))
    actual=total(row[3:] for row in rows)
    a,b,c,d=actual
    per_issue=[z for v in units.values() for z in v]
    up=sum(w>x for x,y,w,z in per_issue)
    down=sum(w<x for x,y,w,z in per_issue)
    discordant=up+down
    p=min(1,2*sum(comb(discordant,j) for j in range(min(up,down)+1))/2**discordant)
    strata=list(units.values())
    rng=Random(SEED)
    samples=[]
    if nboot and all(len(v)==1 for v in strata):
        raise ValueError("need at least one stratum with multiple tasks for resampling")
    for _ in range(nboot):
        draw=total(group[rng.randrange(len(group))] for group in strata for _ in group)
        samples.append(delta(n,*draw))
    cells={i:[0,0,0] for i in ("00","01","10","11")}
    for *_,x,y,w,z in rows:
        counts=cells[f"{y}{z}"]
        counts[0]+=1
        counts[1]+=x
        counts[2]+=w
    return {
        "issues":len(blocks), "blocks":n,
        "before":{"calls":a,"passed":b,"calls_per_pass":a/b if b else None},
        "after":{"calls":c,"passed":d,"calls_per_pass":c/d if d else None},
        "fewer_calls_and_lower_rate_without_pass_loss":bool(b and d>=b and c<a),
        "delta":dict(zip(METRICS,delta(n,*actual))),
        "bootstrap":{k:interval(col) for k,col in zip(METRICS,zip(*samples))},
        "issue_sign":{"more":up,"fewer":down,"ties":len(blocks)-discordant,"two_sided":p},
        "pass_cells":cells, "possible_joint_call_changes":choices(blocks)
    }


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("csv",type=Path,help="paired CSV as specified in README.md")
    opt=cli.parse_args()
    try:
        out=analyze(data(opt.csv))
    except (OSError, ValueError, csv.Error) as exc:
        cli.error(str(exc))
    print(json.dumps(out,indent=2,allow_nan=False))


if __name__=="__main__":
    main()

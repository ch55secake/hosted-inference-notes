"""Compare two pinned public releases and export the numeric rows only."""
import argparse
from collections import defaultdict
import csv
from decimal import Decimal
import json
from pathlib import Path

import design
from design import HERE, PANELS

SCALE=10**18
INTS=("passed","of","input","output","cacheRead","cacheWrite","tokens",
      "turns","compactions","tools")
CHARS=("finalChars","interimChars")
NAMES=("Bash","Edit","Grep","Read","TaskStop","ToolSearch","Write")


def encode(rows):
    return "".join(json.dumps(r,sort_keys=True,separators=(",",":"))+"\n" for r in rows).encode()


def load(name="measurements.jsonl"):
    return [json.loads(l) for l in (HERE/name).read_bytes().splitlines()]


def schema(row):
    p=row["panel"]
    i=row["task"]
    task_list,rounds,arms=PANELS[p]
    assert type(i) is int and 0<=i<len(task_list)
    assert type(row["round"]) is int and 1<=row["round"]<=rounds
    assert row["arm"] in arms
    assert set(row)=={"task","panel","round","arm","seconds","price","calls",*INTS,*CHARS}
    assert type(row["price"]) is int and row["price"]>0
    assert isinstance(row["seconds"],str) and Decimal(row["seconds"]).is_finite()
    assert Decimal(row["seconds"])>=0
    assert all(type(row[k]) is int and row[k]>=0 for k in INTS)
    assert row["of"]>0 and row["passed"]<=row["of"]
    for k in CHARS:
        if p=="screen-django":
            assert row[k] is None
        else:
            assert type(row[k]) is int and row[k]>=0
    assert row["tokens"]==sum(row[k] for k in ("input","output","cacheRead","cacheWrite"))
    assert isinstance(row["calls"],dict) and set(row["calls"])<=set(NAMES)
    assert all(type(v) is int and v>=0 for v in row["calls"].values())
    return p,task_list[i],row["round"],row["arm"]


def check(rows):
    keys=[schema(r) for r in rows]
    assert len(keys)==len(set(keys))==448 and set(keys)==design.keys()
    assert keys==sorted(keys)
    assert design.digest(json.dumps(keys).encode())=="e6ee205738f6a9430870d0b8ee8cfc088c8c2d5ce9346cd1f1505c33d32c263b"
    assert len({r["of"] for r in rows})==1
    return True


def measure(key,r):
    p,t,n,a=key
    cost=Decimal(str(r["cost"]))*SCALE
    assert cost==int(cost)
    calls=json.loads(r["calls"]) if isinstance(r["calls"],str) else r["calls"]
    assert r.get("overhead") in (None,0)
    result={k:r.get(k) for k in (*INTS,*CHARS)}
    result.update(panel=p,task=PANELS[p][0].index(t),round=n,arm=a,calls=calls,
                  price=int(cost),seconds=str(r["seconds"]))
    assert schema(result)==key
    return result


def collect():
    combined,original=design.sources()
    rows=[]
    for key in sorted(combined):
        a=measure(key,combined[key])
        b=measure(key,original[key])
        assert a==b,key
        rows.append(a)
    check(rows)
    return rows


def identity(r):
    return r["panel"],r["task"],r["round"],r["arm"]


def overlap(rows):
    index={identity(r):r for r in rows}
    mapped={"screen":"screen-django","django":"final-django","small":"final-small"}
    seen=set()
    with (HERE.parent/"research-early"/"observations.csv").open() as f:
        for r in csv.DictReader(f):
            key=mapped[r["source"]],int(r["task_index"])-1,int(r["round"]),r["arm"]
            assert key not in seen
            seen.add(key)
            v=index[key]
            assert v["price"]==Decimal(r["cost_usd"])*SCALE
            assert v["turns"]==int(r["turns"])
            assert int(v["passed"]==v["of"])==int(r["full_pass"])
    assert len(seen)==188
    matched=0
    for r in load("../research-components/measurements.jsonl"):
        k=identity(r)
        if k not in index:
            continue
        assert k not in seen
        seen.add(k)
        v=index[k]
        assert k[0]=="screen-tools"
        assert all(r[j]==v[j] for j in (*INTS[:-2],"seconds","price"))
        assert v["tools"]==r["menu"]
        assert sum(v["calls"].values())==r["calls"]
        assert all(v["calls"].get(j,0)==r.get(j,0) for j in NAMES)
        matched+=1
    assert matched==32
    return {"paper40":188,"paper42":matched,"new":len(index)-len(seen)}


def duplicates(rows):
    buckets=defaultdict(list)
    for r in rows:
        key=PANELS[r["panel"]][0][r["task"]],*(r[k] for k in ("price","input","output","cacheWrite",
              "cacheRead","turns","seconds","passed","of"))
        buckets[key].append(list(identity(r)))
    return [group for group in buckets.values() if len(group)>1]


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch",type=Path,required=True,help="output directory for numeric projection")
    args=parser.parse_args()
    if not __debug__:
        parser.error("enable assertions")
    data=collect()
    print("Prior membership",overlap(data),"Repeated fingerprints",duplicates(data))
    body=encode(data)
    args.fetch.mkdir(parents=True,exist_ok=True)
    path=args.fetch/"measurements.jsonl"
    assert path.resolve().parent!=HERE
    if path.exists():
        assert path.read_bytes()==body
    else:
        path.write_bytes(body)
    print(len(data),design.digest(body))

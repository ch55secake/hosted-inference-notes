"""Independent matched recount, exploratory accounting and publication tables."""
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import chain
import json
import math

import compare
from design import ROOT, DJANGO, PANELS, ids, validate
from collect import INDEX_SHA, TOOLS, SCALE

DATA_HASH = "44f7bb4aa5b90b1d23049bf80260e38a40ed67b4974f459395d8c4ca2bfedf4b"
RATES = {"input":20, "output":100, "cacheRead":1, "cacheWrite":40}  # tenths per million
SKILLS, STYLE, SCREEN, STREAM = ("swe-skills","swe-concise","screen-tools","swe-streams")
LABELS = {"stock":"Stock","slim":"Menu","slimconcise":"Menu+C",
          "slimskills":"Bundle","noconcise":"Menu+D","max":"Max"}


def load():
    data = (ROOT/"measurements.jsonl").read_bytes()
    assert sha256(data).hexdigest()==DATA_HASH
    rows = [json.loads(line) for line in data.splitlines()]
    assert len(rows)==649
    names = ids()
    meta = {}
    for r in rows:
        screen = r["panel"]==SCREEN
        subject=(DJANGO if screen else names)[r["task"]]
        key=(r["panel"]+".ndjson",subject,r["round"],r["arm"])
        assert key not in meta
        meta[key]=(None if screen else r["repo"],r["order"],r["shard"])
        assert sum(r[k] for k in TOOLS)==r["calls"]
        assert sum(r[k] for k in RATES)==r["tokens"]
        assert r["of"]==1 and r["passed"]==r["pass"] in {0,1}
    assert validate(meta)==INDEX_SHA
    return rows


def paired(rows,a,b):
    """One matched task-round per row, repository strata in streams only."""
    by_key = {(v["task"],v["round"],v["arm"]):v for v in rows}
    pairs = []
    for left in rows:
        if left["arm"]!=a:
            continue
        t,j=left["task"],left["round"]
        right=by_key[t,j,b]
        assert all(left[k]==right[k] for k in ("panel","repo","order","shard","of"))
        group=left["repo"] if left["panel"]==STREAM else "all"
        pairs.append((group,t,j,left["calls"],left["pass"],right["calls"],right["pass"]))
    assert len(pairs)==sum(v["arm"]==b for v in rows)
    return pairs


def accounting(rows):
    """Estimate the empirical token identity and check the residual of every row."""
    scale = SCALE//10_000_000
    def parts(row):
        return {k:w*scale*row[k] for k,w in RATES.items()}
    residual = [r['price']-sum(parts(r).values()) for r in rows]
    assert max(map(abs,residual))<300
    by_arm = {}
    for arm in sorted({r["arm"] for r in rows}):
        subset=[r for r in rows if r["arm"]==arm]
        by_arm[arm]={k:sum(parts(r)[k] for r in subset) for k in RATES}
    return {"maximum_absolute_residual":max(map(abs,residual)),"components":by_arm}


def analyze(rows,results,recheck=False):
    out={}
    for source,(ntask,nround,arms) in PANELS.items():
        panel=source[:-7]
        entries=[r for r in rows if r["panel"]==panel]
        frozen=results["panels"][panel]
        groups={(r["repo"],r["round"],r["shard"]) for r in entries}
        info=out[panel]={"accounting":accounting(entries),"contrasts":{},
                         "groups":len(groups) if panel!=SCREEN else None,
                         "folders":len(groups)*len(arms) if panel!=SCREEN else len(entries)}
        assert len(entries)==ntask*nround*len(arms)
        for arm,total in frozen["arms"].items():
            sub=[r for r in entries if r["arm"]==arm]
            assert len(sub)==total["runs"]
            for k in (*RATES,"price","calls","pass","turns",*TOOLS):
                assert sum(r[k] for r in sub)==total[k]
        for tag,known in frozen["comparisons"].items():
            a,b=tag.split("->")
            pairs=paired(entries,a,b)
            metrics=compare.analyze(pairs,20_000 if recheck else 0)
            assert metrics["delta"]==known["delta"]
            assert metrics["issue_sign"]==known["issue_sign"]
            for cell,c in known["by_pass"].items():
                assert [c[k] for k in ("blocks","reference_calls","alternative_calls")]==metrics["pass_cells"][cell]
            if recheck:
                for k in compare.METRICS:
                    lhs,rhs=metrics["bootstrap"][k],known["bootstrap"][k]
                    assert lhs["undefined"]==rhs["undefined"]
                    if lhs["interval"] is None:
                        assert rhs["interval"] is None
                    else:
                        assert all(math.isclose(x,y,abs_tol=1e-9) for x,y in
                                   zip(lhs["interval"],rhs["interval"],strict=True)),(tag,k,lhs,rhs)
            diff=defaultdict(Counter)
            for r in entries:
                if r["arm"] in (a,b):
                    sign=1 if r["arm"]==b else -1
                    for k in ("price","cacheWrite","calls","pass","turns"):
                        diff[r["task"]][k]+=sign*r[k]
            da = [p[5]-p[3] for p in pairs]
            rounds=[]
            for number in range(1,nround+1):
                reduced=[x for x in entries if x["round"]==number]
                rounds.append({arm:[sum(r[k] for r in reduced if r["arm"]==arm)
                                     for k in ("calls","pass","turns","price")] for arm in (a,b)})
            info["contrasts"][tag]={
                "before":metrics["before"], "after":metrics["after"],
                "count_gate":metrics["fewer_calls_and_lower_rate_without_pass_loss"],
                "bounds":metrics["possible_joint_call_changes"],
                "slot_wins":sum(x<0 for x in da),
                "slot_wins_no_loss":sum(z<w and v>=y for *_,w,y,z,v in pairs),
                "issue_reductions":{k:sum(d[k]<0 for d in diff.values()) for k in
                                    ("price","cacheWrite","calls","turns")},
                "round_totals":rounds
            }
    return out


if __name__=="__main__":
    details=analyze(load(),json.loads((ROOT/"results.json").read_bytes()),True)
    (ROOT/"additional.json").write_text(json.dumps(details,sort_keys=True,indent=2)+"\n")
    print("Independent estimates and all planned bootstrap intervals agree.")

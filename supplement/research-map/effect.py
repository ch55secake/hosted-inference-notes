"""Task-matched description of both panels. Does not execute proposed edits."""
from collections import Counter, defaultdict
from math import comb
from random import Random

from shared import get, save

SEED = 2026122641
COUNT = 20_000
METRICS = ("ops", "reads", "bytes", "solved", "immediate", "extra", "rejected", "edits")


def divide(a, b):
    return a / b if b else None


def summarize(rows):
    d = {k:sum(v[k] for v in rows) for k in METRICS}
    d["cases"] = len(rows)
    d["per_solve"] = divide(d["ops"], d["solved"])
    return d


def stats(line):
    n, xc, xs, xb, yc, ys, yb = line
    p, q = divide(xc, xs), divide(yc, ys)
    both = p is not None and q is not None
    return (p-q if both else None, p/q-1 if both else None,
            (xc-yc)/n, xb/yb-1 if yb else None, (xs-ys)/n)


def describe(series):
    seq = sorted(w for w in series if w is not None)
    def percentile(p):
        x = p*(len(seq)-1)
        i = int(x)
        return seq[i] + (seq[min(i+1,len(seq)-1)]-seq[i])*(x-i)
    return dict(interval=[percentile(.025), percentile(.975)] if seq else None,
                undefined=len(series)-len(seq))


def bootstrap(pairs, group):
    batches = defaultdict(list)
    for x, y in pairs:
        assert x["task"] == y["task"] and x["module"] == y["module"]
        batches[x[group]].append((1, x["ops"], x["solved"], x["bytes"],
                                  y["ops"], y["solved"], y["bytes"]))
    units = [tuple(map(sum,zip(*batches[k],strict=True))) for k in sorted(batches)]
    m = len(units)
    def one(indices):
        return stats(list(map(sum,zip(*(units[j] for j in indices), strict=True))))
    actual = one(range(m))
    drops = list(zip(*(one(j for j in range(m) if j != i) for i in range(m)), strict=True))
    rng = Random(SEED)
    resampled = [one(rng.randrange(m) for _ in range(m)) for _ in range(COUNT)]
    metrics = ("per_solve", "relative", "mean_ops", "relative_bytes", "success")
    out = {}
    for i,k in enumerate(metrics):
        d = [v for v in drops[i] if v is not None]
        out[k] = {**describe([r[i] for r in resampled]), "value":actual[i],
                  "leave_one":[min(d),max(d)] if d else None}
    return out


def difference(rows, a, b):
    left = {x["task"]:x for x in rows if x["arm"] == a}
    right = {x["task"]:x for x in rows if x["arm"] == b}
    assert left.keys()==right.keys()
    matched = [(left[k],right[k]) for k in sorted(left)]
    up = sum(x["ops"] > y["ops"] for x,y in matched)
    down = sum(x["ops"] < y["ops"] for x,y in matched)
    different = up + down
    sign = min(1, 2 * sum(comb(different, j) for j in range(min(up,down)+1))/2**different)
    same = [(x,y) for x,y in matched if x["solved"] and y["solved"]]
    return {
        "up":up,"down":down,"equal":len(matched)-different,"sign_p":sign,
        "wins":[x["task"] for x,y in matched if x["solved"] > y["solved"]],
        "losses":[x["task"] for x,y in matched if x["solved"] < y["solved"]],
        "common":{a:summarize([x for x,_ in same]),b:summarize([y for _,y in same])},
        "tasks":bootstrap(matched,"task"), "modules":bootstrap(matched,"module"),
    }


def compute(data):
    result = {}
    for panel in ("transfer","repeat"):
        rows = [t for t in data["trials"] if t["panel"]==panel]
        arms = ("plain","names","paths") if panel=="transfer" else ("plain","paths")
        contrasts = [("paths","plain")]
        if panel=="transfer":
            contrasts.extend([("names","plain"),("paths","names")])
        result[panel] = {
            "totals":{a:summarize([r for r in rows if r["arm"]==a]) for a in arms},
            "contrasts":{a+"-"+b:difference(rows,a,b) for a,b in contrasts},
        }
    # Prespecified sensitivity to the earlier paper's initial eight checks.
    import score
    oracle = score.reference()
    short = []
    for t in data["trials"]:
        if t["panel"] != "repeat":
            continue
        out = data["outputs"][t["id"]]
        solved = int(out[:8] == oracle[t["task"]][:8])
        short.append({**t, "solved":solved, "immediate":int(solved and t["ops"] == 2)})
    result["eight"] = {
        "totals":{a:summarize([r for r in short if r["arm"] == a])
                  for a in ("plain","paths")},
        "contrasts":{"paths-plain":difference(short,"paths","plain")}
    }
    return result


if __name__ == "__main__":
    r = compute(get("outcomes.json"))
    save("summary.json",r)
    for panel, obj in r.items():
        print(panel,obj["totals"])
        for k,pair in obj["contrasts"].items():
            print(k,pair["tasks"]["per_solve"],pair["wins"],pair["losses"])

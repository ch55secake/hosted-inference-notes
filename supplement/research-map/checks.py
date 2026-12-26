"""Post hoc diagnostics of the first request and the two pass reversals."""
from collections import Counter
from math import inf, nextafter
import re

from shared import get
import score
import rounding


def describe():
    data, events = get("outcomes.json"), get("events.json")
    reference = score.reference()
    by_arm = {}
    diagnostics = {}
    for t in data["trials"]:
        ix, key, arm = t["id"], t["task"], t["arm"]
        log = events[ix]
        expected = reference[key]
        actual = data["outputs"][ix]
        assert actual[0]==expected[0] and len(expected)==len(actual)
        assert log[1]["cmd"][0]=="read"
        args = log[1]["cmd"][1:]
        count = sum(bool(re.fullmatch(r"\d+(?:-\d+)?", arg)) for arg in args)
        category = "text" if not count else "range" if count==len(args) else "both"
        group = t["panel"]+"-"+arm
        by_arm.setdefault(group,Counter())[category] += 1
        if key in ("tiny","b_typename"):
            diagnostics[key,arm] = actual
    tests = [(2.0**-510, 1.5*2.0**-511), (1.3*2.0**-498, 1.5*2.0**-524)]
    for j, (x,y) in enumerate(tests,18):
        target = float(reference["tiny"][j])
        actual = float(diagnostics["tiny","paths"][j])
        assert rounding.nearest(x,y,target) and not rounding.nearest(x,y,actual)
        assert nextafter(target,inf)==actual
        assert float(diagnostics["tiny","plain"][j])==target
    for arm in score.ARMS:
        assert diagnostics["b_typename",arm][9] == ("'Record'" if arm=="names" else "'None.Record'")
    assert diagnostics["b_typename","names"] == reference["b_typename"]
    return {k: [d["text"],d["both"],d["range"]] for k,d in sorted(by_arm.items())}


if __name__=="__main__":
    print(describe())


def behavior():
    """Count selected ranges and literals. Receipts do not imply intent."""
    data, events = get("outcomes.json"), get("events.json")
    seen, rows, groups = {},{},{}
    for t in data["trials"]:
        q=t["panel"],t["arm"]
        key=t["task"],t["arm"]
        log=events[t["id"]]
        assert log[0]["cmd"]==["issue"] and log[-1]["cmd"]==["submit"]
        reads=log[1:-1]
        assert reads and all(d["cmd"][0]=="read" for d in reads)
        def mode(entry):
            numeric = [bool(re.fullmatch(r"\d+(?:-\d+)?",arg)) for arg in entry["cmd"][1:]]
            return int(any(numeric)),int(not all(numeric))
        choices = [mode(e) for e in reads]
        seen[key] = data["outputs"][t["id"]]
        rows[key]=(len(reads),choices[0])
        d=groups.setdefault(q,Counter())
        d["any_search"] += int(any(b for a,b in choices))
        d["search_reads"] += sum(b for a,b in choices)
        d["first"] += reads[0]["size"]
        d["later"] += sum(r["size"] for r in reads[1:])
        d["truncated"] += sum(r["size"]>12288 for r in reads)
        d["reports"] += log[0]["size"]
        d["checks"] += len(seen[key])
    for panel in ("transfer","repeat"):
        keys = sorted(t["task"] for t in data["trials"] if t["panel"]==panel and t["arm"]=="plain")
        base = [x for k in keys for x in seen[k,"plain"]]
        for arm in ("paths","names") if panel=="transfer" else ("paths",):
            candidate = [x for k in keys for x in seen[k,arm]]
            groups[panel,arm]["different"] = sum(x!=y for x,y in zip(base,candidate,strict=True))
            groups[panel,arm]["less_after_search"] = sum(
                rows[k,arm][0]<rows[k,"plain"][0] and rows[k,"plain"][1]==(0,1) for k in keys)
    return {"-".join(key):dict(values) for key,values in sorted(groups.items())}

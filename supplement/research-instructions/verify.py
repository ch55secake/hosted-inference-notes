"""Reproduce and cross-check the interaction comparison from recorded counts."""
import argparse
from hashlib import sha256
import json
from math import isclose
from pathlib import Path

import collect
import extra
import study
from design import HERE


def check_manifests():
    for manifest in ("SHA256SUMS","frozen.sha256"):
        entries=set()
        for line in (HERE/manifest).read_text().splitlines():
            digest,name=line.split(maxsplit=1)
            assert name not in entries and (HERE/name).resolve().parent==HERE
            assert sha256((HERE/name).read_bytes()).hexdigest()==digest,name
            entries.add(name)
        if manifest=="SHA256SUMS":
            assert entries=={f.name for f in HERE.iterdir()
                             if f.is_file() and f.name!=manifest and not f.name.startswith(".")}


def close(a,b):
    if a is None or b is None:
        assert a is b,(a,b)
    else:
        assert isclose(a,b,abs_tol=5e-13,rel_tol=5e-13),(a,b)


def summary(a,b):
    for k in ("n","input","output","cacheRead","cacheWrite","tokens","price",
              "turns","compactions","requests"):
        assert a[k]==b[k],k
    assert a["solved"]==b["passes"] and a["aligned"]==b["turns_match"]
    assert a["menus"]=={str(k):n for k,n in b["menu"].items()}
    assert all(v==b["calls"].get(k,0) for k,v in a["tools"].items())
    for key in collect.CHARS:
        assert a[key]==b.get(key)
    close(a["rate"],b["rate"])


def pair(a,b):
    for x,y in zip(a,b,strict=True):
        summary(x,y)


def check_again(rows,results):
    import independent
    other=independent.output(rows)
    assert results.keys()==other.keys()
    for label,obs in results.items():
        replica=other[label]
        pair(obs["totals"],replica["totals"])
        for j,task in enumerate(obs["tasks"]):
            pair(task,replica["tasks"][j]["totals"])
            for k in independent.METRICS:
                close(obs["drop"][j][k],replica["drop"][j]["changes"][k])
        for j,round_totals in enumerate(obs["rounds"],1):
            pair(round_totals,replica["rounds"][j]["totals"])
        assert {k:rows[0]["n"] for k,rows in obs["cells"].items()}==replica["paired"]["cells"]
        l,r=obs["cells"]["11"]
        assert r["requests"]-l["requests"]==replica["paired"]["joint_difference"]
        for k in independent.METRICS:
            close(obs["changes"][k],replica["changes"][k])
            assert obs["intervals"][k]["undefined"]==replica["undefined"][k]
            for x,y in zip(obs["intervals"][k]["limits"],replica["intervals"][k],strict=True):
                close(x,y)
        close(obs["changes"]["absolute_rate"],replica["changes"]["rate_difference"])
        if obs["text"]:
            for k,name in (("visible","total_change"),("finalChars","last_change"),
                           ("interimChars","earlier_change")):
                close(obs["text"][name],replica["changes"][k])
        if "exchange" in obs:
            a,b=obs["exchange"],replica["exchange"]
            assert (a["at_least"],a["assignments"])==(b["extreme"],b["count"])
            assert all(a[k]==b[k] for k in ("undefined","fraction","ties"))
    print("Independent totals, repeated tasks, outcome cells and intervals agree.")


def verify(paper=None,replay=False):
    check_manifests()
    rows=collect.load()
    assert collect.encode(rows)==(HERE/"measurements.jsonl").read_bytes()
    assert sha256(collect.encode(rows)).hexdigest()=="6e95f55fef20f5273e6a7bc4769a1beeea71badb35372a645e11f9b7d2f7eb5b"
    results=study.summarize(rows)
    assert results==json.loads((HERE/"results.json").read_text())
    assert results["overlap"]=={"paper42":32,"paper40":188,"new":228}
    assert not results["duplicates"]
    a=results["all_records"]
    assert a["n"]==a["aligned"]==448
    assert a["compactions"]==0
    checks=extra.calculate(rows,results)
    assert checks==json.loads((HERE/"additional.json").read_text())
    assert checks["constant"]==10
    assert checks["histogram"]=={"always pass":9,"always fail":1,"variable":1}
    assert sum(r["of"] for r in rows)==448
    print("448 session summaries, 14 comparisons,",len(checks["grades"]),"distinct tasks")
    if replay:
        check_again(rows,results["contrasts"])
    if paper:
        import tables
        text=paper.read_text()
        for block in tables.blocks(results["contrasts"]):
            for row in block:
                assert text.count(row)==1,row
        import figure
        assert text.count(figure.picture(results["contrasts"]))==1
        print("Verified study tables and figure in",paper.name)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paper",type=Path)
    parser.add_argument("--independent",action="store_true")
    args=parser.parse_args()
    if not __debug__:
        parser.error("enable assertions")
    verify(args.paper,args.independent)

"""Audit paper 42 offline using only the released numeric projection."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from design import ROOT
import report
import replicate42
import tables


def files():
    for m in ("frozen.sha256","SHA256SUMS"):
        manifest=ROOT/m
        checked=set()
        for line in manifest.read_text().splitlines():
            sha, filename=line.split(maxsplit=1)
            assert Path(filename).name==filename and filename not in checked
            assert sha256((ROOT/filename).read_bytes()).hexdigest()==sha,filename
            checked.add(filename)
        if m=="SHA256SUMS":
            assert checked=={p.name for p in ROOT.iterdir() if p.is_file()
                             and not p.name.startswith(".") and p!=manifest}


def verify_profiles():
    p=json.loads((ROOT/"profiles.json").read_bytes())
    assert set(p)==set(report.LABELS)
    assert p["stock"]=={}
    deny=p["slim"]["permissions"]["deny"]
    assert len(deny)==len(set(deny))==20
    assert p["slimconcise"]=={**p["slim"],"outputStyle":"Concise"}
    assert p["noconcise"]=={**p["slim"],"env":{"CLAUDE_CODE_DISABLE_BUNDLED_SKILLS":"1"}}
    assert p["slimskills"]=={**p["noconcise"],"outputStyle":"Concise"}
    extra=["Agent","Task","Skill","ToolSearch","WebSearch","WebFetch"]
    assert p["max"]=={"permissions":{"deny":deny+extra},"outputStyle":"Concise",
                      "env":{"CLAUDE_CODE_DISABLE_AUTO_MEMORY":"1"},"includeGitInstructions":False}


def verify(paper=None,independent=False):
    files()
    verify_profiles()
    data=report.load()
    fresh=[r for r in data if r["panel"] in (report.SCREEN,report.SKILLS)
           or (r["panel"],r["arm"]) in ((report.STYLE,"noconcise"),(report.STREAM,"max"))]
    assert len(fresh)==339
    assert len({(r["panel"],r["task"],r["round"],r["arm"]) for r in data})==649
    f=Counter(tuple(r[k] for k in (*report.RATES,"turns","seconds","price","pass")) for r in data)
    assert max(f.values())==1
    results=replicate42.solve(data)
    assert results==json.loads((ROOT/"results.json").read_bytes())
    extra=report.analyze(data,results,independent)
    assert extra==json.loads((ROOT/"additional.json").read_bytes())
    if paper:
        text=paper.read_text()
        for fn in (tables.totals,tables.comparisons,tables.repos,tables.changes):
            for row in fn(results):
                assert text.count(row)==1,row
    print(len(data),"observations,",results["blocks"],"matched blocks,",len(fresh),"additional records")
    print("Verified tool and token counts, registered contrasts and exploratory bounds.")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--paper",type=Path)
    p.add_argument("--independent",action="store_true",help="repeat all bootstrap intervals a second way")
    arg=p.parse_args()
    if not __debug__:
        p.error("enable assertions")
    verify(arg.paper,arg.independent)

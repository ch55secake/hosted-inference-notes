"""Common interfaces for paper 43. No participant code is loaded here."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import random
import sys

BASE = Path(__file__).resolve().parent
SLICES = BASE.parent/"research-slices"
MAP = BASE.parent/"research-map"
sys.path[1:1] = [str(SLICES),str(MAP)]

import work
import grade

NAMES = ("commands","iterables","versions")
REPORTS = ("plain","names")
SEED = 2026122643


def read(file):
    return json.loads((BASE/file).read_bytes())


def write(file,obj):
    (BASE/file).write_text(json.dumps(obj,sort_keys=True,ensure_ascii=False,indent=2)+"\n")


def digest(file):
    return sha256(Path(file).read_bytes()).hexdigest()


def allocation(cases):
    gen = random.Random(SEED)
    starts = set()
    for name in NAMES:
        keys = sorted(k for k,v in cases.items() if v["project"]==name)
        assert keys
        starts.update(gen.sample(keys,len(keys)//2))
    rows=[]
    for block in range(1,5):
        order=sorted(cases)
        gen.shuffle(order)
        for key in order:
            plain=(key in starts)==(block in (1,4))
            ident=work.digest(f"module-list/{SEED}/{block}/{key}")[:6]
            rows.append(dict(id=ident,task=key,project=cases[key]["project"],
                             block=block,pair=1+(block-1)//2,arm=REPORTS[not plain]))
    assert len({r["id"] for r in rows})==len(rows)
    return rows


def plain(case):
    source=case["source"]
    observed=case["original"][0]
    expected=case["reference"][0]["output"]
    got=observed["output"]
    lines=source.splitlines()
    query=case["issue_text"]+"\n"+got+"\n"+expected
    report=f"Project module: {case['file']} ({len(lines)} lines), Python 3.15.\n"
    report+=case["issue_text"]+f"\nObserved: {got}\nExpected: {expected}\n"
    if observed["frames"]:
        report+="Exception frames in this module, in call order:\n"
        report+="".join(f"{n:>4} | {lines[n-1]}\n" for n in observed["frames"])
    return report,query


def ticket(row,case):
    instruction=(SLICES/"instructions.txt").read_text().replace(".frontier/jobs/", ".frontier/pack/")
    basic,_=plain(case)
    addon=case["locations"] if row["arm"]=="names" else ""
    prompt=instruction.replace("IDENT",row["id"])+"\n"+basic+addon
    return prompt


def schedule(cases):
    plan=allocation(cases)
    for row in plan:
        meta=cases[row["task"]]
        prompt=ticket(row,meta)
        row.update(prompt_bytes=len(prompt.encode()),prompt_sha256=work.digest(prompt),
                   source_sha256=work.digest(meta["source"]),
                   added_bytes=len(meta["locations"].encode()) if row["arm"]=="names" else 0)
    return plan



def cases():
    """Restore frozen prelaunch records as text, without importing the packages."""
    from zipfile import ZipFile
    result=read("basis.json")
    with ZipFile(BASE/"inputs.zip") as z:
        for key,entry in result.items():
            source=z.read(key+".py").decode("utf-8")
            assert work.digest(source)==entry["source_sha256"]
            entry["source"]=source
    return result

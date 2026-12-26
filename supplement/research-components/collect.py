"""Read and compare pinned public numeric fields. Does not execute upstream code."""
import argparse
from collections import Counter, defaultdict
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path

import design
from design import ROOT, PANELS, DJANGO

INDEX_SHA = "448b63e0e1ace918dc7066b07eb9a3fca98d1ebbe9ffc641ccb56fbe2304c98a"
TOOLS = ("Bash","Edit","Grep","Read","TaskStop","ToolSearch")
NUMBERS = ("input","cacheRead","cacheWrite","output","tokens","turns")
SCALE = 10**18


def measurements(row, hf):
    calls = json.loads(row["calls"]) if hf else row["calls"]
    assert isinstance(calls, dict) and set(calls) <= set(TOOLS)
    assert all(type(n) is int and n>=0 for n in calls.values())
    numbers = {field:row[field] for field in NUMBERS}
    assert all(type(n) is int and n>=0 for n in numbers.values())
    assert sum(numbers[k] for k in NUMBERS[:4])==numbers["tokens"]
    assert type(row["passed"]) is int and type(row["of"]) is int
    assert 0<=row["passed"]<=row["of"] and row["of"]>0
    assert row.get("overhead") in (None,0)
    cost = Decimal(str(row["cost"]))*SCALE
    assert cost.is_finite() and cost>=0 and int(cost)==cost
    assert type(row["tools"]) is int and row["tools"]>=0
    return {**numbers, **{k:calls.get(k,0) for k in TOOLS},
            "calls":sum(calls.values()), "pass":int(row["passed"]==row["of"]),
            "price":int(cost), "menu":row["tools"],
            "passed":row["passed"], "of":row["of"], "seconds":str(row["seconds"])}


def acquire():
    if not __debug__:
        raise RuntimeError("enable assertions")
    for row in (ROOT/"frozen.sha256").read_text().splitlines():
        digest,file = row.split(maxsplit=1)
        assert sha256((ROOT/file).read_bytes()).hexdigest()==digest
    design.fetch("arms.mjs")
    hub = dict(design.selected(design.fetch("runs.jsonl")))
    index = {k:design.block(k,r) for k,r in hub.items()}
    assert design.validate(index)==INDEX_SHA
    records = []
    swe = design.ids()
    for f in PANELS:
        native = dict(design.selected(design.fetch(f),f))
        assert set(native)=={k for k in hub if k[0]==f}
        names = DJANGO if f.startswith("screen") else swe
        for k in sorted(native):
            assert design.block(k,native[k])==index[k]
            obs = measurements(native[k],False)
            assert obs==measurements(hub[k],True), "numeric source mismatch"
            file,task,pair,arm=k
            repo,order,shard=index[k]
            records.append({"panel":file[:-7], "task":names.index(task),
                            "arm":arm,"round":pair,"repo":repo or "django",
                            "order":order,"shard":shard,**obs})
    return records


def encode(data):
    return "".join(json.dumps(r,sort_keys=True,separators=(",",":"))+"\n" for r in data).encode()


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fetch",required=True,type=Path,help="separate cache directory")
    cache=cli.parse_args().fetch
    assert cache.resolve()!=ROOT
    buf=encode(acquire())
    cache.mkdir(parents=True,exist_ok=True)
    file=cache/"measurements.jsonl"
    if file.exists():
        assert file.read_bytes()==buf
    else:
        with file.open("xb") as out:
            out.write(buf)
    print("Verified numeric fields",len(buf.splitlines()),sha256(buf).hexdigest())

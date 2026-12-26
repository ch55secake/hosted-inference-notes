"""Supplementary ranking times on read-only, in-memory source. No tests executed."""
from collections import defaultdict
import platform
from random import Random
from statistics import median
import sys
from time import perf_counter_ns

import common
import locator

ROUNDS = 10


def run():
    assert sys.version_info[:3]==(3,15,3)
    rng=Random(common.SEED)
    data=common.cases()
    inputs={}
    for key,meta in data.items():
        _,query=common.plain(meta)
        inputs[key]=(meta["source"],query,meta["original"][0]["frames"])
        assert locator.locate(*inputs[key])==meta["locations"]
    result=[]
    keys=sorted(inputs)
    for j in range(ROUNDS):
        rng.shuffle(keys)
        for k in keys:
            args=inputs[k]
            start=perf_counter_ns()
            label=locator.locate(*args)
            elapsed=perf_counter_ns()-start
            assert label==data[k]["locations"]
            result.append({"task":k,"round":j+1,"ns":elapsed})
    return {"measurements":result, "python":platform.python_version(),
            "os":platform.system(),"arch":platform.machine()}


def summarize(obj):
    by_case=defaultdict(dict)
    for r in obj["measurements"]:
        assert r["ns"]>0 and r["round"] not in by_case[r["task"]]
        by_case[r["task"]][r["round"]]=r["ns"]
    data=common.cases()
    assert by_case.keys()==data.keys()
    assert all(set(d)==set(range(1,ROUNDS+1)) for d in by_case.values())
    by_project=defaultdict(list)
    for k,vals in by_case.items():
        ms=median(vals.values())/1e6
        by_project[data[k]["project"]].append(ms)
        by_project["all"].append(ms)
    return {k:[min(v),median(v),max(v)] for k,v in by_project.items()}


if __name__=="__main__":
    res=run()
    common.write("timing.json",res)
    print(summarize(res))

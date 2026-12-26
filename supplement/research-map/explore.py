"""Post-design diagnostics of coordinate lists, independent of agent responses."""
from difflib import SequenceMatcher
import re

import trial
from shared import save,get,packet


def sites(key):
    """Original hunk rows. Count both adjacent anchors for insertions."""
    a, b = [trial.src(key, good).splitlines() for good in (False,True)]
    tests = []
    for op, i, j, _, _ in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        tests.append(list(range(i+1,j+1)) if j>i else [n for n in (i,i+1) if 1<=n<=len(a)])
    return tests


def info(key):
    text, versions = trial.inputs(key)
    targets = sites(key)
    out = {"targets":targets}
    for arm in ("names","paths"):
        report = versions[arm][len(versions["plain"]):]
        spans = [[int(a), int(b), int(n)] for a,b,n in
                 re.findall(r"^[^ \n]+ ([0-9]+)-([0-9]+) ([0-9]+)$", report, re.M)]
        union = set()
        for a,b,n in spans:
            assert a <= n <= b
            union.update(range(a,b+1))
        out[arm] = {"spans":spans, "lines":len(union),
                    "hit":any(set(t)<=union for t in targets),
                    "all":all(set(t)<=union for t in targets)}
    return out


if __name__ == "__main__":
    data = {k:info(k) for k in trial.NEW}
    save("coverage.json", data)
    for key in ("names","paths"):
        print(key, {m:sum(d[key][m] for d in data.values()) for m in ("lines","hit","all")})

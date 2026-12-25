# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy==2.5.5"]
# ///
"""End-to-end time-to-completed-repair curves, all 75 starts.

The receiver-only order in frontier.py does not imply an advantage over
never switching. Charge the sender too, then compare every threshold.
"""

import json
from pathlib import Path
import sys

import numpy as np

from analyse import (B, D, E, G, N, Q, R, S, SEED, V, VIEWS, ledger, load,
                     passed, price, repo)

RESTART, ORACLE = "bad_or_missing_restart", "perfect_restart"
NAMES = (R, G, Q, RESTART, B, N, S, D, ORACLE)
GRIDS = {
    "generated":(4096,8192,16384,32768,65536),
    "calls":(16,32,48,64,128),
    "model_usd":(.5,1.,1.5,2.,2.5,3.,4.,8.),
}


def measure(task, direct, points, follow):
    q, g = direct[task, Q], direct[task, G]
    first = points[task, Q, E]
    qc, gc = ledger(q), ledger(g)
    pre = ledger(q, first)
    check = points.get((task,G,V))
    zero = np.zeros(4)
    rows = {Q:(q,qc,zero), G:(g,zero,gc)}
    for name in (*VIEWS,D):
        end = follow[task,Q,E,D if name == D else G,R if name == D else name]
        rows[name] = end, pre, ledger(end)
    rows[RESTART] = (q,qc,ledger(g,check)) if not check or check["exit"] != "0" else rows[G]
    rows[ORACLE] = (q,qc,gc) if not passed(g) else rows[G]
    out = []
    for key in NAMES:
        end,strong,cheap = rows[key]
        assert end["validation_passed"] is not None and not end["has_run_error"]
        cost = price(strong,(10,.2,40))+price(cheap,(5,.2,20))
        out.append((passed(end), (strong+cheap)[2], (strong+cheap)[3], cost))
    return np.array(out)


def bootstrap(tasks, group=None):
    groups = [group(t) if group else t for t in tasks]
    unique = sorted(set(groups))
    rng = np.random.default_rng(SEED)
    weight = rng.multinomial(len(unique), np.full(len(unique),1/len(unique)), size=10000)
    each = weight[:,[unique.index(g) for g in groups]]
    return each/each.sum(axis=1)[:,None]


def band(tasks, outcome, usage, group=None):
    """Centered max-error band for differences vs each of two direct baselines."""
    weights = bootstrap(tasks,group)
    peak = np.zeros(len(weights))
    margins = {}
    # The empirical CDF changes only at the expense of a successful run.
    # Include the common zero and all-pass endpoints.
    for i,k in enumerate(GRIDS):
        x = usage[:,:,i]
        cutoffs = np.unique(np.r_[0.,x[:,:3][outcome[:,:3]]])
        solved = outcome[:,:3,None] & (x[:,:3,None] <= cutoffs)
        delta = solved[:,[0],:].astype(float) - solved[:,1:3,:]
        delta = delta.reshape(len(tasks),-1)
        center = delta.mean(axis=0)
        sims = weights @ delta
        peak = np.maximum(peak, np.max(abs(sims-center),axis=1))
        margins[k] = {
            "breakpoints":len(cutoffs),
            "max_gain_over_better_direct":int(delta.sum(axis=0).reshape(2,-1).min(axis=0).max())}
    return {"uniform_radius_pp":round(float(100*np.percentile(peak,95)),3), "curves":margins}


if __name__ == "__main__":
    source = json.loads(Path(sys.argv[1],"usage.json").read_text())
    tasks,direct,points,follow = load(source)
    stats = np.array([measure(t,direct,points,follow) for t in tasks])
    hit = stats[:,:,0].astype(bool)
    usage = stats[:,:,1:]
    ref = json.loads(Path(__file__).with_name("results.json").read_text())["policy"]
    labels = {Q:"Q",G:"G",RESTART:"G>Q-restart",ORACLE:"G>Q-perfect",D:"Q>D"}
    for i,name in enumerate(NAMES):
        old = labels.get(name,name)
        assert hit[:,i].sum() == ref["totals"][old]["passes"]
        assert round(float(usage[:,i,-1].sum()),4) == ref["rates"]["optimistic"][old]["cost"]
    tab = {k:{str(z):dict(zip(NAMES, (hit & (usage[:,:,i] <= z)).sum(axis=0).tolist()))
              for z in grid} for i,(k,grid) in enumerate(GRIDS.items())}
    tab["task_band"] = band(tasks,hit,usage)
    tab["repository_band"] = band(tasks,hit,usage,repo)
    print(tab["task_band"],tab["repository_band"])
    Path(__file__).with_suffix(".json").write_text(json.dumps(tab,indent=2)+"\n")

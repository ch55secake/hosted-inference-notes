# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy==2.5.5"]
# ///
"""Compare a clean restart and completed repairs under simultaneous resource limits.

Views are paired by issue, stage, sender and receiver for the outcome analysis.
The resource certificate is a distributional statement, NOT a same-issue match.
"""

from collections import defaultdict
import json
from pathlib import Path
import sys

import numpy as np

from analyse import (E, KINDS, MODELS, R, VIEWS, bootstrap, ci,
                     contrast, ledger, load, passed, price, repo)

FRESH = "clean_start"
ARMS = (*VIEWS, FRESH)
HIGH = (10., .2, 40.)


def assignment(left, right):
    """Pair each control success to a distinct log success using no more resources.

    A bipartite augmenting-path search gives a maximum-size matching. Checking
    each matched edge certifies the lower bound even without trusting optimality.
    """
    edges = [[j for j, x in enumerate(left) if all(a <= b for a, b in zip(x, y))]
             for y in right]
    used = {}

    def augment(i, seen):
        for j in edges[i]:
            if j in seen:
                continue
            seen.add(j)
            if j not in used or augment(used[j], seen):
                used[j] = i
                return True
        return False

    for i in range(len(right)):
        augment(i, set())
    assert len(set(used.values())) == len(used)
    for j, i in used.items():
        assert all(x <= y for x, y in zip(left[j], right[i]))
    return len(used)


def matched_ids(keys, direct, follow):
    for t, a, k, b in keys:
        yield t, a, k, b, {**{v:follow[t, a, k, b, v] for v in VIEWS}, FRESH:direct[t, b]}


def complete(r):
    return (r["calls"] and not r["has_run_error"] and r["validation_passed"] is not None
            and sum(i for i, _ in r["calls"]) == r["prompt_tokens"]
            and sum(o for _, o in r["calls"]) == r["completion_tokens"])


def resources(r):
    i, h, o, n = ledger(r).astype(int).tolist()
    # Integer units of $0.20 per million tokens avoid floating point ties.
    hot = 25*(i-h) + h + 100*o
    cold = 20*i + 100*o
    miss = 20*hot + 24*h
    return {"calls":n, "generated":o, "input":i, "eligible":h,
            "hot":hot, "cold":cold, "miss":miss,
            "first":next(x for x, _ in r["calls"] if x >= 1024)}


def audit_bounds(pairs):
    """Check every joint generated-token/call cap at the control's breakpoints."""
    options = {
        "decode":("generated", "calls"),
        "decode_and_input":("generated", "calls", "input"),
        "decode_and_tariffs":("generated", "calls", "hot", "cold", "miss"),
    }
    solved = {v:[resources(row[v]) for *_, row in pairs if passed(row[v])] for v in ARMS}
    out = {"counts": {v:len(cs) for v, cs in solved.items()}}
    for mode, fields in options.items():
        vectors = {v:[tuple(r[k] for k in fields) for r in rows] for v, rows in solved.items()}
        out[mode] = {v:len(c)-assignment(vectors[R], c) for v, c in vectors.items() if v != R}
        if mode != "decode":
            continue
        for v in ARMS[1:]:
            # Direct check independent of assignment: any violation occurs at
            # the corner made by two control successes (possibly the same one).
            if out[mode][v]:
                continue
            for gen in {x for x, _ in vectors[v]}:
                raw_calls = sorted(n for x, n in vectors[R] if x <= gen)
                alt_calls = sorted(n for x, n in vectors[v] if x <= gen)
                assert len(raw_calls) >= len(alt_calls)
                assert all(x <= y for x,y in zip(raw_calls, alt_calls))
    return out


def result(pairs):
    return {
        v:{"passes":sum(passed(rs[v]) for *_, rs in pairs),
           "errors":sum(rs[v]["has_run_error"] for *_, rs in pairs),
           "against_fresh":contrast([(t, passed(rs[v]), passed(rs[FRESH])) for t, *_, rs in pairs])}
        for v in VIEWS}


def summarize(pairs, direct, points):
    matched = [p for p in pairs if all(complete(r) for r in p[-1].values())]
    by_pair = defaultdict(list)
    for p in matched:
        by_pair[f"{p[1]}>{p[3]}"].append(p)
    prefix = sum((ledger(direct[t,a], points[t,a,k]) for t,a,k,b,_ in matched),
                 start=np.zeros(4))
    out = {"n":len(pairs), "ledger_n":len(matched), "tasks":len({p[0] for p in matched}),
           "each_sender_prefix_billed":round(float(price(prefix, HIGH)), 4),
           "bounds":{k:audit_bounds(g) for k,g in by_pair.items()}}
    good = {v: [resources(rs[v]) for *_,rs in matched] for v in ARMS}
    def clipped(row, use):
        return passed(row) * int(use["generated"] <= 8192 and use["calls"] <= 32)

    for v in ARMS:
        full, limits = [], []
        delta = defaultdict(lambda: np.zeros(3))
        both = []
        for idx,(t, a, k, b, rows) in enumerate(matched):
            full.append((t, passed(rows[R]), passed(rows[v])))
            x, y = good[R][idx], good[v][idx]
            limits.append((t, clipped(rows[R], x), clipped(rows[v], y)))
            delta[t] += [x["hot"]-y["hot"], x["generated"]-y["generated"], 1]
            if passed(rows[R]) and passed(rows[v]):
                both.append((t, int(x["generated"] <= y["generated"] and x["calls"] <= y["calls"]),
                             int(y["generated"] <= x["generated"] and y["calls"] <= x["calls"])))
        intervals = {}
        for group in (None,repo):
            bill, generated, n = bootstrap(delta, group).T
            intervals["repository" if group else "task"] = {
                "mean_usd_difference":ci(bill/5e6/n), "mean_generated_difference":ci(generated/n)}
        aggregate = {k:sum(r[k] for r in good[v]) for k in good[v][0]}
        out[v] = {
            "first_ge_1024":aggregate["first"], "all_input":aggregate["input"],
            "eligible":aggregate["eligible"], "output":aggregate["generated"],
            "calls":aggregate["calls"], "model_usd":round(aggregate["hot"]/5e6,4),
            "uncached_usd":round(aggregate["cold"]/5e6,4),
            "raw_vs_arm":contrast(full), "raw_vs_arm_8192_and_32":contrast(limits),
            "both_pass_same_issue":dict(n=len(both), raw_no_more=sum(r for _,r,_ in both),
                                       other_no_more=sum(s for _,_,s in both)),
            "raw_minus_arm_intervals":intervals}
    return out


def main():
    rows = json.loads(Path(sys.argv[1], "usage.json").read_text())
    tasks, direct, pts, follow = load(rows)
    common = [(t,k) for t in tasks for k in KINDS if all((t,m,k) in pts for m in MODELS)]
    edit = [(t,k) for t,k in common if k == E]
    failed = [(t,k) for t,k in common if not any(pts[t,m,k]["passed"] for m in MODELS)]
    assert (len(common), len(edit), len(failed)) == (133,70,76)
    out = {}
    for name,group in (("aligned",common), ("first_edit",edit), ("unresolved",failed),
                       ("unresolved_first_edit", [(t,k) for t,k in failed if k == E])):
        for label in ("down", "up", "same"):
            keys = [(t,a,k,b) for t,k in group for i,a in enumerate(MODELS)
                    for j,b in enumerate(MODELS)
                    if ("down" if i<j else "up" if i>j else "same") == label]
            runs = list(matched_ids(keys, direct, follow))
            out[f"{name}_{label}"] = result(runs)
            if label == "down":
                out[f"{name}_costs"] = summarize(runs, direct, pts)
    assert out["first_edit_costs"]["ledger_n"] == 210
    assert out["first_edit_costs"][R]["raw_vs_arm"]["left"] == 99
    assert out["unresolved_costs"]["ledger_n"] == 227
    for key in ("first_edit", "aligned", "unresolved", "unresolved_first_edit"):
        d = out[f"{key}_costs"]
        print(key, d["ledger_n"], {v:(d[v]["raw_vs_arm"]["right"],
                                      d[v]["raw_vs_arm_8192_and_32"]["right"]) for v in ARMS})
        print({k:x["decode"] for k,x in d["bounds"].items()})
    Path(__file__).with_suffix(".json").write_text(json.dumps(out, sort_keys=True, indent=2)+"\n")


if __name__ == "__main__":
    main()

# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy==2.5.5"]
# ///
"""Paired, task-clustered continuation results and complete-policy sensitivity."""

from collections import defaultdict
import json
from pathlib import Path
import sys

import numpy as np

Q, G, D = MODELS = ("qwen", "gemma", "devstral")
R, B, N, S = VIEWS = ("raw_trace", "repo_only", "summary_notes", "structured_notes")
E, V, F = KINDS = ("first_meaningful_modification", "post_first_validation_result", "post_failed_repair_edit")
SEED = 261225


def repo(task):
    return task.rsplit("-", 1)[0]


def load(rows):
    direct, checkpoints, follow = {}, {}, {}
    for row in rows:
        if row["attempt"] != "initial":
            continue
        key = row["instance_id"], row["predecessor"]
        direct[key] = row
        for point, data in row["cuts"].items():
            checkpoints[(*key, data["kind"])] = {**data, "id": point}
    for row in rows:
        if row["attempt"] != "r01":
            continue
        key = row["instance_id"], row["predecessor"]
        point = row["checkpoint_id"]
        kind = direct[key]["cuts"][point]["kind"]
        assert checkpoints[(*key, kind)]["id"] == point
        follow[(*key, kind, row["successor"], row["view"])] = row
    tasks = sorted({key[0] for key in direct})
    assert (len(tasks), len(direct), len(checkpoints), len(follow)) == (75, 225, 510, 6120)
    for held in set(map(repo, tasks)):
        train = [sum(passed(direct[t, m]) for t in tasks if repo(t) != held) for m in MODELS]
        assert train[0] > train[1] > train[2]
    return tasks, direct, checkpoints, follow


def passed(row):
    return int(row["validation_passed"] is True)


def ci(vals):
    return np.percentile(vals, (2.5, 97.5)).round(3).tolist()


def bootstrap(task_values, group=None, repetitions=10000):
    """All copy counts and contrasts for a task travel together."""
    groups = defaultdict(list)
    for task, vals in sorted(task_values.items()):
        groups[group(task) if group else task].append(vals)
    stats = np.array([np.sum(g, axis=0) for g in groups.values()])
    rng = np.random.default_rng(SEED)
    counts = rng.multinomial(len(stats), np.full(len(stats), 1/len(stats)), size=repetitions)
    return counts @ stats


def contrast(pairs):
    # tuple(task, a, b): difference in outcomes, in percentage points.
    grouped = defaultdict(lambda: np.zeros(2))
    for t, a, b in pairs:
        grouped[t] += [a-b, 1]
    def interval(group):
        change, n = bootstrap(grouped, group).T
        return ci(100 * change / n)
    return dict(n=len(pairs), tasks=len(grouped), left=sum(x for _, x, _ in pairs),
                right=sum(y for _, _, y in pairs), wins=sum(x > y for _, x, y in pairs),
                losses=sum(x < y for _, x, y in pairs),
                change_pp=round(100 * sum(x-y for _, x, y in pairs)/len(pairs), 3),
                task_ci=interval(None), repo_ci=interval(repo))


def directions(tasks, points, follow):
    triples = [(t, k) for t in tasks for k in KINDS if all((t, m, k) in points for m in MODELS)]
    out = {}
    for title, subset in {
        "matched": triples,
        "matched_edit": [(t, k) for t, k in triples if k == E],
        "matched_validation": [(t, k) for t, k in triples if k == V],
        "all_three_unresolved": [(t, k) for t, k in triples if not any(points[t, m, k]["passed"] for m in MODELS)],
    }.items():
        counts = {}
        for a in MODELS:
            for b in MODELS:
                counts[f"{a}>{b}"] = {v: sum(passed(follow[t, a, k, b, v]) for t, k in subset)
                                      for v in VIEWS}
        stats = {"cells": counts, "points": len(subset)}
        for alt in B, N, S:
            down, up, same, diff, cycle = [], [], [], [], []
            for task, kind in subset:
                delta = {}
                for i, a in enumerate(MODELS):
                    for j, b in enumerate(MODELS):
                        key = task, a, kind, b
                        x, y = (passed(follow[(*key, v)]) for v in (R, alt))
                        (down if i < j else up if i > j else same).append((task, x, y))
                        delta[a, b] = x-y
                # Subtract one direction's benefit from the other. The second
                # contrast also balances the frequencies of every sender and
                # receiver. It tests a narrower non-additive interaction.
                for a, b in ((Q, G), (G, D), (Q, D)):
                    diff.append((task, delta[a, b], delta[b, a]))
                for a, b in ((Q, G), (G, D), (D, Q)):
                    cycle.append((task, delta[a, b], delta[b, a]))
            stats[alt] = {name: contrast(pairs) for name, pairs in [
                ("down", down), ("up", up), ("same", same), ("direction_difference", diff),
                ("sender_receiver_balanced_cycle", cycle)]}
        out[title] = stats
    # Sensitivity to validation-report discrepancies and execution failures.
    primary = [(t, a, k, b) for t, k in triples for i, a in enumerate(MODELS) for b in MODELS[i+1:]]
    for name, rule in (
        ("complete_validation_pairs", lambda r: r["validation_passed"] is not None),
        ("unambiguous_pairs", lambda r: r["official"] is not None and r["official"] == r["validation_passed"]),
    ):
        pairs = []
        for key in primary:
            a, b = (follow[(*key, v)] for v in (R, B))
            if rule(a) and rule(b):
                pairs.append((key[0], passed(a), passed(b)))
        out[name] = contrast(pairs)
    return out


def timing(points, follow):
    categories = defaultdict(list)
    for (t, m, k), late in points.items():
        if k != V:
            continue
        early = points[t, m, E]
        stable = late["equal_git"]
        minimal = stable and late["step"] == early["step"]+3 and late["at"] == early["at"]+1
        if stable:
            assert late["passed"] == early["passed"]
        for b in MODELS:
            down = MODELS.index(m) < MODELS.index(b)
            groups = ["all"]
            if stable:
                groups.append("same_git")
            if minimal:
                groups.append("one_extra_call")
            for g in groups:
                categories[g].append((t, m, b))
                if down:
                    categories[g+"_down"].append((t, m, b))
    out = {}
    for category, keys in categories.items():
        pairs = {}
        for v in VIEWS:
            pairs[v] = [(t, passed(follow[t, m, V, b, v]), passed(follow[t, m, E, b, v]))
                        for t, m, b in keys]
        out[category] = {v: contrast(r) for v, r in pairs.items()}
        out[category]["raw_minus_repeat"] = contrast(
            [(t, a-b, c-d) for (t, a, b), (_, c, d) in zip(pairs[R], pairs[B])])
    return out


def ledger(row, cut=None):
    """Input, optimistic eligible reads, output and call count. Reads never cross a switch."""
    calls = row["calls"][:cut["at"] if cut else None]
    folds = row["folds"][:cut["folds"] if cut else None]
    assert calls
    # A shorter prompt breaks the chain. We never credit the new generation.
    hit = sum(i for (i, _), (j, _) in zip(calls, calls[1:]) if j >= i >= 1024)
    total = sum(i for i, _ in calls+folds)
    output = sum(o for _, o in calls+folds)
    if cut is None:
        assert sum(i for i, _ in calls) == row["prompt_tokens"]
        assert sum(o for _, o in calls) == row["completion_tokens"]
    return np.array((total, hit, output, len(calls+folds)), dtype=float)


def price(counts, rates, miss=0):
    prompt, read, output, _ = counts.T
    w, h, g = rates
    return (w*prompt - (1-miss)*(w-h)*read + g*output) / 1e6


def policy(tasks, direct, points, follow):
    # Focus on the all-starts pair with a known ledger in every direct run
    # and each of the four successor views. Report the other cells separately.
    table = defaultdict(list)
    policies = ["Q", "G", "Q>Q", "Q>D", "G>Q-restart", "G>Q-perfect", *VIEWS]
    for t in tasks:
        q, g = direct[t, Q], direct[t, G]
        pref = points[t, Q, E]
        early = ledger(q, pref)
        empty = np.zeros(4)
        fired = points.get((t, G, V))
        for arm in policies:
            starts = 1
            prefix_time = 0
            tests = 1
            if arm in ("Q", "G"):
                strong, cheap, end = (ledger(q), empty, q) if arm == "Q" else (empty, ledger(g), g)
            elif arm.startswith("G>Q"):
                oracle = arm.endswith("perfect")
                retry = not passed(g) if oracle else not fired or fired["exit"] != "0"
                if retry:
                    cut = None if oracle else fired
                    strong, cheap, end = ledger(q), ledger(g, cut), q
                    tests = 2 if oracle else 1
                    prefix_time = g["agent_seconds"] if cut is None else cut["seconds"]
                    if oracle:
                        prefix_time += g["validation_seconds"]
                    starts = 2
                else:
                    strong, cheap, end = empty, ledger(g), g
            else:
                who = {"Q>Q": Q, "Q>D": D}.get(arm, G)
                end = follow[t, Q, E, who, R if arm not in VIEWS else arm]
                starts = 2
                prefix_time = pref["seconds"]
                if who == Q:
                    strong, cheap = early + ledger(end), empty
                else:
                    strong, cheap = early, ledger(end)
            assert end["validation_seconds"] is not None and not end["has_run_error"]
            if arm != B:
                assert end["official"] == end["validation_passed"]
            table[arm].append((strong, cheap, passed(end), prefix_time + end["agent_seconds"] +
                               end["validation_seconds"], starts-1, tests))

    totals = {}
    scenario = {}
    # These are price *shapes*, never reconstructed bills for local models.
    for name, first, second, miss, test, setup in (
        ("optimistic", (10, .2, 40), (5, .2, 20), 0, 0, 0),
        ("5pct_misses", (10, .2, 40), (5, .2, 20), .05, 0, 0),
        ("uncached", (8, 0, 40), (4, 0, 20), 1, 0, 0),
        ("equal_rates", (10, .2, 40), (10, .2, 40), 0, 0, 0),
        ("paid", (10, .2, 40), (5, .2, 20), 0, .25, .05),
    ):
        costs = {}
        scores = {}
        summary = {}
        for arm, data in table.items():
            strong, cheap, outcome, elapsed, switches, tests = map(np.array, zip(*data))
            bill = price(strong, first, miss) + price(cheap, second, miss) + tests*test + switches*setup
            costs[arm], scores[arm] = bill, outcome
            summary[arm] = {"cost":round(float(sum(bill)), 4),
                            "per_pass":round(float(sum(bill)/sum(outcome)), 4)}
            if name == "optimistic":
                totals[arm] = dict(passes=int(sum(outcome)), tests=int(sum(tests)), switches=int(sum(switches)),
                                   expensive_counts=strong.sum(axis=0).astype(int).tolist(),
                                   receiver_counts=cheap.sum(axis=0).astype(int).tolist(),
                                   local_total_s=round(float(sum(elapsed)), 1),
                                   local_median_s=round(float(np.median(elapsed)), 1),
                                   local_p95_s=round(float(np.percentile(elapsed, 95)), 1))
        x, y, z = (sum(costs[k]) for k in ("G", "Q", R))
        lo, hi, mixed = (sum(scores[k]) for k in ("G", "Q", R))
        p = (mixed-lo)/(hi-lo)
        alternative = x + p*(y-x)
        assert x < z < y
        share = (z-x)/(y-x)
        # For uncertainty at equal expected cost resample entire tasks and
        # recompute the interpolation. Do not extrapolate outside the hull.
        grouped = {t:[costs[k][i] for k in ("G", "Q", R)] + [int(scores[k][i]) for k in ("G", "Q", R)] + [1]
                   for i, t in enumerate(tasks)}
        intervals = {}
        for group in (None, repo):
            l, h, m, a, b, c, n = bootstrap(grouped, group).T
            feasible = (h > l) & (m >= l) & (m <= h)
            prem = 100*(c-a-(m-l)/(h-l)*(b-a))/n
            intervals["repository" if group else "task"] = {
                "retained":int(feasible.sum()), "gap_pp_ci":ci(prem[feasible])}
        summary["whole_task_mix"] = {
            "fraction_Q_at_equal_passes":float(p),
            "expected_cost_at_equal_passes":round(float(alternative), 4),
            "saving_pct":round(float(100*(1-z/alternative)), 3),
            "markup_budget_per_transfer":round(float((alternative-z)/len(tasks)), 4),
            "fraction_Q_at_equal_spend":round(float(share), 5),
            "expected_passes_at_equal_spend":round(float(lo + share*(hi-lo)), 3),
            "gap_at_equal_spend_pp":round(float(100*(mixed-lo-share*(hi-lo))/len(tasks)), 3),
            "bootstrap":intervals}
        scenario[name] = summary
    paired = {}
    for arm, data in table.items():
        paired[arm] = contrast([(t, r[2], other[2]) for t, r, other in zip(tasks, table[R], data)])
    # Cheap-first diagnostic sensitivity to detection of its actual failures.
    # FPR charges extra requests and can discard good work. Assume independent
    # detection within each true stratum, not an available verifier.
    counter = scenario["optimistic"]
    extra = counter["G>Q-perfect"]["cost"]-counter["G"]["cost"]
    gains = totals["G>Q-perfect"]["passes"]-totals["G"]["passes"]
    losses = totals["G>Q-perfect"]["passes"]-totals["Q"]["passes"]
    retry_limits = []
    for fpr in (0, .1, .2):
        needed = (totals[R]["passes"]-totals["G"]["passes"]+fpr*losses)/gains
        spend = counter["G"]["cost"] + needed*extra + fpr*(counter["Q"]["cost"]-extra)
        retry_limits.append(dict(false_alarm=fpr, needed_recall=round(needed, 4), cost=round(spend, 4),
                                 spare_per_task=round((counter[R]["cost"]-spend)/75, 4)))
    return {"totals": totals, "raw_vs":paired, "rates":scenario, "retry_thresholds":retry_limits}


def main():
    data = json.loads(Path(sys.argv[1], "usage.json").read_text())
    tasks, direct, points, follow = load(data)
    first = {t for t in tasks if points[t, Q, E]["passed"]}
    finished = {t for t in tasks if passed(follow[t, Q, E, G, R])}
    raw = [r for r in data if r["calls"]]
    detail = {
        "all":len(data), "usage":len(raw),
        "count_mismatch":sum(sum(i for i, _ in r["calls"]) != r["prompt_tokens"] or
                             sum(o for _, o in r["calls"]) != r["completion_tokens"] for r in raw),
        "errors":sum(r["has_run_error"] for r in follow.values()),
        "label_discrepancies":sum(r["official"] is not None and r["official"] != r["validation_passed"]
                                  for r in follow.values()),
        "direct":{m:sum(passed(direct[t,m]) for t in tasks) for m in MODELS},
        "prepassed":len(first), "held":len(first & finished), "new":len(finished-first),
        "neither_alone":sum(not passed(direct[t,Q]) and not passed(direct[t,G]) for t in finished),
        "unresolved_edit":{v:contrast([(t,passed(follow[t,Q,E,G,R]),passed(follow[t,Q,E,G,v]))
                                     for t in tasks if t not in first]) for v in (B,N,S)},
    }
    results = dict(audit=detail, direction=directions(tasks,points,follow),
                   wait=timing(points,follow), policy=policy(tasks,direct,points,follow))
    dest = Path(__file__).with_name("results.json")
    dest.write_text(json.dumps(results, indent=2, sort_keys=True)+"\n")
    print(json.dumps(detail, indent=2))
    print(results["policy"]["rates"]["optimistic"])
    print(results["wait"]["one_extra_call"]["raw_minus_repeat"])


if __name__ == "__main__":
    main()

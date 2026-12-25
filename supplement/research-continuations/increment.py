"""Price a hypothetical marginal packet, using the private size-only paper 03 trace.

This does not extract, transform, or reconstruct reasoning. Only lengths and
times enter this model. All outputs are aggregates.
"""

import json
from math import floor
from pathlib import Path
from statistics import median
import sys

READ, WRITE, OUT = .20, 5., 20.   # USD per million, Opus 5.6


def replay(g, budget):
    # Same conventions as paper 03. A refresh repeats the last input only.
    calls = len(g)
    pings, cold = [0], [True]
    for prev, cur in zip(g, g[1:]):
        gap = max(0, prev["ms"]/1000 + cur["gap"])
        n = min(floor(gap/270), budget)
        pings.append(n)
        cold.append(gap - 270*n >= 300)
    candidates = [j for j in range(1, calls) if g[j]["new"] and cold[j]]
    if not candidates:
        return None
    k = candidates[0]
    # Exposure of one additional input token first introduced on call j:
    # one write, later reads/rewrites, intervening pings, all tail pings.
    def carry(j):
        if j >= calls:
            return 0.
        return (WRITE + READ*budget + sum((WRITE if cold[u] else READ) + READ*pings[u]
                                           for u in range(j+1, calls)))
    proxy = sum(x["reason"] for x in g[:k])
    last_start = max(j for j in range(k) if g[j]["new"])
    recent = sum(v["reason"] for v in g[last_start:k])
    total = carry(k)*proxy
    # At a later *cold* user turn, first drop the inherited packet; prior
    # refreshes are already sunk. On a hot turn also lose the cached suffix.
    free_cut = candidates[1] if len(candidates) > 1 else calls
    next_turn = next((j for j in range(k+1, calls) if g[j]["new"]), calls)
    hot_cost = 0
    if proxy and next_turn < calls and not cold[next_turn]:
        first = next(x["s"] for x in g[:k] if x["reason"])
        # s is the reference history before adding this hypothetical packet.
        # carry(next_turn) assumes a write, but an undisturbed hot packet would
        # have been a read. Correct that and charge for rewriting the suffix.
        rewritten = g[next_turn-1]["s"] - first
        hot_cost = (WRITE-READ)*(rewritten+proxy)
    return {
        "proxy":proxy, "recent":recent, "turns":calls-k, "output":sum(x["o"] for x in g[k:]),
        "all":total, "initial_write":WRITE*proxy, "last_turn":carry(k)*recent,
        "until_cold":total-carry(free_cut)*proxy,
        "until_next_turn":total-carry(next_turn)*proxy+hot_cost,
        "another_cold":int(free_cut < calls),
        "hot_drop":int(next_turn < calls and not cold[next_turn]),
        "break_even_output_only":total/OUT,
        "break_even_output_returned":total/(OUT+carry(k+1)),
    }


def summarize(groups, budget):
    all_cuts = [c for g in groups if (c := replay(g, budget)) is not None]
    values = [c for c in all_cuts if c["proxy"]]
    def total(key):
        return sum(c[key] for c in values)
    return {
        "segments":len(groups), "cold_new":len(all_cuts), "positive_proxy":len(values),
        "previous_turn_positive":sum(c["recent"] > 0 for c in values),
        "prior_tokens":total("proxy"), "median_prior":median(c["proxy"] for c in values),
        "later_cold":total("another_cold"), "hot_next_turn":total("hot_drop"),
        "subsequent_output":total("output"),
        "cost":{k:round(total(k)/1e6, 6) for k in
                ("all", "initial_write", "last_turn", "until_cold", "until_next_turn")},
        "first_output_equiv":{k:round(total(k), 2) for k in
                              ("break_even_output_only", "break_even_output_returned")},
        "median_equiv":round(median(c["break_even_output_returned"] for c in values), 2),
        "largest_cost_fraction":round(max(c["all"] for c in values)/total("all"), 4),
    }


if __name__ == "__main__":
    groups = [g for _,g,_ in json.loads(Path(sys.argv[1]).read_text())]
    assert len(groups) == 309 and sum(map(len, groups)) == 20121
    late = [g for g in groups if g[0]["day"] >= 8]
    assert len(late) == 107
    results = {f"{label}-{b}":summarize(sample, b) for label, sample in
               (("all", groups), ("holdout", late)) for b in (0, 3)}
    assert results["holdout-3"]["cold_new"] == 21
    print(json.dumps(results["holdout-3"], indent=2))
    Path(__file__).with_name("increment.json").write_text(json.dumps(results, indent=2)+"\n")

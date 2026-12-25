# /// script
# requires-python = ">=3.11"
# dependencies = ["tiktoken==0.14.0"]
# ///
"""Equal-exposure prompt experiment. uv run --no-project study.py [READ_ONLY_CACHE]"""
import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import combinations
import json
from math import sqrt
from pathlib import Path
import random
from statistics import median
import sys

sys.dont_write_bytecode = True
from corpus import Index, PIN, implementation, load, locations

HERE = Path(__file__).resolve().parent
CAPS = (4, 8, 16, 32, 64)
REPEAT = ("AB", "CD", "BA", "DC", "AB", "CD")
COVER = ("AB", "CD", "CA", "DB", "AD", "BC")


@dataclass(frozen=True)
class View:
    blocks: tuple
    n: int
    slim: bool = False


def balanced(idx, ranked, cap):
    """A file is either whole or represented by a disjoint set of ranked passages.

    Greedily admit material in the earlier mixed order. Rebalance after each
    admission. No rejected block can displace a previously admitted one.
    """
    half = cap//2
    bundles, weights = {}, {}
    bins = [[], [], [], []]
    for path, i, j in idx.mixed(ranked, cap):
        if sum(weights.values()) > 2*cap-8:
            break
        # Remove stride overlap at the right, even if the neighbour is unselected.
        if j != len(idx.src[path]):
            j = i+40
        block = path, i, j
        n = idx.cost(block, fixed=True)
        old = weights.get(path, 0)
        if old+n > half or sum(weights.values())+n > 2*cap:
            continue
        trial = dict(weights)
        trial[path] = old+n
        groups, totals = [[], [], [], []], [0]*4
        for p in sorted(trial, key=trial.get, reverse=True):
            g = totals.index(min(totals))
            if totals[g]+trial[p] > half:
                break
            groups[g].append(p)
            totals[g] += trial[p]
        else:
            weights, bins = trial, groups
            bundles.setdefault(path, []).append(block)
    assert all(bins)
    assert sorted(p for group in bins for p in group) == sorted(bundles)
    for files in bundles.values():
        seq = sorted(files)
        assert all(b[2] <= c[1] for b, c in zip(seq, seq[1:]))
    return bins, bundles, weights


def lex_split(order, weights, cap):
    """Prefer earliest files, subject to BOTH sides fitting. Suffix subset sums."""
    total = sum(weights.values())
    sums = [1]  # bit s iff a subset has size s
    for p in reversed(order):
        sums.append(sums[-1] | sums[-1] << weights[p])
    pick, used = [], 0
    for i, p in enumerate(order):
        candidate = used + weights[p]
        if candidate > cap:
            continue
        lo = max(0, total-cap-candidate)
        hi = cap-candidate
        if (sums[-2-i] >> lo) & ((1 << (hi-lo+1)) - 1):
            pick.append(p)
            used = candidate
    assert total-cap <= used <= cap
    chosen = set(pick)
    return pick, [p for p in order if p not in chosen]


def cluster(bins, order, weights):
    """Front-load stronger four-bin baselines while keeping the original pool.

    Repack two bins at a time. Prefer high priority files in the earlier bin;
    the heavier old load is a feasible cap, so balance cannot get worse.
    """
    priority = {p: i for i, p in enumerate(order)}
    bins = sorted(bins, key=lambda v: min(priority[p] for p in v))
    def load(g):
        return sum(weights[p] for p in g)
    for _ in range(3):
        for i, j in combinations(range(4), 2):
            group = sorted(bins[i]+bins[j], key=priority.get)
            portion = {p: weights[p] for p in group}
            bins[i], bins[j] = lex_split(group, portion, max(load(bins[i]), load(bins[j])))
    assert all(bins)
    return bins


def plan(idx, rank, cap):
    bins, bundles, weights = balanced(idx, rank, cap)
    files = list(bundles)
    strength = {p: 1/sqrt(i+1) for i, p in enumerate(files)}
    graph = idx.graph

    def edge(a, b, linked=True):
        return sum(strength[p]*strength[q]*(1 + (graph[p].get(q, 0) if linked else 0))
                   for p in bins[a] for q in bins[b])

    # Pick the first matching using file relevance and cheap source dependencies.
    # Then order the two remaining matchings so the strongest bridge is third.
    matchings = [((0, 1), (2, 3)), ((0, 2), (1, 3)), ((0, 3), (1, 2))]
    first = max(matchings, key=lambda m: sum(edge(*t) for t in m))
    left, right = sorted(first, key=lambda t: -sum(strength[p] for i in t for p in bins[i]))
    a, c = max(((x, y) for x in left for y in right), key=lambda t: edge(*t))
    b, d = sum(left)-a, sum(right)-c
    groups = dict(zip("ABCD", [bins[i] for i in (a, b, c, d)]))

    def view(paths):
        blocks = tuple(b for p in paths for b in bundles[p])
        return View(blocks, sum(weights[p] for p in paths))

    def pair(key):
        return view(groups[key[0]] + groups[key[1]])

    repeat = [pair(k) for k in REPEAT]
    cover = [pair(k) for k in COVER]
    union = view(files)
    for seq, labels in ((repeat, REPEAT), (cover, COVER)):
        assert Counter(b for v in seq for b in v.blocks) == Counter({b: 3 for b in union.blocks})
        assert Counter(k[0] for k in labels) == {"A": 2, "B": 1, "C": 2, "D": 1}
        assert sum(v.n for v in seq) == 3*union.n

    # Three independent bipartitions of exactly the same material. Repack
    # individual file bundles rather than being locked to the original bins.
    # Order 2 boosts neighbours of the three leading files, 3 favours runtime.
    anchors = files[:3]
    connected = sorted(files, key=lambda p: -strength[p]*(1+sum(
        strength[q]*graph[q].get(p, 0) for q in anchors)))
    runtime = sorted(files, key=lambda p: not implementation(p))
    repacks = []
    for order in (files, connected, runtime):
        split = [view(side) for side in lex_split(order, weights, cap) if side]
        assert Counter(b for v in split for b in v.blocks) == Counter(union.blocks)
        # If the first view fits the pool, a second would be empty. In the
        # six-call exposure control, use a nonempty two-way split regardless.
        repacks.append(split)
    flexible = [v for split in repacks for v in (split if len(split) == 2 else cover[:2])]
    assert len(flexible) == 6 and sum(v.n for v in flexible) == 3*union.n

    # A bridge can recycle the most promising material rather than a whole
    # pair of buckets. Also try one continuation that crosses the first cut.
    def fill(order, remaining=cap):
        picked = []
        for p in order:
            if weights[p] <= remaining:
                picked.append(p)
                remaining -= weights[p]
        return view(picked)

    ab = set(groups["A"] + groups["B"])
    def boundary_weight(p):
        return sum(strength[q]*(1+graph[p].get(q, 0))
                   for q in files if (p in ab) != (q in ab)) * strength[p]
    bridge = fill(sorted(files, key=lambda p: -boundary_weight(p)))
    rank_pair, dep_pair, run_pair = repacks
    rank_matching = max(matchings, key=lambda m: sum(edge(*t, linked=False) for t in m))
    menu = {
        "repeat6": repeat, "cover6": cover, "dep2": cover[:2],
        "other2a": cover[2:4], "other2b": cover[4:], "heavy1": cover[:1],
        "rank_match2": [view(bins[x] + bins[y]) for x, y in rank_matching],
        "best_edge3": cover[:3], "two_matches4": cover[:4], "cut_bridge3": cover[:2]+[bridge],
        "fixed_rank1": [fill(files)], "fixed_rank2": rank_pair, "fixed_dep2": dep_pair,
        "fixed_impl1": [fill(runtime)], "fixed_impl2": run_pair, "flex6": flexible, "fixed_union": [union],
    }
    # Duplicate useful material at the expense of unique reach, never at
    # extra cost over sending this entire pool once. Also try relaxing the
    # sum budget to two capped prompts. Drop empty/duplicate requests.
    head = menu["fixed_impl1"][0]
    for label, limit in (("dual_budget", union.n-head.n), ("dual_full", cap)):
        second = fill(files, min(limit, cap))
        menu[label] = [head]
        if second.blocks and set(second.blocks) != set(head.blocks):
            menu[label].append(second)
    assert sum(v.n for v in menu["dual_budget"]) <= union.n
    # Does the cheap two-view alternative itself depend on co-visibility?
    # Deletion keeps its novel material fixed. Refill prioritises novel material
    # instead. A smaller bridge keeps the new files plus up to W/4 in repeats.
    held = {b[0] for b in head.blocks}
    offered = {b[0] for v in menu["dual_budget"][1:] for b in v.blocks}
    novel = offered - held
    copies = fill([p for p in files if p in held & offered], cap//4)
    keep = novel | {b[0] for b in copies.blocks}
    for label, extra in (
        ("dual_delete", view([p for p in files if p in novel])),
        ("dual_refill", fill([p for p in files if p not in held], min(cap, union.n-head.n))),
        ("dual_quarter", view([p for p in files if p in keep and novel]))):
        menu[label] = [head]+([extra] if extra.blocks else [])
    assert all({b for v in menu[m] for b in v.blocks} == {b for v in menu["dual_budget"] for b in v.blocks}
               for m in ("dual_delete", "dual_quarter"))
    for label, order in (("rank", files), ("dep", connected), ("impl", runtime)):
        front = dict(zip("ABCD", cluster(bins, order, weights)))
        trial = [view(front[k[0]]+front[k[1]]) for k in COVER]
        control = [view(front[k[0]]+front[k[1]]) for k in REPEAT]
        assert Counter(b for v in trial for b in v.blocks) == Counter({b: 3 for b in union.blocks})
        assert Counter(b for v in control for b in v.blocks) == Counter({b: 3 for b in union.blocks})
        assert sum(v.n for v in trial) == sum(v.n for v in control) == 3*union.n
        assert all(0 < sum(weights[p] for p in g) <= cap//2 for g in front.values())
        menu["cluster_"+label+"2"] = trial[:2]
        menu["cluster_"+label+"6"] = trial
        if label == "impl":
            menu["strong_repeat6"] = control
    # If a whole union fits in one call, always take it. Keep this operational
    # policy separate from fixed-exposure comparisons.
    menu["adaptive_cover"] = [union] if union.n <= cap else cover
    menu["adaptive_dep"] = [union] if union.n <= cap else cover[:2]
    menu["adaptive_flex"] = [union] if union.n <= cap else flexible

    def rerank(limit, slim=False):
        v = idx.pack(idx.mixed(rank, limit, slim), limit, slim)
        return View(tuple(v), sum(idx.cost(b, slim) for b in v), slim)

    plain, compact = rerank(cap), rerank(cap, True)
    menu.update(raw=[plain], slim=[compact], editions=[plain, compact],
                wide2=[rerank(2*cap)], wide_pool=[rerank(union.n)],
                wide_paid=[rerank(3*union.n)])
    # One-hop lookup: reserve 1/4 of the input and promote a single missing
    # internal neighbour of the five top files, then refill in original order.
    order = list(idx.mixed(rank, cap))
    head = idx.pack(order, 3*cap//4)
    head_files = list(dict.fromkeys(b[0] for b in head))
    marked_files = set(head_files)
    omitted = [p for p in dict.fromkeys(b[0] for b in order) if p not in marked_files]
    def support(p):
        return sum(graph[q].get(p, 0)/sqrt(i+1) for i, q in enumerate(head_files[:5]))
    target = max(omitted, key=support, default=None)
    if target and support(target):
        used = set(head)
        tail = [b for b in order if b not in used]
        favoured = idx.pack([b for b in tail if b[0] == target], cap//4)
        head += favoured
        marked = set(head)
        rest = idx.pack((b for b in tail if b not in marked), cap-sum(map(idx.cost, head)))
        v = head+rest
        lookup = View(tuple(v), sum(map(idx.cost, v)))
    else:
        lookup = plain
    menu["lookup1"] = [lookup]
    menu["lookup_slim"] = [lookup, compact]
    menu["three_editions"] = list(dict.fromkeys([plain, compact, lookup]))
    for key, seq in menu.items():
        if not key.startswith("wide") and key != "fixed_union":
            assert all(0 < w.n <= cap for w in seq)
    return menu, groups, weights


def bill(views, merge=False):
    """Scenario in USD, preassembled requests. No cross-request cache credit."""
    def call(n):
        return (8*n + 40*1024 if n <= 272000 else 16*n + 60*1024)/1e6
    return sum(call(v.n+512) for v in views) + (
        call(len(views)*1024+512) if merge and len(views)>1 else 0)


def evaluate(src, slim, refs, planned, repo):
    menu, groups, weights = planned
    surviving = {(p, n) for p, n in refs if src[p][n-1].strip() and src[p][n-1] == slim[p][n-1]}
    seen = {}
    def hits(v):
        if v not in seen:
            candidates = surviving if v.slim else refs
            seen[v] = {(p, n) for p, n in candidates if any(p == f and i < n <= j for f, i, j in v.blocks)}
        return seen[v]

    rows = {}
    for name, seq in menu.items():
        sets = [hits(v) for v in seq]
        pooled = set.union(*sets)
        rows[name] = dict(complete=int(refs in sets), pooled=int(pooled == refs), hits=len(pooled),
                          calls=len(seq), source=sum(v.n for v in seq), usd=bill(seq), merged=bill(seq, True))
        if name.startswith("dual_"):
            paths = {b[0] for v in seq for b in v.blocks}
            rows[name]["unique_source"] = sum(weights[p] for p in paths)
    group = {p: k for k in groups for p in groups[k]}
    cover = menu["cover6"]
    both = rows["fixed_union"]["complete"]
    touched = {group[p] for p, _ in refs} if both else set()
    n = len(touched)
    rescued = rows["cover6"]["complete"] - rows["repeat6"]["complete"]
    assert rows["cover6"]["complete"] == int(n in (1, 2))
    assert rows["repeat6"]["complete"] == rows["dep2"]["complete"]
    assert rows["strong_repeat6"]["complete"] == rows["cluster_impl2"]["complete"]
    assert rescued == int(n == 2 and bool(touched & set("AB")) and bool(touched & set("CD")))
    # Counts of unordered pairs of distinct FILES with all their cited lines.
    cited = {p for p, _ in refs}
    full = {p for p in cited if not any(q == p for q, _ in refs-hits(menu["fixed_union"][0]))}
    file_pairs = list(combinations(full, 2))
    missed = sum((group[p] in "AB") != (group[q] in "AB") for p, q in file_pairs)
    sizes = [sum(weights[p] for p in g) for g in groups.values()]
    stronger = rows["cluster_impl6"]["complete"] - rows["cluster_impl2"]["complete"]
    strong_edge = [k for k, v in zip(COVER[2:], menu["cluster_impl6"][2:]) if hits(v) == refs]
    if stronger:
        assert len(strong_edge) == 1
    detail = dict(groups=n, files=len(cited), gains="".join(sorted(touched)) if rescued else "-",
                  pairs_total=len(cited)*(len(cited)-1)//2, pairs_seen=len(file_pairs),
                  pairs_rescued=missed, incomplete_pairs_rescued=missed if n > 2 else 0,
                  budget_needed=sum(weights[p] for p in full) if both else None,
                  balance=min(sizes)/max(sizes), unique=len(set(cover)),
                  sizes=sizes, sign=rescued, lookup_changes=set(menu["lookup1"][0].blocks)!=set(menu["raw"][0].blocks),
                  pool_lines=sum(j-i for _, i, j in menu["fixed_union"][0].blocks),
                  pool_files=len(weights), strong_gain=stronger,
                  strong_edge=strong_edge[0] if stronger else "-")
    return dict(repo=repo, refs=len(refs), detail=detail, rows=rows)


def compare(data, arm, base):
    diffs = defaultdict(list)
    wins = losses = 0
    for r in data:
        d = r["rows"][arm]["complete"] - r["rows"][base]["complete"]
        wins += d > 0
        losses += d < 0
        diffs[r["repo"]].append(d)
    rng = random.Random(1903)
    clusters = [(sum(dl), len(dl)) for dl in diffs.values()]
    samples = []
    for _ in range(5000):
        draw = rng.choices(clusters, k=len(clusters))
        samples.append(100*sum(x for x, _ in draw)/sum(n for _, n in draw))
    samples.sort()
    return dict(wins=wins, losses=losses, contributing_repos=sum(s != 0 for s, _ in clusters),
                paired_repo_bootstrap_pp=[round(samples[i], 2) for i in (125, 4874)])


def economics(arms, new="cover6", base="dep2"):
    a, b = arms[new], arms[base]
    g = a["complete"]-b["complete"]
    return dict(extra_complete=g, extra_usd=round(a["usd"]-b["usd"], 6),
                extra_with_merge=round(a["merged"]-b["merged"], 6),
                usd_per_net_gain=round((a["usd"]-b["usd"])/g, 6) if g > 0 else None,
                extra_budget_to_hold_cost_per_complete=round(g*b["usd"]/b["complete"], 6))


def summarize(data, k):
    cap = k*1024
    details = [r["detail"] for r in data]
    names = list(data[0]["rows"])
    arms = {name: {key: round(sum(r["rows"][name][key] for r in data), 6)
                   for key in data[0]["rows"][name]} for name in names}
    assert arms["repeat6"]["source"] == arms["cover6"]["source"] == arms["flex6"]["source"]
    assert arms["cover6"]["hits"] == arms["dep2"]["hits"] == arms["fixed_union"]["hits"]
    assert all(d["unique"] == 6 for d in details)
    for name in names:
        arms[name]["cost_per_complete"] = round(arms[name]["usd"]/arms[name]["complete"], 6)
        arms[name]["vs_cover"] = compare(data, name, "cover6")
        arms[name]["rescues_shared_with_cover"] = sum(
            d["sign"] and r["rows"][name]["complete"] for d, r in zip(details, data))

    by_files = Counter("3+" if d["files"]>2 else str(d["files"]) for d in details if d["sign"])
    pools = [r["rows"]["fixed_union"]["source"] for r in data]
    heavy = [i for i, n in enumerate(pools) if n > cap]
    hist = Counter(d["groups"] for d in details)
    gain = sum(d["sign"] for d in details)
    assert hist[1]+hist[2] == arms["cover6"]["complete"]
    # Exact expectation over three choices of first matching, not three new data sets.
    rand_mean = sum(arms[x]["complete"] for x in ("dep2", "other2a", "other2b")) / 3
    assert abs(rand_mean-(hist[1]+hist[2]/3)) < 1e-8
    cost = {base: economics(arms, base=base)
            for base in ("dep2", "best_edge3", "editions", "adaptive_dep")}
    cost["adaptive_vs_adaptive_dep"] = economics(arms, "adaptive_cover", "adaptive_dep")
    cost["strong_vs_strong_first_two"] = economics(arms, "cluster_impl6", "cluster_impl2")
    cost["strong_vs_dual_budget"] = economics(arms, "cluster_impl6", "dual_budget")
    cost["dual_vs_first"] = economics(arms, "dual_budget", "fixed_impl1")
    cost["extra_if_all_four_reuses_were_free_input"] = round(len(data)*4*(8*512+40*1024)/1e6, 6)
    cost["extra_if_cached_anywhere_no_write_fee"] = round(
        cost["extra_if_all_four_reuses_were_free_input"] + 2*sum(pools)*.4/1e6, 6)
    # Idealised leading-group reuse on the exact order, not a measured hit rate.
    prefix = sum(d["sizes"][0]+d["sizes"][2] for d in details)
    cost["optimistic_prefix"] = {
        "cover6_extra_source_hits":prefix, "repeat6_extra_source_hits":sum(pools),
        "cover6_usd_no_write_premium":round(arms["cover6"]["usd"]-prefix*7.6e-6, 6),
        "repeat6_usd_no_write_premium":round(arms["repeat6"]["usd"]-sum(pools)*7.6e-6, 6)}
    large = [data[i] for i in heavy]
    restricted = {a: sum(r["rows"][a]["complete"] for r in large) for a in names}
    clusters = {tag: compare(data, "cluster_"+tag+"6", "cluster_"+tag+"2")
                for tag in ("rank", "dep", "impl")}
    for tag in clusters:
        assert clusters[tag]["losses"] == 0
    stronger = {arm: dict(relative_to_strong_cover=compare(data, arm, "cluster_impl6"),
                          strong_rescues_also_complete=sum(r["detail"]["strong_gain"] and r["rows"][arm]["complete"]
                                                          for r in data))
                for arm in ("dual_budget", "dual_full", "fixed_impl1", "adaptive_flex", "editions", "lookup1")}
    # These are diagnostic strata; no reference-dependent policy is deployed.
    tight = [r for r in large if r["detail"]["balance"] >= .90]
    strata = {"union_above_cap": restricted,
              "union_above_cap_and_at_least_90pct_balance":
                  dict(questions=len(tight), complete={
                      arm: sum(r["rows"][arm]["complete"] for r in tight) for arm in names})}
    return dict(questions=len(data), citations=sum(r["refs"] for r in data),
                pool_files=sum(d["pool_files"] for d in details),
                pool_lines=sum(d["pool_lines"] for d in details),
                by_groups_zero_if_missing=dict(sorted(hist.items())), rescue_edge=Counter(d["gains"] for d in details),
                rescued_by_cited_files=by_files, random_matching_mean=round(rand_mean, 3),
                pair_counts={a: sum(d[a] for d in details) for a in (
                    "pairs_total", "pairs_seen", "pairs_rescued", "incomplete_pairs_rescued")},
                more_than_two_groups_but_can_fit=sum(
                    d["groups"]>2 and d["budget_needed"]<=cap for d in details),
                more_than_two_flex_recovers=sum(d["groups"]>2 and r["rows"]["flex6"]["complete"]
                                                 for d, r in zip(details, data)),
                union_above_cap=len(heavy), rescues_union_above_cap=sum(details[i]["sign"] for i in heavy),
                max_union=max(pools), min_group_ratio=round(min(d["balance"] for d in details), 4),
                median_group_ratio=round(median(d["balance"] for d in details), 4),
                mean_occupancy=round(sum(pools)/(len(data)*2*cap), 4),
                rescue_comparison=compare(data, "cover6", "dep2"), gains=gain,
                lookup_changed=sum(d["lookup_changes"] for d in details),
                lookup_vs_raw=compare(data, "lookup1", "raw"),
                lookup_slim_vs_editions=compare(data, "lookup_slim", "editions"),
                dual_vs_controls={arm: compare(data, "dual_budget", arm)
                                  for arm in ("dual_delete", "dual_refill", "dual_quarter", "fixed_impl1")},
                grouping_sensitivity=clusters, restricted=strata, pricing=cost, arms=arms,
                strong_rescues=Counter(d["strong_edge"] for d in details), strong_comparisons=stronger)


def run(cache):
    repos, tasks, answers = load(cache)
    data = {k: [] for k in CAPS}
    for name, (_, src) in repos.items():
        idx = Index(src)
        for i, (repo, question) in enumerate(tasks):
            if repo != name:
                continue
            rank = idx.rank(question)
            plans = {k: plan(idx, rank, 1024*k) for k in CAPS}
            refs = locations(src, answers[i])
            if refs:
                for k in CAPS:
                    data[k].append(evaluate(src, idx.slim, refs, plans[k], repo))
        print(name, "done", flush=True)
    out = {}
    for k, baseline, transformed in zip(CAPS, [25, 30, 50, 68, 85], [31, 48, 66, 82, 97]):
        s = summarize(data[k], k)
        assert (s["questions"], s["citations"]) == (110, 561)
        assert (s["arms"]["raw"]["complete"], s["arms"]["editions"]["complete"]) == (baseline, transformed)
        print(k, s["by_groups_zero_if_missing"], {key: v["complete"] for key, v in s["arms"].items()})
        out[k] = s
    (HERE/"coverage.json").write_text(json.dumps({"pin": PIN, "source_cap_x1024_tokens": out}, indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", nargs="?", type=Path)
    run(parser.parse_args().cache)

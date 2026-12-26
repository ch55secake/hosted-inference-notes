"""Independent standard-library recount of the numeric projection for paper 42.

Use solve(rows), or python3 replicate42.py measurements.jsonl. Keys in each
panel's "comparisons" are reference->alternative. Differences are alternative
minus reference. Ratios use all calls, including on failures. Pass changes and
relative changes are fractions. Price totals are in original integer units of
1e-18 dollars. The bootstrap shares matched index draws across contrasts
within each panel, equivalent to resetting its seed for each comparison.
"""
from collections import Counter, defaultdict
from math import comb
from random import Random

SEED = 2026122642
DRAWS = 20000
TOOLS = ("Bash", "Edit", "Grep", "Read", "TaskStop", "ToolSearch")
TOKENS = ("input", "output", "cacheRead", "cacheWrite")
TOTALS = TOOLS + TOKENS + ("tokens", "price", "turns", "calls", "pass")
DESIGN = {
    "swe-skills": (26, 2, ("slimconcise", "slimskills")),
    "swe-concise": (8, 10, ("stock", "noconcise", "slimskills")),
    "screen-tools": (8, 2, ("stock", "slim", "slimconcise", "slimskills", "max")),
    "swe-streams": (75, 1, ("stock", "slimskills", "max")),
}
METRICS = ("calls_per_pass", "relative_calls_per_pass", "calls_per_run", "pass_fraction")


def _index(rows):
    index = {p: defaultdict(dict) for p in DESIGN}
    fingerprints = Counter()
    for r in rows:
        p, a = r["panel"], r["arm"]
        block = index[p][r["task"], r["round"]]
        if a in block or a not in DESIGN[p][2]:
            raise ValueError("Repeated or unexpected arm")
        if sum(r[k] for k in TOOLS) != r["calls"] or sum(r[k] for k in TOKENS) != r["tokens"]:
            raise ValueError("Inconsistent tool or token totals")
        if not 0 <= r["passed"] <= r["of"] or not r["of"] or r["pass"] != int(r["passed"] == r["of"]):
            raise ValueError("Inconsistent full-pass indicator")
        block[a] = r
        fingerprints[tuple(r[k] for k in TOKENS + ("turns",))] += 1
    for p, blocks in index.items():
        n, rounds, arms = DESIGN[p]
        tasks = {i for i, _ in blocks}
        if len(tasks) != n or set(blocks) != {(i, j) for i in tasks for j in range(1, rounds + 1)}:
            raise ValueError("Unbalanced panel")
        for i in tasks:
            aligned = set()
            for j in range(1, rounds + 1):
                block = blocks[i, j]
                if set(block) != set(arms):
                    raise ValueError("Missing arm")
                aligned.update((r["repo"], r["order"], r["shard"], r["of"]) for r in block.values())
            if len(aligned) != 1:
                raise ValueError("Issue metadata vary between arms or rounds")
    return index, sum(n - 1 for n in fingerprints.values())


def _summary(records):
    totals = {k: sum(r[k] for r in records) for k in TOTALS}
    return dict(totals, runs=len(records),
                menu=dict(sorted(Counter(str(r["menu"]) for r in records).items())),
                turns_unequal_calls_plus_one=sum(r["turns"] != r["calls"] + 1 for r in records))


def _delta(left, right, runs):
    c0, p0 = left
    c1, p1 = right
    rate = c1 / p1 - c0 / p0 if p0 and p1 else None
    relative = (c1 * p0) / (p1 * c0) - 1 if p0 and p1 and c0 else None
    return (rate, relative, (c1 - c0) / runs, (p1 - p0) / runs)


def _percentile(sorted_values, numerator):
    # 1/40 and 39/40; interpolate by fractional zero-based rank.
    i, rem = divmod((len(sorted_values) - 1) * numerator, 40)
    v = sorted_values[i]
    return v + (sorted_values[i + 1] - v) * (rem / 40) if rem else v


def _ranges(estimates, bootstrap=False):
    result = {}
    for metric, values in zip(METRICS, zip(*estimates)):
        valid = sorted(v for v in values if v is not None)
        interval = None
        if valid:
            interval = ([_percentile(valid, n) for n in (1, 39)] if bootstrap
                        else [valid[0], valid[-1]])
        result[metric] = {"interval": interval, "defined": len(valid),
                          "undefined": len(values) - len(valid)}
    return result


def _draws(vectors, strata):
    rng = Random(SEED)
    for _ in range(DRAWS):
        sampled = [vectors[rng.choice(group)] for group in strata for _ in group]
        totals = list(map(sum, zip(*sampled)))
        yield list(zip(totals[::2], totals[1::2]))


def _split_by_pass(pairs):
    cells = {k: [0, 0, 0] for k in ("11", "10", "01", "00")}
    for a, b in pairs:
        c = cells[str(a["pass"]) + str(b["pass"])]
        c[0] += 1
        c[1] += a["calls"]
        c[2] += b["calls"]
    joint = cells["11"][1] + cells["11"][2]
    total = sum(c[1] + c[2] for c in cells.values())
    return {"by_pass": {k: dict(zip(("blocks", "reference_calls", "alternative_calls"), v))
                        for k, v in cells.items()},
            "mutual_pass_call_share": joint / total if total else None}


def _sign(differences):
    up = sum(d > 0 for d in differences)
    down = sum(d < 0 for d in differences)
    n = up + down
    p = min(1., 2 * sum(comb(n, i) for i in range(min(up, down) + 1)) / 2**n)
    return {"more": up, "fewer": down, "ties": len(differences) - n, "two_sided": p}


def _rotations(blocks, reference, alternative):
    """Exploratory exact count, choosing one paired round per issue.

    Rotate the alternative's ten rounds by one common offset across issues.
    Collapse partial selections sharing (call difference, passes in each arm).
    Each of the 10**8 selections gets equal weight within a rotation.
    """
    tasks = sorted({t for t, _ in blocks})
    rounds = DESIGN["swe-concise"][1]
    result = []
    for offset in range(rounds):
        choices = Counter({(0, 0, 0): 1})
        paired = []
        for t in tasks:
            extended = Counter()
            for j in range(rounds):
                left = blocks[t, j + 1][reference]
                right = blocks[t, (j + offset) % rounds + 1][alternative]
                paired.append((left, right))
                diff = right["calls"] - left["calls"]
                for (d, x, y), count in choices.items():
                    extended[d + diff, x + left["pass"], y + right["pass"]] += count
            choices = extended
        result.append({
            "offset": offset,
            "selections": sum(choices.values()),
            "defined": sum(n for (d, x, y), n in choices.items() if x and y),
            "fewer": sum(n for (d, x, y), n in choices.items() if d < 0),
            "fewer_no_loss": sum(n for (d, x, y), n in choices.items() if d < 0 and y >= x),
            "fewer_no_loss_defined": sum(n for (d, x, y), n in choices.items() if d < 0 and y >= x > 0),
            "mutual_pass": _split_by_pass(paired)["by_pass"]["11"],
        })
    return result


def _panel(name, blocks, with_intervals=True):
    _, rounds, arms = DESIGN[name]
    tasks = sorted({t for t, _ in blocks})
    meta = {t: blocks[t, 1][arms[0]] for t in tasks}
    shards = sorted({r["shard"] for r in meta.values()})
    repo_shards = {(r["repo"], r["shard"]) for r in meta.values()}
    totals = {a: _summary([b[a] for b in blocks.values()]) for a in arms}
    output = {"issues": len(tasks), "blocks": len(blocks), "arms": totals,
              "shard_labels": [s for s in shards if s is not None],
              "repo_shard_cells": len(repo_shards) if name != "screen-tools" else None,
              "comparisons": {}}
    by_issue = {}
    for t in tasks:
        by_issue[t] = [sum(blocks[t, j][a][k] for j in range(1, rounds + 1))
                       for a in arms for k in ("calls", "pass")]
    strata = [tasks]
    if name == "swe-streams":
        strata = [[t for t in tasks if meta[t]["repo"] == repo]
                  for repo in sorted({r["repo"] for r in meta.values()})]
    samples = list(_draws(by_issue, strata)) if with_intervals else []
    contrasts = list(zip(arms, arms[1:])) + [(arms[0], a) for a in arms[2:]]
    if name == "screen-tools":
        contrasts.remove(("stock", "slimconcise"))
    for a, b in contrasts:
        ia, ib = arms.index(a), arms.index(b)
        pairs = [(d[a], d[b]) for d in blocks.values()]

        def point(subset):
            counts = [(sum(x["calls"] for x in col), sum(x["pass"] for x in col))
                      for col in zip(*subset)]
            return _delta(*counts, len(subset))

        diffs = [v[2 * ib] - v[2 * ia] for v in by_issue.values()]
        cmp = {"delta": dict(zip(METRICS, point(pairs))),
               "raw_delta": {k: totals[b][k] - totals[a][k] for k in TOTALS},
               "issue_sign": _sign(diffs),
               **_split_by_pass(pairs)}
        cmp["omit_issue"] = _ranges([point([(x, y) for x, y in pairs if x["task"] != t])
                                       for t in tasks])
        if len(shards) > 1:
            cmp["omit_shard"] = _ranges([point([(x, y) for x, y in pairs if x["shard"] != s])
                                           for s in shards])
        if samples:
            cmp["bootstrap"] = _ranges([_delta(draw[ia], draw[ib], len(blocks))
                                         for draw in samples], bootstrap=True)
            cmp["no_pass_draws"] = {arm: sum(draw[idx][1] == 0 for draw in samples)
                                     for arm, idx in ((a, ia), (b, ib))}
        if rounds > 1:
            cmp["by_round"] = {}
            for j in range(1, rounds + 1):
                subset = [(x, y) for x, y in pairs if x["round"] == j]
                cmp["by_round"][str(j)] = {**_split_by_pass(subset),
                                           "delta": dict(zip(METRICS, point(subset)))}
        output["comparisons"][a + "->" + b] = cmp
    return output


def solve(rows):
    """Return JSON-compatible estimates by file, plus separate stream repositories."""
    index, duplicate_count = _index(rows)
    result = {"rows": len(rows), "blocks": sum(map(len, index.values())),
              "duplicate_token_turn_fingerprints": duplicate_count,
              "panels": {p: _panel(p, b) for p, b in index.items()}}
    streams = index["swe-streams"]
    result["stream_repositories"] = {
        repo: _panel("swe-streams", {k: v for k, v in streams.items() if v["stock"]["repo"] == repo},
                     with_intervals=False)
        for repo in ("django", "sympy")}
    result["exploratory_swe_concise_rotations"] = {
        a + "->" + b: _rotations(index["swe-concise"], a, b)
        for a, b in (("noconcise", "slimskills"), ("stock", "slimskills"), ("stock", "noconcise"))}
    return result


if __name__ == "__main__":
    import json
    import sys
    with open(sys.argv[1], encoding="utf-8") as fp:
        print(json.dumps(solve([json.loads(line) for line in fp]), sort_keys=True, indent=2))

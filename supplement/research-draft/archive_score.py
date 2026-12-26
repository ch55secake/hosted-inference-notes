"""Repeat all archive estimates using only the numeric event ledgers."""

import argparse
import json
import random
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
SIZES = {"dev": (1605, 350), "test": (4701, 1473)}
TRIALS = 10_000
BLOCK_COST = (1, 4, 8, 16)


def intervals(counters):
    rng = random.Random(261219)
    fields = (
        "matches",
        "matched_tokens",
        "triggers",
        "calls",
        "tokens",
        "partial_steps",
        "syntax_steps",
    )
    data = [tuple(row[f] for f in fields) for _, row in sorted(counters.items())]

    def rates(vector):
        ok, hit_length, probes, calls, tokens, saved, syntax = vector
        return {
            "hit_per_trigger_pct": 100 * ok / probes if probes else None,
            "hit_per_turn_pct": 100 * ok / calls,
            "matched_token_pct": 100 * hit_length / tokens,
            "greedy_reduction_pct": 100 * saved / tokens,
            "syntax_reduction_pct": 100 * syntax / tokens,
            "greedy_beyond_syntax_pp": 100 * (saved - syntax) / tokens,
        }

    def aggregate(rows):
        return rates(tuple(map(sum, zip(*rows))))

    point = aggregate(data)
    dist = defaultdict(list)
    for _ in range(TRIALS):
        for key, value in aggregate(rng.choices(data, k=len(data))).items():
            if value is not None:
                dist[key].append(value)
    out = {}
    for key, value in point.items():
        vals = sorted(dist[key])
        out[key] = dict(
            value=value,
            undefined=TRIALS - len(vals),
            ci95=[vals[249], vals[9749]] if len(vals) == TRIALS else None,
        )
    return out


def accounting(records, split):
    assert len(records) == len({r[1] for r in records}) == SIZES[split][0]
    by_repo = defaultdict(Counter)
    for repo, issue, calls, tokens, probes in records:
        assert len(repo) == len(issue) == 64
        assert len(probes) <= calls <= tokens
        indices = [p[0] for p in probes]
        assert indices == sorted(set(indices)) and sum(p[1] for p in probes) <= tokens
        c = by_repo[repo]
        c.update(
            issues=1, calls=calls, tokens=tokens, eligible_issues=int(bool(probes))
        )
        ok = 0
        for i, n, d, k, s, prose in probes:
            assert i >= 2 and min(n, d) >= 1 and 0 <= k <= min(n, d)
            assert 0 <= s <= n and prose in (0, 1)
            match = n == d == k
            assert not (match and prose)
            c.update(
                triggers=1,
                candidates=d,
                target_tokens=n,
                matched_tokens=n * match,
                matches=int(match),
                misses=int(not match),
                miss_prose=prose,
                positive_prefix=int(k > 0),
                common_tokens=k,
                syntax_tokens=s,
                partial_steps=min(n, k + 1) - 1,
                syntax_steps=min(n, s + 1) - 1,
            )
            ok += match
        c.update(issues_with_match=int(ok > 0))
    assert len(by_repo) == SIZES[split][1]
    all_rows = Counter()
    for row in by_repo.values():
        all_rows.update(row)
    baseline = json.loads(
        (HERE.parent / "research-toolrounds" / f"replay-{split}.json").read_text()
    )["counts"]
    assert (all_rows["calls"], all_rows["tokens"]) == (
        baseline["base_calls"],
        baseline["base_output"],
    )
    matched = all_rows["matched_tokens"]
    n, h = all_rows["tokens"], all_rows["triggers"]
    costs = {
        str(price): dict(
            full_saved_pct=100 * (matched - price * h) / n,
            prefix_saved_pct=100 * (all_rows["partial_steps"] - (price - 1) * h) / n,
            syntax_saved_pct=100 * (all_rows["syntax_steps"] - (price - 1) * h) / n,
        )
        for price in BLOCK_COST
    }
    return dict(
        totals=all_rows,
        repos=len(by_repo),
        repos_with_trigger=sum(bool(c["triggers"]) for c in by_repo.values()),
        repos_with_match=sum(bool(c["matches"]) for c in by_repo.values()),
        full_break_even_steps=matched / h,
        prices=costs,
        marginal=intervals(by_repo),
    )


def verify(name):
    for line in (HERE / name).read_text().splitlines():
        expect, path = line.split()
        assert sha256((HERE / path).read_bytes()).hexdigest() == expect, path


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("split", choices=SIZES)
    part = p.parse_args().split
    verify("archive.sha256")
    observations = list(
        map(json.loads, (HERE / f"events-{part}.jsonl").read_text().splitlines())
    )
    print(json.dumps(accounting(observations, part), sort_keys=True, indent=2))

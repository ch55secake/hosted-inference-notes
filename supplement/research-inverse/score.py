"""Reproduce all paper estimates from numeric ledgers using only the standard library."""

import argparse
import json
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from random import Random
from statistics import median
from typing import NamedTuple

from decoder import METHODS
from measure import SIZES

HERE = Path(__file__).resolve().parent
DRAWS = 10_000
SEED = 261222
BLOCK = (1, 4, 8, 16, 32, 64)
LINEAR = (0, 0.1, 0.25, 0.5)
CAPS = (256, 512)


class Event(NamedTuple):
    index: int
    total: int
    offset: int
    canonical: int
    affirmative: int
    identical: int
    history: int
    present: int
    equal_width: int
    body: int
    direct: int
    syntax: int
    syntax_common: int
    proposals: dict

    @property
    def n(self):
        return self.total - self.offset

    def check(self):
        assert self.index >= 0 and 0 < self.offset < self.total
        assert all(v in (0, 1) for v in self[3:9] + (self.direct,))
        assert self.present <= self.history
        assert self.identical <= self.equal_width <= self.canonical
        assert max(self.direct, self.present) <= self.canonical
        assert 0 <= self.body < self.n
        assert 0 <= self.syntax_common <= min(self.n, self.syntax)
        for d, k in self.proposals.values():
            assert 0 <= k <= min(d, self.n)
        if exact(self.n, self.proposals["primary"]):
            assert self.present
        assert bool(self.proposals["primary"][0]) == bool(self.proposals["fixed"][0])


def decode(row):
    return Event(*row[:13], dict(zip(METHODS, row[13:], strict=True)))


def exact(n, proposal):
    d, k = proposal
    return n == k == d


def outcome(n, proposal, cap=None):
    d, k = proposal
    if not d or (cap is not None and d > cap):
        return 0, 0, 0, 0
    return 1, int(d == n == k), d, min(n, k + 1)


def collect_method(acc, e, proposal, cap=None):
    a, h, d, partial = outcome(e.n, proposal, cap)
    acc["attempts"] += a
    acc["exact"] += h
    acc["rejected"] += a - h
    acc["abstained"] += 1 - a
    acc["matched_tokens"] += e.n * h
    acc["body_tokens"] += e.body * h
    acc["draft_tokens"] += d
    acc["partial_avoided"] += partial
    acc["miss_common"] += proposal[1] * (a - h)
    acc["affirmative_exact"] += e.affirmative * h
    acc["identical_exact"] += e.identical * h
    primary = exact(e.n, e.proposals["primary"])
    acc["primary_only"] += int(primary and not h)
    acc["other_only"] += int(h and not primary)


def groups(e):
    yield "all"
    if e.canonical:
        yield "canonical"
        yield "same_lines" if e.equal_width else "different_lines"
        yield "identical" if e.identical else "different_text"
    else:
        yield "noncanonical"
    yield "affirmative" if e.affirmative else "no_affirmation"
    if e.present:
        yield "representable"
    elif e.history:
        yield "unrepresented_with_history"
    else:
        yield "no_history"
    if e.proposals["ends"][0]:
        yield "both_boundaries"
    elif e.proposals["prefix"][0]:
        yield "prefix_fallback"
    elif e.proposals["ngram"][0]:
        yield "ngram_fallback"
    else:
        yield "no_proposal"


def group_counts(acc, e):
    acc["triggers"] += 1
    acc["suffix_tokens"] += e.n
    acc["old_tokens"] += e.body
    acc["affirmative"] += e.affirmative
    for name in ("primary", "fixed", "ngram"):
        proposal = e.proposals[name]
        hit = int(exact(e.n, proposal))
        acc[name + "_attempts"] += int(bool(proposal[0]))
        acc[name + "_exact"] += hit
        acc[name + "_tokens"] += e.n * hit


def pct(x, y):
    return 100 * x / y if y else None


def prices(acc, triggers, total):
    a, d, h, u = (
        acc[k]
        for k in ("attempts", "draft_tokens", "matched_tokens", "partial_avoided")
    )
    assert h <= u and h <= d and a <= triggers
    return {
        "complete_pct": {str(b): pct(h - b * a, total) for b in BLOCK},
        "partial_pct": {str(b): pct(u - b * a, total) for b in BLOCK},
        "linear_pct": {
            str(r): pct(h - 4 * a - r * d - triggers, total) for r in LINEAR
        },
        "critical_block": h / a if a else None,
        "critical_linear": (h - 4 * a - triggers) / d if d else None,
    }


def rates(v):
    g, t, y, a, h, z = (
        v[x]
        for x in (
            "triggers",
            "turns",
            "tokens",
            "attempts",
            "primary_exact",
            "primary_tokens",
        )
    )
    result = {
        "exact_per_trigger_pct": pct(h, g),
        "exact_per_attempt_pct": pct(h, a),
        "exact_per_turn_pct": pct(h, t),
        "matched_output_pct": pct(z, y),
        "matched_suffix_pct": pct(z, v["suffix_tokens"]),
        "complete_cost4_pct": pct(z - 4 * a, y),
    }
    for name in ("fixed", "ngram", "reads", "creates", "stitched"):
        result["primary_minus_" + name + "_trigger_pp"] = pct(h - v[name + "_exact"], g)
        result["primary_minus_" + name + "_output_pp"] = pct(z - v[name + "_tokens"], y)
    return result


def bootstrap(by_repo):
    keys = ["triggers", "turns", "tokens", "attempts", "suffix_tokens"]
    for name in ("primary", "fixed", "ngram", "reads", "creates", "stitched"):
        keys.extend([name + "_exact", name + "_tokens"])
    vectors = [tuple(row[k] for k in keys) for _, row in sorted(by_repo.items())]

    def estimate(items):
        return rates(dict(zip(keys, map(sum, zip(*items)), strict=True)))

    point = estimate(vectors)
    rng = Random(SEED)
    dist = defaultdict(list)
    for _ in range(DRAWS):
        draw = estimate(rng.choices(vectors, k=len(vectors)))
        for key, val in draw.items():
            if val is not None:
                dist[key].append(val)
    output = {}
    for key, val in point.items():
        ordered = sorted(dist[key])
        output[key] = {
            "value": val,
            "undefined": DRAWS - len(ordered),
            "ci95": [ordered[249], ordered[9749]] if len(ordered) == DRAWS else None,
        }
    return output


def summarize(rows, split):
    per_repo = defaultdict(Counter)
    methods = defaultdict(Counter)
    diagnostics = defaultdict(Counter)
    lengths = []
    assert len(rows) == SIZES[split][0]
    for expected, (
        repo,
        issue,
        turns,
        output,
        replaces,
        ordered,
        internal,
        raw,
    ) in enumerate(rows):
        assert issue == expected and 0 <= repo < SIZES[split][1]
        assert 0 <= ordered <= replaces
        assert len(raw) <= turns <= output
        assert [e[0] for e in raw] == sorted({e[0] for e in raw})
        assert sum(e[1] for e in raw) <= output
        item = Counter(
            issues=1,
            turns=turns,
            tokens=output,
            replacements=replaces,
            ordered=ordered,
            interior_stops=internal,
            triggers=len(raw),
        )
        for row in raw:
            e = decode(row)
            e.check()
            item["canonical"] += e.canonical
            item["direct"] += e.direct
            item["history"] += e.history
            item["representable"] += e.present
            item["suffix_tokens"] += e.n
            item["emitted_prefix_tokens"] += e.offset
            item["body_tokens"] += e.body
            item["representable_tokens"] += e.present * e.n
            pd, pk = e.proposals["primary"]
            if pd:
                lengths.append(pd)
            item["attempts"] += int(pd > 0)
            for name, proposal in e.proposals.items():
                collect_method(methods[name], e, proposal)
                hit = int(exact(e.n, proposal))
                item[name + "_exact"] += hit
                item[name + "_tokens"] += hit * e.n
            for cap in CAPS:
                collect_method(methods["cap" + str(cap)], e, (pd, pk), cap)
            collect_method(methods["syntax"], e, (e.syntax, e.syntax_common))
            for label in groups(e):
                group_counts(diagnostics[label], e)
        for field in ("triggers", "attempts", "primary_exact", "creates_exact"):
            item["issues_with_" + field] += int(item[field] > 0)
        per_repo[repo].update(item)
    assert sorted(per_repo) == list(range(SIZES[split][1]))
    totals = Counter()
    for repo in per_repo.values():
        totals.update(repo)
    totals["repositories"] = len(per_repo)
    for field in ("triggers", "attempts", "primary_exact", "creates_exact"):
        totals["repos_with_" + field] = sum(row[field] > 0 for row in per_repo.values())
    g, y = totals["triggers"], totals["tokens"]
    baseline = json.loads(
        (HERE.parent / "research-toolrounds" / f"replay-{split}.json").read_text()
    )["counts"]
    assert (totals["turns"], y) == (baseline["base_calls"], baseline["base_output"])
    assert totals["emitted_prefix_tokens"] + totals["suffix_tokens"] <= y
    for name in METHODS:
        assert totals[name + "_exact"] == methods[name]["exact"]
        assert totals[name + "_tokens"] == methods[name]["matched_tokens"]
    assert (
        totals["primary_tokens"]
        <= totals["representable_tokens"]
        <= totals["suffix_tokens"]
    )
    assert (
        totals["attempts"]
        == methods["primary"]["attempts"]
        == methods["fixed"]["attempts"]
    )
    assert methods["syntax"]["exact"] == 0
    for data in methods.values():
        assert data["attempts"] + data["abstained"] == g
        assert data["exact"] + data["rejected"] == data["attempts"]
        assert (
            data["exact"] + data["primary_only"] - data["other_only"]
            == totals["primary_exact"]
        )
    return {
        "totals": totals,
        "methods": methods,
        "diagnostics": diagnostics,
        "prices": {name: prices(c, g, y) for name, c in methods.items()},
        "primary_length": {"median": median(lengths), "max": max(lengths)},
        "marginal": bootstrap(per_repo),
    }


def verify():
    for line in (HERE / "protocol.sha256").read_text().splitlines():
        check, file = line.split()
        assert sha256((HERE / file).read_bytes()).hexdigest() == check, file


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", choices=SIZES)
    args = parser.parse_args()
    verify()
    records = [
        json.loads(line)
        for line in (HERE / f"events-{args.split}.jsonl").read_text().splitlines()
    ]
    print(json.dumps(summarize(records, args.split), indent=2, sort_keys=True))

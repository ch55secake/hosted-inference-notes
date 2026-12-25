"""Offline checks for Proposition 1 and the arithmetic of Table 1."""
from itertools import product
import json
from pathlib import Path

from overlap import duration, parse_chains, summarize_chains


def compressed_waits(chain, depth):
    """Keep each integer tick of waiting that overlapped model work."""
    busy = set()
    waits = []
    commits = [0]
    finish = 0
    for i, (model, gap) in enumerate(chain, 1):
        wait = range(commits[-1], commits[-1] + gap)
        waits.append(wait)
        start = max(finish, commits[max(0, i-depth)])
        finish = start + model
        busy.update(range(start, finish))
        commits.append(max(wait.stop, finish))
    return tuple(len(busy.intersection(wait)) for wait in waits)


def verify_short_chains():
    cases = alternatives = 0
    for n in range(1, 6):
        for model in product(range(3), repeat=n):
            m = sum(model)
            if not m:
                continue
            for tail in product(range(3), repeat=n-1):
                gaps = (0,) + tail
                chain = tuple(zip(model, gaps))
                for depth in range(1, n+1):
                    cases += 1
                    saved = m + sum(gaps) - duration(chain, depth)
                    kept = compressed_waits(chain, depth)
                    assert sum(kept) == saved
                    assert duration(tuple(zip(model, kept)), depth) == m
                    for choice in product(*(range(g+1) for g in gaps)):
                        alternatives += 1
                        total = m + sum(choice)
                        hidden = total - duration(tuple(zip(model, choice)), depth)
                        # Use integer arithmetic for both inequalities in Proposition 1.
                        assert 0 <= hidden <= min(saved, sum(choice))
                        assert hidden * (m + saved) <= saved * total
    print(f"{cases:,} chain-depth cases and {alternatives:,} choices of retained waits")


def verify_aggregates():
    source = json.loads(Path(__file__).with_name("overlap.json").read_text())
    for name, calls in (("all", 20121), ("last_four_days", 5668)):
        group = source[name]
        bins = group["bins_upper_exclusive_s"]
        assert sum(v["n"] for v in bins.values()) == calls - group["none"]["chains"]
        for cutoff in ("none", "300", "60", "30", "5"):
            row = group[cutoff]
            assert row["calls"] == calls and row["model_s"] == group["none"]["model_s"]
            m, g = (round(row[k] * 1000) for k in ("model_s", "wait_s"))
            if cutoff != "30":  # 30 seconds falls inside a reported bin.
                keep = [v for k, v in bins.items()
                        if cutoff == "none" or (k != "rest" and int(k) <= int(cutoff))]
                assert sum(v["n"] for v in keep) == calls - row["chains"]
                assert sum(v["hidden_ms"] for v in keep) == round(1000 * row["one_call_hidden_s"])
            last = 0
            for depth in ("1", "2", "4", "8", "16", "32", "unlimited"):
                calc = row[depth]
                hidden = m + g - round(1000 * calc["seconds"])
                assert last <= hidden <= min(m, g)
                last = hidden
                assert round(100 * hidden / (m + g), 4) == calc["savings_pct"]
                bound = round(100 * hidden / (m + hidden), 4)
                assert bound == calc["bound_excluding_arbitrary_waits_pct"]
                if depth == "1":
                    assert hidden == round(1000 * row["one_call_hidden_s"])
                    assert bound == row["one_call_bound_any_subset_pct"]
        print(name, "verified five cutoffs at seven depths")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Use Python with assertions enabled")
    demo = summarize_chains(parse_chains([[[5000, 0], [3000, 120000], [7000, 0]]]))
    assert demo["1"]["seconds"] == 132 and demo["2"]["seconds"] == 125
    assert demo["2"]["bound_excluding_arbitrary_waits_pct"] == 40
    verify_aggregates()
    verify_short_chains()

"""Cross-check direct cache replay and analyze the post hoc controls."""

import argparse
import json
from collections import Counter
from pathlib import Path

from codec import ALL
from compact import FORMATS
from policy import choices
from score import EXPECTED, paired


def contrasts(group):
    output = {}
    for alt, control in (
        ("range", "dense_free"),
        ("dense_range", "dense_free"),
        ("fixed_range", "fixed_inline"),
        ("range", "aligned"),
        ("aligned", "native"),
    ):
        for suffix in ("_q", "_o"):
            total = group[control + suffix]
            output[f"{alt}_vs_{control}{suffix}"] = (total - group[alt + suffix], total)
    return output


def numbers(row):
    if type(row) is list:
        for item in row:
            numbers(item)
    else:
        assert type(row) is int


def diagnostic(ledger, audit, baseline, split, bootstrap=True):
    affected = [
        row for row in map(json.loads, ledger.read_bytes().splitlines()) if row[-1]
    ]
    direct = list(map(json.loads, audit.read_bytes().splitlines()))
    repos = [Counter() for _ in range(EXPECTED[split][0])]
    for row, replay in zip(affected, direct, strict=True):
        numbers(replay)
        repo, calls, charges, traffic, checks = replay
        assert [repo, calls] == row[:2]
        g = repos[repo]
        native, now, gen, both, late = charges
        assert (
            native == 10 * row[2] + row[3] + 40 * row[4] and gen == native - 9 * row[5]
        )
        g.update(
            affected=1,
            calls=calls,
            traffic=traffic,
            warm10=native - now,
            generated10=gen - both,
            late10=native - late,
        )
        for item, ev in zip(checks, row[-1], strict=True):
            full, short, l, r, aq, ao, fallback, base, free, cost, raw, variants = item
            assert full in (0, 1) and short in (0, 1) and raw in (0, 1)
            assert fallback in (0, 1) and len(variants) == len(FORMATS) * (1 - fallback)
            assert l + r <= ev[10] + ev[11]
            decisions = choices(ev[-1], ev[13])
            for label, values in (("native", base), ("free", free), ("range", cost)):
                assert values == ev[-1][ALL.index(decisions[label])][2:4]
            g.update(
                events=1,
                original_aligned=full,
                shortest_aligned=short,
                line_edits=int(l + r > 0),
                line_mismatch=raw,
                unsupported=fallback,
                aligned_after=int(bool(l + r) or full),
                trimmed=l + r,
            )

            def best(options):
                return min(options, key=lambda pair: pair[0])

            inline, reference = variants[:4], variants[4:]
            sizes = {
                "native": base,
                "free": free,
                "range": cost,
                "aligned": [aq, ao],
                "dense_free": best([free, *inline]),
                "dense_range": best([cost, *reference]),
                "fixed_inline": best(inline or [free]),
                "fixed_range": best(reference or [cost]),
            }
            for name, (q, o) in sizes.items():
                g[name + "_q"] += q
                g[name + "_o"] += o
            for label, first, options in (
                ("dense_free", free, inline),
                ("dense_range", cost, reference),
            ):
                selected = [first, *options].index(sizes[label])
                category = ("primary", "literal", "splice", "lines", "words")[selected]
                g[label + "_choice_" + category] += 1
    total = Counter()
    for g in repos:
        total.update(g)
    stats = baseline["population"]
    assert (
        total["events"] == stats["events"]
        and total["affected"] == stats["edited_issues"]
    )
    for name in ("free", "native", "range"):
        for tokenizer in ("q", "o"):
            assert (
                total[name + "_" + tokenizer]
                == baseline["lengths"][name]["event_" + tokenizer]
            )
    for key in ("traffic", "warm10", "generated10", "late10"):
        assert total[key] == baseline["lengths"]["range"][key]
    summary = {"totals": dict(total)}
    if bootstrap:
        summary["percent"] = paired(repos, contrasts)
    return summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("split", choices=EXPECTED)
    p.add_argument("events", type=Path)
    p.add_argument("audit", type=Path)
    p.add_argument("summary", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    data = diagnostic(
        args.events, args.audit, json.loads(args.summary.read_text()), args.split
    )
    args.output.write_text(json.dumps(data, sort_keys=True, indent=2) + "\n")
    print(args.split, "Percent saved with compact grammar available to both policies")
    print(*data["percent"]["dense_range_vs_dense_free_q"])


if __name__ == "__main__":
    main()

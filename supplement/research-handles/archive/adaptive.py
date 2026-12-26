# /// script
# requires-python = ">=3.12"
# dependencies = ["duckdb==2.0.1", "tokenizers==1.0.1", "numpy==2.5.5", "tiktoken==0.14.0"]
# ///
"""Exploratory per-view choice, and direct comparisons with the padded archive."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from cohort import HERE, choose, source
from labels import codes, display, restore
from measure import LIMITS, TOKENIZERS, VARIANTS, Prices

OVERHEAD = 16
BUDGETS = (0, 4, 8, 16, 32, 64, 128, 256)
METRICS = ("qwen", "o200k", "fresh", "cached", "output", "warm10", "cold10", "calls")


def surplus(start, count, digits_per_token):
    """Excess decimal tokens over one per row for consecutive positive labels.

    Count one more token for each decimal threshold the row number
    reaches. No tokenization, source text inspection or model estimate.
    """
    if any(type(k) is not int or k < 1 for k in (start, count, digits_per_token)):
        raise ValueError("expected positive integers")
    if digits_per_token not in (1, 3):
        raise ValueError("require the one- or three-digit tokenizer")
    stride = 10**digits_per_token
    threshold = stride
    end = start + count
    extra = 0
    while threshold < end:
        extra += end - max(threshold, start)
        threshold *= stride
    return extra


def charge(summary, ledger):
    summary["calls"] += ledger.calls
    summary["output"] += ledger.output
    summary["fresh"] += ledger.fresh
    summary["cached"] += ledger.cached
    summary["warm10"] += ledger.units10()
    summary["cold10"] += ledger.units10(read10=10)


def compare(summary, name, old, actual, compact):
    for metric in METRICS:
        summary[name][metric + "_gain_vs_padded"] = old[metric] - actual[metric]
        summary[name][metric + "_gain_vs_compact"] = compact[metric] - actual[metric]


def run(root, study, split):
    g, inputs, qwen, snapshots = source(study)
    previous = json.loads((study / "gutters.json").read_text())[split]["counts"]
    frozen = json.loads((HERE / f"{split}.json").read_text())
    variants = frozen["totals"]
    old = {"calls": previous["calls"]}
    old.update({k: previous["old_" + k] for k in METRICS if k != "calls"})
    base = {k: variants["absolute"][k] for k in METRICS}
    assert all(base[k] == previous["new_" + k] for k in METRICS if k != "calls")
    prices = Prices(root, qwen)
    stats = Counter()
    padded = Counter()
    compact = Counter()
    mixed = Counter()
    budgets = defaultdict(Counter)
    contexts = Counter()
    by_repository = defaultdict(Counter)
    with inputs.connection() as db:
        query = db.execute(
            "select repo, trajectory from read_parquet(?)",
            [str(root / f"{split}.parquet")],
        )
        for repo, msgs in inputs.rows(query):
            stats["issues"] += 1
            changes = {}
            mixed_changes = {}
            turns = list(prices.encoder.turns(msgs))
            original = qwen.price(turns, prices.encoder.prompt_tail)
            charge(padded, original)
            for i in range(len(msgs)):
                view = choose(msgs, i, g, snapshots, stats)
                if not view:
                    continue
                n = len(view.values)
                mode, tags = codes("dictionary", view.start, n, prices.dictionary)
                size0 = prices.measure(msgs[i]["content"])
                size1 = prices.measure(view.compact)
                if mode == "absolute":
                    offer = view.compact
                    computed = (0, 0)
                else:
                    offer = display(view, tags, note=True)
                    assert restore(offer, tags, view.start, note=True) == view.compact
                    computed = tuple(surplus(view.start, n, d) for d in (1, 3))
                size2 = prices.measure(offer)
                changes[i + 1] = size1[0]
                # The label cost rule uses no source or reply tokens. The
                # reference tokenizer below verifies the choice on every view.
                for j, key in enumerate(TOKENIZERS):
                    padded[key] += size0[j]
                    compact[key] += size1[j]
                    delta = computed[j]
                    assert (
                        size1[j] - size2[j]
                        == delta - int(mode != "absolute") * OVERHEAD
                    )
                    for overhead in BUDGETS:
                        if delta > overhead:
                            budgets[overhead][key + "_views"] += 1
                            budgets[overhead][key + "_saving"] += delta - overhead
                    use = delta > OVERHEAD
                    actual = size2[j] if use else size1[j]
                    assert actual == min(size1[j], size2[j])
                    mixed[key] += actual
                    stats[key + "_changed_views"] += int(use)
                    stats[key + "_changed_rows"] += n * use
                    stats[key + "_both_modes_valid"] += int(mode != "absolute")
                    stats[key + "_raw_saving"] += delta
                    if j == 0:
                        mixed_changes[i + 1] = actual
            absolute = qwen.price(turns, prices.encoder.prompt_tail, changes)
            selected = qwen.price(turns, prices.encoder.prompt_tail, mixed_changes)
            charge(compact, absolute)
            charge(mixed, selected)
            assert selected.calls == absolute.calls == original.calls
            assert selected.output == absolute.output == original.output
            assert selected.units10() <= absolute.units10() <= original.units10()
            stats["qwen_changed_issues"] += int(selected.units10() < absolute.units10())
            by_repository[repo]["issues"] += 1
            for threshold in LIMITS:
                for name, control in (("padded", original), ("compact", absolute)):
                    contexts[f"recovered_vs_{name}_{threshold}"] += int(
                        selected.fresh <= threshold < control.fresh
                    )
                    contexts[f"lost_vs_{name}_{threshold}"] += int(
                        control.fresh <= threshold < selected.fresh
                    )
                contexts[f"over_{threshold}"] += int(selected.fresh > threshold)
    stats["repositories"] = len(by_repository)
    assert padded == old
    assert compact == base
    for key in ("issues", "eligible", "rows", "repositories", "candidates"):
        assert stats[key] == frozen["cohort"][key]
    for key in TOKENIZERS:
        assert stats[key + "_raw_saving"] == base[key] - variants["dictionary"][key]
        assert (
            stats[key + "_changed_views"]
            == frozen["pairs"]["dictionary_each_vs_absolute"][key + "_shorter"]
        )
        assert budgets[OVERHEAD][key + "_saving"] == base[key] - mixed[key]
    result = {
        "split": split,
        "note_tokens": OVERHEAD,
        "counts": stats,
        "mixed_input_thresholds": contexts,
        "overhead_sweep": budgets,
        "totals": {"padded": padded, "absolute": compact, "adaptive_each": mixed},
        "differences": defaultdict(dict),
    }
    for name in VARIANTS + ["adaptive_each"]:
        actual = mixed if name == "adaptive_each" else variants[name]
        compare(result["differences"], name, old, actual, base)
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("data", type=Path)
    cli.add_argument("study", type=Path)
    cli.add_argument("split", choices=("dev", "test"))
    args = cli.parse_args()
    result = run(args.data, args.study, args.split)
    (HERE / f"adaptive-{args.split}.json").write_text(
        json.dumps(result, sort_keys=True, indent=2) + "\n"
    )
    print(json.dumps(result["totals"], indent=2))

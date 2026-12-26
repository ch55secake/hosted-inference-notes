# /// script
# requires-python = ">=3.12"
# dependencies = ["duckdb==2.0.1", "tokenizers==1.0.1", "numpy==2.5.5", "tiktoken==0.14.0"]
# ///
"""Price frozen messages from the earlier cohort with four label conventions."""

import argparse
import hashlib
import json
import os
import tempfile
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import combinations
from pathlib import Path

import numpy as np
import tiktoken

from cohort import HERE, choose, source
from labels import DIGEST, MODE, NOTE, codes, display, read_dictionary, restore

PLAN = "db943aee9af9a6b7714c415dc66e26e4d79d8d00b75688e26f94f4867c9f95a4"
O200K = "446a9538cb6c348e3516120d7c08b09f57c36495e2acfffe59a5bf8b0cfb1a2d"
LIMITS = (8192, 16384, 32768, 65536, 131072)
SUFFIXES = ("", "_each", "_once")
VARIANTS = ["absolute"] + [mode + s for mode in MODE[1:] for s in SUFFIXES]
TOKENIZERS = ("qwen", "o200k")


def offline_o200k():
    directory = os.environ.get(
        "TIKTOKEN_CACHE_DIR",
        os.environ.get(
            "DATA_GYM_CACHE_DIR", str(Path(tempfile.gettempdir()) / "data-gym-cache")
        ),
    )
    p = Path(directory) / "fb374d419588a4632f3f557e76b4b70aebbca790"
    if (
        not directory
        or not p.is_file()
        or hashlib.sha256(p.read_bytes()).hexdigest() != O200K
    ):
        raise ValueError("Missing or inconsistent cached o200k_base vocabulary")
    return tiktoken.get_encoding("o200k_base")


class Prices:
    def __init__(self, root, qwen):
        self.qwen = qwen
        self.encoder = qwen.Counter(root)
        self.other = offline_o200k()
        self.dictionary = read_dictionary()
        self.other_size = lru_cache(maxsize=65536)(
            lambda value: len(self.other.encode_ordinary(value))
        )
        self.label_size = lru_cache(maxsize=65536)(self.single)
        assert all(self.label_size(value) == (1, 1) for value in self.dictionary)

    def single(self, value):
        return self.encoder.count(value), self.other_size(value)

    def measure(self, content):
        wrapped = self.qwen.observation([content])
        return self.encoder.count(wrapped), self.other_size(wrapped)

    def label_totals(self, labels):
        q, o = zip(*(self.label_size(x) for x in labels))
        return sum(q), sum(o)


def compare(counts, left, right):
    for name, a, b in zip(TOKENIZERS, left, right):
        counts[name + "_shorter"] += int(b < a)
        counts[name + "_same"] += int(b == a)
        counts[name + "_longer"] += int(b > a)
        counts[name + "_gain"] += a - b


def record(
    counts, template, measured, baseline, isolated, baseline_isolated, first, note
):
    counts["views"] += 1
    counts["characters"] += len(template)
    counts["utf8_bytes"] += len(template.encode("utf-8"))
    counts["notes"] += int(note)
    for key, value, control, tokens, ref in zip(
        TOKENIZERS, measured, baseline, isolated, baseline_isolated, strict=True
    ):
        counts[key] += value
        counts["label_" + key] += tokens
        if not note:
            counts[key + "_isolation_misses"] += int(control - value != ref - tokens)
    counts["first_transformed"] += int(first)


def bill(totals, variant, led, base):
    group = totals[variant]
    group["calls"] += led.calls
    group["issues"] += 1
    group["fresh"] += led.fresh
    group["cached"] += led.cached
    group["output"] += led.output
    group["warm10"] += led.units10()
    group["cold10"] += led.units10(read10=10)
    group["issues_lower_warm"] += int(led.units10() < base.units10())
    group["issues_equal_warm"] += int(led.units10() == base.units10())
    group["issues_higher_warm"] += int(led.units10() > base.units10())
    for threshold in LIMITS:
        group[f"over_{threshold}"] += int(led.fresh > threshold)
        group[f"recovered_{threshold}"] += int(led.fresh <= threshold < base.fresh)
        group[f"lost_{threshold}"] += int(base.fresh <= threshold < led.fresh)


def score(messages, prices, totals, comparisons, cohort, group):
    encoder = prices.encoder
    turns = list(encoder.turns(messages))
    starts = {t.index: t.prelude for t in turns}
    cohort["issues"] += 1
    cohort["assistant_turns"] += len(turns)
    notes_sent = set()
    changes = {v: {} for v in VARIANTS}
    offsets = {}
    prefixes = {}
    for i, t in enumerate(turns):
        offsets[t.index] = len(turns) - i
    for i in range(len(messages)):
        view = choose(messages, i, prices.gutters, prices.snapshots, cohort)
        if not view:
            continue
        count = len(view.values)
        cohort["ranged"] += int(view.ranged)
        cohort["whole"] += int(not view.ranged)
        cohort["empty_terminal"] += int(view.values[-1] == "")
        cohort["whole_empty_terminal"] += int(not view.ranged and view.values[-1] == "")
        cohort["clipped"] += int(view.clipped)
        cohort["repeated_path"] += int(view.path in prefixes)
        cohort["previous_path_different_first"] += int(
            view.path in prefixes and prefixes[view.path] != view.start
        )
        prefixes[view.path] = view.start
        cohort["over_capacity"] += int(count > len(prices.dictionary))
        cohort["rows_over_capacity"] += count * (count > len(prices.dictionary))
        cohort["max_rows"] = max(cohort["max_rows"], count)
        assert starts[i + 1] == encoder.obs(messages[i]["content"])
        selected = {}
        for mode in MODE:
            active, tags = codes(mode, view.start, count, prices.dictionary)
            plain = display(view, tags)
            assert restore(plain, tags, view.start) == view.compact
            plain_cost = prices.measure(plain)
            isolated = prices.label_totals(tags)
            transformed = active != "absolute"
            first = transformed and mode not in notes_sent
            if transformed:
                notes_sent.add(mode)
                marked = display(view, tags, note=True)
                assert restore(marked, tags, view.start, note=True) == view.compact
                marked_cost = prices.measure(marked)
            else:
                assert plain == view.compact
                marked, marked_cost = plain, plain_cost
            if mode == "absolute":
                reference = plain_cost
                absolute = isolated
            for suffix in SUFFIXES if mode != "absolute" else ("",):
                variant = mode + suffix
                note = transformed and (
                    suffix == "_each" or suffix == "_once" and first
                )
                msg, cost = (marked, marked_cost) if note else (plain, plain_cost)
                selected[variant] = cost
                changes[variant][i + 1] = cost[0]
                record(
                    totals[variant],
                    msg,
                    cost,
                    reference,
                    isolated,
                    absolute,
                    first,
                    note,
                )
                if variant.startswith("dictionary") or variant == "absolute":
                    group[variant + "_qwen"] += cost[0]
                    group[variant + "_o200k"] += cost[1]
        for a, b in combinations(MODE, 2):
            compare(comparisons[b + "_vs_" + a], selected[a], selected[b])
        for mode in MODE[1:]:
            for suffix in SUFFIXES[1:]:
                variant = mode + suffix
                compare(
                    comparisons[variant + "_vs_absolute"], reference, selected[variant]
                )
    assert all(set(d) == set(changes["absolute"]) for d in changes.values())
    for name in VARIANTS:
        led = prices.qwen.price(turns, encoder.prompt_tail, changes[name])
        if name == "absolute":
            base = led
        assert led.calls == base.calls and led.output == base.output
        # Verify fresh and repeated input changes by a second accounting path.
        deltas = {i: n - changes["absolute"][i] for i, n in changes[name].items()}
        assert led.fresh - base.fresh == sum(deltas.values())
        assert led.cached - base.cached == sum(
            (offsets[i] - 1) * x for i, x in deltas.items()
        )
        bill(totals, name, led, base)
        if name.startswith("dictionary") or name == "absolute":
            group[name + "_warm10"] += led.units10()


def intervals(groups):
    keys = ["qwen", "o200k", "warm10"]
    names = ["absolute"] + ["dictionary" + s for s in SUFFIXES]
    columns = [n + "_" + k for n in names for k in keys]
    arr = np.array(
        [[groups[r][k] for k in columns] for r in sorted(groups)], dtype=np.int64
    )
    rng = np.random.default_rng(261226)
    draws = defaultdict(list)
    for _ in range(100):
        samples = arr[rng.integers(0, len(arr), size=(100, len(arr)))].sum(1).T
        for i in range(len(keys), len(columns)):
            draws[columns[i]].extend(1 - samples[i] / samples[i % len(keys)])
    return {
        k: np.quantile(values, [0.025, 0.975]).tolist() for k, values in draws.items()
    }


def measure(root, study, split):
    assert hashlib.sha256((HERE / "protocol.md").read_bytes()).hexdigest() == PLAN
    gutters, inputs, qwen, snapshots = source(study)
    for part, filename, _, digest in inputs.files():
        if part == "main" and filename in {
            "tokenizer.json",
            "tokenizer_config.json",
            "tools.json",
        }:
            assert inputs.checksum(root / filename) == digest
    prices = Prices(root, qwen)
    prices.gutters = gutters
    prices.snapshots = snapshots
    totals = defaultdict(Counter)
    comparisons = defaultdict(Counter)
    cohort = Counter()
    groups = defaultdict(Counter)
    with inputs.connection() as db:
        query = db.execute(
            "select repo, trajectory from read_parquet(?)",
            [str(root / f"{split}.parquet")],
        )
        for i, (repo, messages) in enumerate(inputs.rows(query), 1):
            score(messages, prices, totals, comparisons, cohort, groups[repo])
            if i % 500 == 0:
                print(split, i, flush=True)
    cohort["repositories"] = len(groups)
    prev = json.loads((study / "gutters.json").read_text())[split]["counts"]
    for label, old in (
        ("eligible", "views"),
        ("assistant_turns", "calls"),
        ("candidates", "numbered_candidates"),
        ("rows", "rows"),
        ("issues", "issues"),
        ("clipped", "clipped"),
    ):
        assert cohort[label] == prev[old]
    for metric in (*TOKENIZERS, "warm10", "cold10", "cached", "fresh", "output"):
        assert totals["absolute"][metric] == prev["new_" + metric]
    assert cohort["repositories"] == (350 if split == "dev" else 1473)
    return {
        "split": split,
        "cohort": cohort,
        "protocol_sha256": PLAN,
        "dictionary_sha256": DIGEST,
        "note": NOTE,
        "totals": totals,
        "pairs": comparisons,
        "repository_intervals": intervals(groups),
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("data", type=Path)
    cli.add_argument("study", type=Path)
    cli.add_argument("split", choices=("dev", "test"))
    args = cli.parse_args()
    result = measure(args.data, args.study, args.split)
    (HERE / f"{args.split}.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n"
    )
    print(json.dumps(result["cohort"], indent=2))
    for k, v in result["totals"].items():
        print(k, v["qwen"], v["o200k"], v["warm10"])

# /// script
# requires-python = ">=3.12"
# dependencies = ["duckdb==2.0.1", "tokenizers==1.0.1", "numpy==2.5.5", "tiktoken==0.14.0"]
# ///
"""Profile the older study's development views. No alternate labels are rendered."""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from cohort import HERE, choose, source

CAPS = (26, 64, 100, 128, 200, 256, 384, 512, 702, 768, 1024, 1500, 2048, 4096, 8192)
QUANTILES = (0, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95, 0.99, 0.999, 1)


def summarize(xs):
    return {
        "n": len(xs),
        "sum": sum(xs),
        "quantiles": {
            str(p): float(x) for p, x in zip(QUANTILES, np.quantile(xs, QUANTILES))
        },
    }


def profile(root, study):
    gutters, inputs, qwen, snapshots = source(study)
    encoder = qwen.Counter(root)
    sizes = defaultdict(list)
    counts = Counter()
    widths = defaultdict(Counter)
    passing = defaultdict(Counter)
    repos = set()
    with inputs.connection() as db:
        query = db.execute(
            "select repo, trajectory from read_parquet(?)",
            [str(root / "dev.parquet")],
        )
        for repo, msgs in inputs.rows(query):
            repos.add(repo)
            counts["issues"] += 1
            turns = list(encoder.turns(msgs))
            counts["calls"] += len(turns)
            positions = {turn.index: k for k, turn in enumerate(turns)}
            prompts = []
            history = 0
            for t in turns:
                history += t.prelude
                prompts.append(history + encoder.prompt_tail)
                history += t.history
            previous_views = {}
            issue_n = 0
            reduction = 0
            for i in range(len(msgs)):
                v = choose(msgs, i, gutters, snapshots, counts)
                if not v:
                    continue
                issue_n += 1
                n = len(v.values)
                j = positions[i + 1]
                legacy = encoder.obs(msgs[i]["content"])
                assert legacy == turns[j].prelude
                compact = encoder.obs(v.compact)
                reduction += legacy - compact
                sizes["rows"].append(n)
                sizes["first_label"].append(v.start)
                sizes["last_label"].append(v.start + n - 1)
                sizes["compact_wrapped_tokens"].append(compact)
                sizes["original_wrapped_tokens"].append(legacy)
                sizes["compact_input_tokens"].append(prompts[j] - reduction)
                sizes["original_input_tokens"].append(prompts[j])
                sizes["subsequent_prompts"].append(len(turns) - j)
                counts["ranged"] += int(v.ranged)
                counts["whole"] += int(not v.ranged)
                counts["first_gt_one"] += int(v.start > 1)
                counts["clipped"] += int(v.clipped)
                counts["empty_terminal"] += int(v.values[-1] == "")
                counts["whole_empty_terminal"] += int(
                    not v.ranged and v.values[-1] == ""
                )
                counts["repeated_path"] += int(v.path in previous_views)
                counts["previous_path_different_first"] += int(
                    v.path in previous_views and previous_views[v.path] != v.start
                )
                previous_views[v.path] = v.start
                for category in (
                    "ranged" if v.ranged else "whole",
                    "clipped" if v.clipped else "unclipped",
                ):
                    sizes["rows_" + category].append(n)
                widths["absolute"].update(
                    len(str(k)) for k in range(v.start, v.start + n)
                )
                widths["local_decimal"].update(len(str(k)) for k in range(1, n + 1))
                widths["spreadsheet"].update(
                    1 + (k > 26) + (k > 702) + (k > 18278) for k in range(1, n + 1)
                )
                for cap in CAPS:
                    if n <= cap:
                        passing[cap]["views"] += 1
                        passing[cap]["rows"] += n
                        passing[cap]["wrapped_tokens"] += compact
            sizes["views_per_issue"].append(issue_n)
            sizes["max_compact_input_per_issue"].append(prompts[-1] - reduction)
    counts["repositories"] = len(repos)
    assert (counts["issues"], counts["repositories"], counts["calls"]) == (
        1605,
        350,
        107232,
    )
    assert (counts["eligible"], counts["rows"]) == (21951, 1388071)
    assert sum(sizes["compact_wrapped_tokens"]) == 16718331
    assert sum(sizes["max_compact_input_per_issue"]) == 83944654
    assert all(sum(c.values()) == counts["rows"] for c in widths.values())
    return {
        "counts": counts,
        "decimal_or_letter_widths": widths,
        "at_most_rows": passing,
        "distributions": {k: summarize(v) for k, v in sorted(sizes.items())},
    }


if __name__ == "__main__":
    output = profile(Path(sys.argv[1]), Path(sys.argv[2]))
    (HERE / "development.json").write_text(
        json.dumps(output, indent=2, sort_keys=True) + "\n"
    )
    print(json.dumps(output, indent=2))

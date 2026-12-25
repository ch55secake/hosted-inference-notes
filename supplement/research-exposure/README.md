# Reproducing the exposure study

Read [report.md](report.md) for results. `coverage.json` and `pilot.json` contain counts and usage, without source archives, benchmark answers, predictions or transcripts. Run from this directory with `uv`. Python 3.13, tiktoken 0.14.0 (`o200k_base`), Node 22.14.0 for the functional oracle.

```sh
uv run --no-project study.py
```

`study.py` writes `coverage.json`. The optional positional argument is a **read-only** archive directory with `<revision>.tar.gz` files, `<pin>-questions` and `<pin>-repos` as in note 06. Otherwise `corpus.py` fetches the question set and manifest at `f594a22b55ef5303ab68ff19399a573d2345dda7` and reads GitHub tarballs in memory. No hosted inference in this step.

## Reading the counts

`source_cap_x1024_tokens` indexes the source allowance, excluding framing and output. `complete` requires one prompt with all resolved citations. `pooled` permits combining any number of prompts. `hits` counts cited locations reached anywhere. File pairs count within questions, crediting a file only if all its cited lines were retrieved. The reported cluster intervals are the 2.5 and 97.5 percentiles of 5,000 paired resamples of 14 repositories, pooling their questions, seed 1903.

- `repeat6`, `cover6`: two six-request schedules on the same four groups. The first matching (`dep2`) maximises the sum of cross-group file affinity in the two pairs. Affinity is `(1 + 3 × internal import indicator + up to 3 unique definition references) / sqrt(rank_i × rank_j)`. `best_edge3` adds the highest-affinity outstanding pair. `cut_bridge3` instead packs individual files by summed affinity across the first split.
- `cluster_*`: three passes through all bin pairs. Assign the earliest feasible files to the earlier bin using subset sums under the maximum of the two previous loads. The `impl` priority moves implementation paths ahead of other paths. `strong_repeat6` repeats that first partition. `flex6` uses three independent two-way splits, reverting to the initial split if the pool fits one call; `adaptive_flex` sends one call in that case.
- `dual_budget`: greedy implementation-first, then ordinary rank with repeats, at most the pool's total cost. `dual_delete` drops repeats. `dual_quarter` keeps at most a quarter-window of repeats in ordinary rank order. `dual_refill` spends the second allowance on unselected bundles. `unique_source` counts each selected bundle once.
- `raw`, `slim`, `editions`: original and stripped rankings from note 06 and their joint policy. A stripped citation must retain the exact nonblank source line. `lookup1` uses the top five files in a ¾-budget head to promote one omitted neighbour, then refills. `fixed_union` is the exact pool concatenated once. `wide_pool`, `wide2`, `wide_paid` rerun the original mixed packer at the pool allowance, twice the cap, or three times the pool allowance. These can exceed the source cap. `merged` adds a priced synthesis step for multi-call cases.

## Functional pilot

```sh
work=$(mktemp -d)
uv run --no-project pilot.py check "$work"
uv run --no-project pilot.py live "$work"
uv run --no-project pilot.py score "$work"
```

`check` fetches and integrity-checks the public date-fns 4.1.0 package, counts the material and runs the oracle. `live` uses eight fresh, archived sessions through an already configured OpenCode CLI (run with v2.6.7, `openai/gpt-6.3-astra#max`). No tools requested from the workers. The merger alone sees two drafts. The script stores only numeric counters and returned tables in the temporary directory. `score` evaluates the tables as data against the official CommonJS package and writes `pilot.json`. A new model run can differ. Keep temporary material outside the deliverable and discard after scoring.

The reported run started with a 180-second client deadline. DC timed out; DA also had no saved answer when the batch stopped, without a second surfaced error. With AB and CD already available, `pilot.py resume "$work"` requests only the missing packets once (at most two), plus the pending merger. The script now uses a 420-second deadline. Unreturned attempts are flagged and excluded from price estimates because they yielded no usage.

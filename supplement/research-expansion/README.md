# When Should a Coding Agent Switch Configurations on a Retry?

Supplement to working paper 39, 26 December 2026. Standard-library
Python only. Run the commands from this directory in the extracted
supplement. No model, benchmark checkout or compiler is required.

## Offline checks

```sh
python3 -B verify.py
python3 -B -m unittest -q test_config
```

The verifier checks the file manifest, cohort fingerprints, aggregate
arithmetic, exact sign test, stopping counts, one-attempt comparisons,
repository choices and budget optima. It uses a supporting-line calculation
independent of the direct mixture search. Synthetic tests enumerate small
panels and 32,805 budget problems. These checks alone cannot regenerate
the issue bootstrap or establish independent grading of the original runs.

## Rebuild from public measurements

The first two commands request pinned public data files from Hugging Face
and GitHub. They neither install nor execute upstream programs. Choose a
separate cache directory. These commands only write a numeric projection
to the cache. Existing reports are checked in place.

```sh
python3 -B collect.py --fetch .cache
python3 -B audit.py --fetch
python3 -B analysis.py .cache
python3 -B standalone.py .cache
python3 -B by_repo.py .cache
python3 -B recount.py .cache
```

The last four commands need no network once the projection exists. The
expected SHA-256 of `trials.jsonl` is
`42dce9eafa1c1f58ca3a4540daa66821c830bb56b7dcc6b7d0a3305252e0a111`.
The projection and upstream records are omitted from this supplement.
The archive's [dataset card](https://huggingface.co/datasets/mertdurukan/halftoken-runs/blob/bb24d8824d322d53b4e2de9e6297bc777a02b251/README.md)
lists the MIT license. The linked [project](https://github.com/mertdurukan/halftoken/tree/9b9516f0b1ec82e9113b07f38d37b9c4e9e5612e/bench)
provides the original measurements and grading method. Credit for the
source data belongs to mertdurukan.

## Scope and outputs

- [protocol.md](protocol.md), [eligible.txt](eligible.txt) and
  [sources.py](sources.py) fix the primary design and input pins. Only
  the stock (A) and slimskills (B) rows in four files enter. The exact
  model key comes from the final aggregate usage object. Verification
  covers all 759 eligible records. Omitting one unpaired Opus record
  leaves 758 measurements. Within each comparison the task, file and
  model match.
- [results.json](results.json) contains 17 designs. A two-letter policy
  pays for the second session only after a failed first one. Mixtures
  give each of two fixed orders equal weight. Totals count all ordered
  round pairs, so they can reuse measurements. The denominator gives
  the number of equally weighted decisions, never the sample size for
  inference. Each stratified draw resamples entire issues within Django
  and SymPy. The alternative implementation in [recount.py](recount.py)
  reconstructs the designs, grouped payments and 170,000 draws.
- `calls` counts requested assistant tool uses. `turns` is the CLI
  counter. `fresh`, `read`, `write` and `output` count token components,
  including cache operations. Reported `usd` values use list pricing.
  The integer `price` in totals is in units of 10 to the minus 18 dollars
  to preserve the source decimals. Only unsharded round one is priced.
- [standalone.json](standalone.json) counts each recorded trial once per
  setting. Grade tables use A as rows and B as columns, failure before
  success. The paired single-attempt intervals are exploratory.
  [by_repo.md](by_repo.md) fixes an additional exploratory rule after
  seeing the main results and other file totals. [by_repo.json](by_repo.json)
  reports it separately. Its intervals condition on the chosen rule.
  Transfer files overlap the same issues. No rows are spliced across files.
- [audit.json](audit.json) checks the identical builder grades against the
  original binary fields, failure summaries and usage metadata. Only
  counts are retained. The source runner grades each working directory
  separately, yet a record alone cannot prove which patch was graded.

Interpret all successful-stop comparisons conditionally on an accurate
host check and stable outcomes. The benchmark test results were hidden
from the agent. The public measurements cannot establish live latency,
model-call counts or the outcome of an actual rerun.

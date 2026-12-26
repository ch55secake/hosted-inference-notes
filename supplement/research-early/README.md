# Can Two Reruns Guide a Coding Agent Configuration Change?

Supplement to working paper 40, 26 December 2026. This is a finite reanalysis of [Mert Durukan's HalfToken runs](https://huggingface.co/datasets/mertdurukan/halftoken-runs/tree/bb24d8824d322d53b4e2de9e6297bc777a02b251). See `NOTICE` for attribution and the source license.

## Offline reproduction

Use Python 3.10 or later with its standard library. Run from this directory. The first two lines use the macOS checksum utility. On Linux, `sha256sum -c` is equivalent.

```sh
shasum -a 256 -c SHA256SUMS
shasum -a 256 -c frozen.sha256
python3 -B -m unittest -q test_early
python3 -B analyze.py
python3 -B verify.py --explain
```

The 12 tests include exact threshold ties, quality reversals, costs per success, a constant assignment and synthetic changes to reserved outcomes. `analyze.py` recomputes `summary.json` and compares every byte. The calculation uses integers at 24 decimal places and rational expectations before display. `verify.py` reads the CSV independently. It checks matched pass equality, convolves stock sums, recomputes reserved policy costs by task differences and checks the result with decimal arithmetic. Its `--explain` option prints the chart data and two exploratory calculations, the contributions of cheaper failures and the hypothetical break-even point if six switches were required in advance.

## Population and interpretation

The frozen [plan](protocol.md) lists the tasks, source hash, decisions and sensitivities. `method-pins.json` fixes the design hash and [runner revision](https://github.com/mertdurukan/halftoken/tree/9b9516f0b1ec82e9113b07f38d37b9c4e9e5612e/bench). The plan and these pins were recorded before scoring this selection. This is a retrospective analysis. The original author chose the configurations carried forward.

`observations.csv` contains one row per setup and matched task-round. The source codes `screen`, `django` and `small` correspond to the three files in the plan, in that order. Task indices are one-based in lexical order within suite. `cost_usd` is the recorded client estimate. `full_pass` indicates that every check passed. `turns` is the runner's sum of reported turns. The archive does not supply per-request histories for this analysis. The file contains no prompts, code, failure strings or transcripts.

Read `summary.json` separately by source and required savings percentage. In `screen`, `reference` compares concise with each stock history and `null` compares its complementary stock history. In the two final files `pilot` uses rounds 1 and 2 for selection. All other rounds supply costs and grades. `rotations` repeats this with all choices of two pilot indices. The splits overlap. Uniform assignment holds the number of switched tasks fixed. Its cost per pass divides expected totals. `dominates_target` counts assignments no dearer and at least as successful with one strict gain. `favorable` requires strictly cheaper spending and at least as many passes as both stock and the uniform expectation. No label outcomes move between files.

## Optional provenance check

```sh
python3 -B data.py --check-methods
```

This separate online check reads the public index in memory, validates its SHA-256 and uses design metadata to restrict outcome parsing to the 188 approved rows. It compares the projection with `observations.csv` and numerical checks with `source-check.json`. These checks cover denominator counts and duplicate cost, token, timing, turn and grade fingerprints for the same task and setup. They cannot verify identical checks, seed independence or serving identity. The optional flag also verifies three public source-file hashes. No retrieved program is executed or stored. No model or benchmark runs are required.
